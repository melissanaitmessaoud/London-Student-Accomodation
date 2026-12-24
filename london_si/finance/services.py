"""Section 5: schedule, payments, reminders, security deposit."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from applications.services import RuleError
from core import billing
from core.services import notify_student

from .models import Invoice, Payment, PaymentAllocation, SecurityDeposit

OPEN = [Invoice.UNPAID, Invoice.PARTIAL, Invoice.OVERDUE]


@transaction.atomic
def generate_schedule(agreement):
    if agreement.invoices.exclude(status=Invoice.CANCELLED).exists():
        return
    for start, end in billing.periods(agreement.start_date, agreement.end_date,
                                      agreement.billing_frequency):
        Invoice.objects.create(agreement=agreement, period_start=start, period_end=end,
                               due_date=start, amount_due=agreement.rent_amount)
    update_overdue()


def update_overdue():
    Invoice.objects.filter(status__in=[Invoice.UNPAID, Invoice.PARTIAL],
                           due_date__lt=timezone.localdate()).update(status=Invoice.OVERDUE)


def open_invoices(student):
    return list(Invoice.objects.filter(agreement__students=student, status__in=OPEN)
                .order_by("due_date", "number"))


def outstanding(agreement):
    return sum((i.balance for i in agreement.invoices.filter(status__in=OPEN)), Decimal("0"))


@transaction.atomic
def record_payment(student, amount, payment_date, method, reference, user, invoices=None):
    """Allocate the amount to the oldest open invoices (or to the given ones)."""
    invoices = invoices if invoices is not None else open_invoices(student)
    owed = sum((i.balance for i in invoices), Decimal("0"))
    if amount <= 0 or amount > owed:
        raise RuleError(f"The amount must be between 0.01 and the balance due (GBP {owed}).")
    payment = Payment.objects.create(
        student=student, amount=amount, payment_date=payment_date, method=method,
        reference=reference, recorded_by=user)
    left = amount
    for invoice in invoices:
        part = min(left, invoice.balance)
        if part > 0:
            PaymentAllocation.objects.create(payment=payment, invoice=invoice, amount=part)
            invoice.refresh_status()
            left -= part
    notify_student(student, f"Payment received: GBP {amount} ({payment.receipt_number}).")
    return payment


@transaction.atomic
def cancel_payment(payment, user, reason):
    """The payment stays in the journal; it just no longer counts."""
    if payment.status == Payment.CANCELLED:
        raise RuleError("Already cancelled.")
    payment.status, payment.cancelled_reason = Payment.CANCELLED, reason
    payment.cancelled_by, payment.cancelled_at = user, timezone.now()
    payment.save()
    for allocation in payment.allocations.all():
        allocation.invoice.refresh_status()


def send_reminders(days=7):
    update_overdue()
    limit = timezone.localdate() + timedelta(days=days)
    sent = 0
    for invoice in Invoice.objects.filter(status__in=OPEN, due_date__lte=limit):
        for student in invoice.agreement.students.all():
            notify_student(student, f"Reminder: {invoice.number}, GBP {invoice.balance} "
                                    f"due on {invoice.due_date}.")
            sent += 1
    return sent


def collect_deposit(deposit):
    if deposit.status != SecurityDeposit.PENDING:
        raise RuleError("This deposit has already been collected.")
    deposit.status, deposit.received_date = SecurityDeposit.HELD, timezone.localdate()
    deposit.save()


@transaction.atomic
def settle_deposit(deposit, damage, arrears, reason, user):
    """Refund = amount - damage - unpaid rent taken from the deposit."""
    agreement = deposit.agreement
    if deposit.status != SecurityDeposit.HELD:
        raise RuleError("Only a held deposit can be settled.")
    if agreement.status != "cancelled" and not agreement.inspections.filter(
            type="check_out").exists():
        raise RuleError("Record the check-out before settling the deposit.")
    if damage + arrears > deposit.amount:
        raise RuleError("Deductions exceed the deposit.")
    if (damage or arrears) and not reason.strip():
        raise RuleError("Give the reason of the deductions.")
    if arrears:
        student = agreement.reservation.student
        record_payment(student, arrears, timezone.localdate(), "deposit", "Deposit deduction",
                       user, list(agreement.invoices.filter(status__in=OPEN)))
    deposit.deducted_amount = damage + arrears
    deposit.refunded_amount = deposit.amount - damage - arrears
    deposit.deduction_reason, deposit.refund_date = reason.strip(), timezone.localdate()
    deposit.status = (SecurityDeposit.PARTIALLY_REFUNDED if deposit.deducted_amount
                      else SecurityDeposit.REFUNDED)
    deposit.save()
