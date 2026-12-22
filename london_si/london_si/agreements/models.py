from django.core.exceptions import ValidationError
from django.db import models

from core.models import BaseModel


class Agreement(BaseModel):
    """Accommodation Agreement (Section 4)."""
    DRAFT, SENT, ACCEPTED, ACTIVE, ENDED, CANCELLED = (
        "draft", "sent", "accepted", "active", "ended", "cancelled",
    )
    STATUS_CHOICES = [
        (DRAFT, "Draft"), (SENT, "Sent"), (ACCEPTED, "Accepted"),
        (ACTIVE, "Active"), (ENDED, "Ended"), (CANCELLED, "Cancelled"),
    ]
    WEEKLY, MONTHLY = "weekly", "monthly"
    BILLING_CHOICES = [(WEEKLY, "Weekly"), (MONTHLY, "Monthly")]

    # the agreement is generated FROM a reservation (FK moved here from RESERVATION)
    reservation = models.ForeignKey("applications.Reservation", on_delete=models.PROTECT,
                                    related_name="agreements")
    room = models.ForeignKey("residences.Room", on_delete=models.PROTECT,
                             related_name="agreements")
    # occupants (STUDENT_AGREEMENT association table)
    students = models.ManyToManyField("students.Student", related_name="agreements")
    version = models.PositiveIntegerField(default=1)
    start_date = models.DateField()
    end_date = models.DateField()
    billing_frequency = models.CharField(max_length=10, choices=BILLING_CHOICES,
                                         default=MONTHLY)
    rent_amount = models.DecimalField(max_digits=8, decimal_places=2,
                                      help_text="Amount per billing period")
    included_services = models.TextField(blank=True)
    house_rules = models.TextField(blank=True)
    sent_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DRAFT)

    class Meta:
        unique_together = ("reservation", "version")
        ordering = ["-created_at"]

    def clean(self):
        if self.end_date <= self.start_date:
            raise ValidationError("end_date must be after start_date")

    def __str__(self):
        return f"Agreement v{self.version} - {self.room} ({self.status})"


class RightToRentCheck(BaseModel):
    """One check per adult occupant."""
    PASSED, FAILED, PENDING = "passed", "failed", "pending"
    RESULT_CHOICES = [(PASSED, "Passed"), (FAILED, "Failed"), (PENDING, "Pending")]

    agreement = models.ForeignKey(Agreement, on_delete=models.CASCADE,
                                  related_name="right_to_rent_checks")
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE,
                                related_name="right_to_rent_checks")
    check_date = models.DateField()
    method = models.CharField(max_length=100)  # manual / online share code ...
    result = models.CharField(max_length=10, choices=RESULT_CHOICES, default=PENDING)
    proof = models.FileField(upload_to="right_to_rent/", null=True, blank=True)


class Inspection(BaseModel):
    CHECK_IN, CHECK_OUT = "check_in", "check_out"
    TYPE_CHOICES = [(CHECK_IN, "Check-in"), (CHECK_OUT, "Check-out")]

    agreement = models.ForeignKey(Agreement, on_delete=models.CASCADE,
                                  related_name="inspections")
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    inspection_date = models.DateField()
    keys_handed_over = models.BooleanField(default=False)
    remarks = models.TextField(blank=True)
    damage_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    photo = models.ImageField(upload_to="inspections/", null=True, blank=True)

    class Meta:
        unique_together = ("agreement", "type")
