from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from core.models import BaseModel


class Invoice(BaseModel):
    UNPAID, PARTIAL, PAID, OVERDUE, CANCELLED = (
        "unpaid", "partial", "paid", "overdue", "cancelled",
    )
    STATUS_CHOICES = [
        (UNPAID, "Unpaid"), (PARTIAL, "Partially paid"), (PAID, "Paid"),
        (OVERDUE, "Overdue"), (CANCELLED, "Cancelled"),
    ]

    agreement = models.ForeignKey("agreements.Agreement", on_delete=models.PROTECT,
                                  related_name="invoices")
    number = models.CharField(max_length=30, unique=True, editable=False, blank=True)
    due_date = models.DateField()
    period_start = models.DateField()
    period_end = models.DateField()
    amount_due = models.DecimalField(max_digits=9, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=UNPAID)

    class Meta:
        ordering = ["due_date"]

    @property
    def amount_paid(self):
        """Sum of payments allocated to this invoice (cancelled payments ignored)."""
        total = self.allocations.filter(payment__status=Payment.VALID).aggregate(
            t=Sum("amount"))["t"]
        return total or Decimal("0")

    @property
    def balance(self):
        """Remaining balance = amount due - sum of allocated payments."""
        return self.amount_due - self.amount_paid

    def refresh_status(self, today=None):
        from datetime import date
        today = today or date.today()
        if self.status == self.CANCELLED:
            return
        if self.balance <= 0:
            self.status = self.PAID
        elif self.amount_paid > 0:
            self.status = self.PARTIAL
        else:
            self.status = self.UNPAID
        if self.status != self.PAID and self.due_date < today:
            self.status = self.OVERDUE
        self.save(update_fields=["status", "updated_at"])

    def save(self, *args, **kwargs):
        if not self.number:
            count = Invoice.objects.count() + 1
            self.number = f"INV-{count:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.number


class Payment(BaseModel):
    VALID, CANCELLED = "valid", "cancelled"
    STATUS_CHOICES = [(VALID, "Valid"), (CANCELLED, "Cancelled")]
    METHOD_CHOICES = [("card", "Card"), ("bank_transfer", "Bank transfer"),
                      ("cash", "Cash"), ("other", "Other"), ("deposit", "Deducted from deposit")]

    student = models.ForeignKey("students.Student", on_delete=models.PROTECT,
                                related_name="payments")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, related_name="recorded_payments")
    receipt_number = models.CharField(max_length=30, unique=True, editable=False, blank=True)
    payment_date = models.DateField()
    amount = models.DecimalField(max_digits=9, decimal_places=2)
    method = models.CharField(max_length=15, choices=METHOD_CHOICES)
    reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=VALID)
    # corrections are traced, never deleted
    cancelled_reason = models.CharField(max_length=255, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)

    invoices = models.ManyToManyField(Invoice, through="PaymentAllocation",
                                      related_name="payments")

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = f"REC-{Payment.objects.count() + 1:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.receipt_number} {self.amount}"


class PaymentAllocation(BaseModel):
    """PAYMENT_INVOICE association, with the allocated amount
    (a payment can cover an invoice fully or partially)."""
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="allocations")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=9, decimal_places=2)

    def clean(self):
        if self.amount <= 0:
            raise ValidationError("The allocated amount must be positive.")
        allocated = self.payment.allocations.exclude(pk=self.pk).aggregate(
            t=Sum("amount"))["t"] or Decimal("0")
        if allocated + self.amount > self.payment.amount:
            raise ValidationError("Allocations exceed the payment amount.")


class SecurityDeposit(BaseModel):
    """Security deposit (was 'nouvelle_table' in the MLD). Kept separate from rent."""
    HELD, PARTIALLY_REFUNDED, REFUNDED, PENDING = (
        "held", "partially_refunded", "refunded", "pending",
    )
    STATUS_CHOICES = [(PENDING, "To collect"), (HELD, "Held"),
                      (PARTIALLY_REFUNDED, "Partially refunded"), (REFUNDED, "Refunded")]

    agreement = models.OneToOneField("agreements.Agreement", on_delete=models.PROTECT,
                                     related_name="deposit")
    amount = models.DecimalField(max_digits=9, decimal_places=2)
    received_date = models.DateField(null=True, blank=True)
    deducted_amount = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    deduction_reason = models.CharField(max_length=255, blank=True)
    refunded_amount = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    refund_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)

    def clean(self):
        if self.deducted_amount + self.refunded_amount > self.amount:
            raise ValidationError("Deductions + refund cannot exceed the deposit.")
