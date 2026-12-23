from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.permissions import FINANCE, STAFF, role_required, user_has_role
from core.services import audit
from core.ui import Link, button, page_detail, page_form, page_table, run, section
from students.models import Student

from . import forms as f
from . import services
from .models import Invoice, Payment, SecurityDeposit

RESIDENCE = "agreement__room__floor__building__residence"


def _own_or_staff(request, students):
    if user_has_role(request.user, STAFF):
        return
    me = getattr(request.user, "student_profile", None)
    if me is None or not students.filter(pk=me.pk).exists():
        raise PermissionDenied


def _names(agreement):
    return ", ".join(map(str, agreement.students.all()))


@role_required(STAFF)
def invoice_list(request):
    services.update_overdue()
    form = f.InvoiceFilter(request.GET or None)
    qs = Invoice.objects.select_related("agreement")
    if form.is_valid():
        d = form.cleaned_data
        lookups = {"student": "agreement__students", "residence": RESIDENCE, "status": "status",
                   "due_from": "due_date__gte", "due_to": "due_date__lte"}
        qs = qs.filter(**{lookups[k]: v for k, v in d.items() if v})
    rows = [[Link(i.number, reverse("invoice_detail", args=[i.pk])), _names(i.agreement),
             i.agreement.room, i.due_date, i.amount_due, i.balance, i.get_status_display()]
            for i in qs]
    buttons = []
    if user_has_role(request.user, FINANCE):
        buttons.append(button("Send reminders", "send_reminders"))
    return page_table(request, "Invoices",
                      ["Number", "Student", "Room", "Due", "Amount", "Balance", "Status"],
                      rows, form, buttons)


@role_required([])
def invoice_detail(request, pk):
    services.update_overdue()
    i = get_object_or_404(Invoice, pk=pk)
    a = i.agreement
    _own_or_staff(request, a.students)
    fields = [("Student", _names(a)), ("Residence", a.room.residence), ("Room", a.room),
              ("Period", f"{i.period_start} to {i.period_end}"),
              ("Amount due", f"GBP {i.amount_due}"), ("Paid", f"GBP {i.amount_paid}"),
              ("Balance", f"GBP {i.balance}"), ("Pay before", i.due_date),
              ("Included in rent", a.included_services or "-"),
              ("Billed separately", "Security deposit (not part of the rent)")]
    buttons = []
    if user_has_role(request.user, FINANCE) and i.status in services.OPEN:
        buttons.append(button("Record payment", "invoice_pay", i.pk, post=False))
    payments = section("Payments", ["Receipt", "Date", "Allocated", "Status"], [
        [Link(x.payment.receipt_number, reverse("payment_detail", args=[x.payment.pk])),
         x.payment.payment_date, x.amount, x.payment.get_status_display()]
        for x in i.allocations.select_related("payment")])
    return page_detail(request, f"Invoice {i.number}", fields, i.get_status_display(),
                       buttons, [payments])


@role_required(FINANCE)
def invoice_pay(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    form = f.PaymentForm(request.POST or None, initial={"amount": invoice.balance})
    back = reverse("invoice_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        student = invoice.agreement.reservation.student
        if run(request, lambda: services.record_payment(
                student, user=request.user, invoices=[invoice], **form.cleaned_data),
               "Payment recorded."):
            audit(request, "payment.create", invoice, str(form.cleaned_data["amount"]))
            return redirect(back)
    return page_form(request, f"Payment for {invoice.number}", form, back)


@role_required(FINANCE)
def student_pay(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = f.PaymentForm(request.POST or None)
    back = reverse("student_account", args=[pk])
    if request.method == "POST" and form.is_valid():
        if run(request, lambda: services.record_payment(
                student, user=request.user, **form.cleaned_data), "Payment recorded."):
            audit(request, "payment.create", student, str(form.cleaned_data["amount"]))
            return redirect(back)
    return page_form(request, f"Payment from {student}", form, back,
                     note="The amount is allocated to the oldest unpaid invoices first.")


@role_required(STAFF)
def student_account(request, pk):
    services.update_overdue()
    student = get_object_or_404(Student, pk=pk)
    invoices = services.open_invoices(student)
    fields = [("Student", student),
              ("Balance (all open invoices)", f"GBP {sum(i.balance for i in invoices)}")]
    buttons = []
    if user_has_role(request.user, FINANCE) and invoices:
        buttons.append(button("Record payment", "student_pay", pk, post=False))
    open_section = section("Open invoices", ["Number", "Due", "Balance", "Status"], [
        [Link(i.number, reverse("invoice_detail", args=[i.pk])), i.due_date, i.balance,
         i.get_status_display()] for i in invoices])
    return page_detail(request, "Student account", fields, buttons=buttons,
                       sections=[open_section])


@role_required(STAFF)
def balance_list(request):
    services.update_overdue()
    rows = []
    for s in Student.objects.filter(agreements__invoices__isnull=False).distinct():
        invoices = services.open_invoices(s)
        rows.append([Link(str(s), reverse("student_account", args=[s.pk])), len(invoices),
                     sum(i.balance for i in invoices),
                     sum(i.balance for i in invoices if i.status == Invoice.OVERDUE)])
    return page_table(request, "Student balances",
                      ["Student", "Open invoices", "Balance (GBP)", "Of which late"], rows)


@role_required(STAFF)
def payment_list(request):
    form = f.PaymentFilter(request.GET or None)
    qs = Payment.objects.select_related("student", "recorded_by").order_by("-payment_date")
    if form.is_valid():
        d = form.cleaned_data
        lookups = {"student": "student", "residence": "allocations__invoice__" + RESIDENCE,
                   "agent": "recorded_by__email", "date_from": "payment_date__gte",
                   "date_to": "payment_date__lte"}
        qs = qs.filter(**{lookups[k]: v for k, v in d.items() if v}).distinct()
    rows = [[Link(p.receipt_number, reverse("payment_detail", args=[p.pk])), p.student,
             p.payment_date, p.amount, p.get_method_display(), p.recorded_by or "-",
             p.get_status_display()] for p in qs]
    total = sum(p.amount for p in qs if p.status == Payment.VALID)
    return page_table(request, "Payments journal",
                      ["Receipt", "Student", "Date", "Amount", "Method", "Agent", "Status"],
                      rows, form, note=f"Total of valid payments: GBP {total}")


@role_required([])
def payment_detail(request, pk):
    p = get_object_or_404(Payment, pk=pk)
    _own_or_staff(request, Student.objects.filter(pk=p.student_id))
    fields = [("Student", p.student), ("Date", p.payment_date), ("Amount", f"GBP {p.amount}"),
              ("Method", p.get_method_display()), ("Reference", p.reference or "-"),
              ("Recorded by", p.recorded_by or "-")]
    if p.status == Payment.CANCELLED:
        fields.append(("Cancelled", f"{p.cancelled_at:%Y-%m-%d} by {p.cancelled_by}: "
                                    f"{p.cancelled_reason}"))
    buttons = []
    if user_has_role(request.user, FINANCE) and p.status == Payment.VALID:
        buttons.append(button("Cancel payment", "payment_cancel", p.pk, post=False,
                              style="outline-danger"))
    used = section("Allocated to", ["Invoice", "Amount"], [
        [Link(x.invoice.number, reverse("invoice_detail", args=[x.invoice.pk])), x.amount]
        for x in p.allocations.select_related("invoice")])
    return page_detail(request, f"Receipt {p.receipt_number}", fields, p.get_status_display(),
                       buttons, [used])


@role_required(FINANCE)
def payment_cancel(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    form = f.CancelForm(request.POST or None)
    back = reverse("payment_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        reason = form.cleaned_data["reason"]
        if run(request, lambda: services.cancel_payment(payment, request.user, reason),
               "Payment cancelled."):
            audit(request, "payment.cancel", payment, reason)
            return redirect(back)
    return page_form(request, "Cancel payment", form, back, "Cancel the payment")


@role_required(FINANCE)
@require_POST
def send_reminders(request):
    messages.success(request, f"{services.send_reminders()} reminder(s) processed.")
    return redirect("invoice_list")


@role_required(STAFF)
def deposit_list(request):
    rows = [[Link(str(d.agreement.room), reverse("deposit_detail", args=[d.pk])),
             _names(d.agreement), d.amount, d.deducted_amount, d.refunded_amount,
             d.get_status_display()]
            for d in SecurityDeposit.objects.select_related("agreement")]
    return page_table(request, "Security deposits",
                      ["Room", "Student", "Amount", "Deducted", "Refunded", "Status"], rows)


@role_required([])
def deposit_detail(request, pk):
    d = get_object_or_404(SecurityDeposit, pk=pk)
    _own_or_staff(request, d.agreement.students)
    fields = [("Agreement", Link(str(d.agreement.room),
                                 reverse("agreement_detail", args=[d.agreement.pk]))),
              ("Amount", f"GBP {d.amount}"), ("Received", d.received_date or "-"),
              ("Deducted", f"GBP {d.deducted_amount}"), ("Reason", d.deduction_reason or "-"),
              ("Refunded", f"GBP {d.refunded_amount}"), ("Refund date", d.refund_date or "-")]
    buttons = []
    if user_has_role(request.user, FINANCE):
        if d.status == SecurityDeposit.PENDING:
            buttons.append(button("Mark as received", "deposit_collect", d.pk))
        if d.status == SecurityDeposit.HELD:
            buttons.append(button("Settle / refund", "deposit_settle", d.pk, post=False))
    return page_detail(request, "Security deposit", fields, d.get_status_display(), buttons)


@role_required(FINANCE)
@require_POST
def deposit_collect(request, pk):
    deposit = get_object_or_404(SecurityDeposit, pk=pk)
    if run(request, lambda: services.collect_deposit(deposit), "Deposit received."):
        audit(request, "deposit.collect", deposit)
    return redirect("deposit_detail", pk=pk)


@role_required(FINANCE)
def deposit_settle(request, pk):
    deposit = get_object_or_404(SecurityDeposit, pk=pk)
    form = f.SettleForm(request.POST or None)
    back = reverse("deposit_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        if run(request, lambda: services.settle_deposit(
                deposit, user=request.user, **form.cleaned_data), "Deposit settled."):
            audit(request, "deposit.settle", deposit)
            return redirect(back)
    return page_form(request, f"Settle deposit (GBP {deposit.amount})", form, back)
