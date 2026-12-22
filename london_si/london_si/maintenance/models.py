from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import BaseModel


class MaintenanceRequest(BaseModel):
    CATEGORY_CHOICES = [
        ("plumbing", "Plumbing"), ("electricity", "Electricity"), ("heating", "Heating"),
        ("internet", "Internet"), ("furniture", "Furniture"), ("other", "Other"),
    ]
    URGENCY_CHOICES = [("low", "Low"), ("medium", "Medium"), ("high", "High"),
                       ("critical", "Critical")]
    NEW, TO_QUALIFY, PLANNED, IN_PROGRESS = "new", "to_qualify", "planned", "in_progress"
    WAITING, RESOLVED, CLOSED, REJECTED = "waiting", "resolved", "closed", "rejected"
    STATUS_CHOICES = [
        (NEW, "New"), (TO_QUALIFY, "To qualify"), (PLANNED, "Planned"),
        (IN_PROGRESS, "In progress"), (WAITING, "Waiting for provider / part"),
        (RESOLVED, "Resolved"), (CLOSED, "Closed"), (REJECTED, "Rejected"),
    ]

    number = models.PositiveIntegerField(unique=True, editable=False, null=True)  # unique no.
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT,
                                related_name="maintenance_requests")
    room = models.ForeignKey("residences.Room", on_delete=models.PROTECT,
                             null=True, blank=True, related_name="maintenance_requests")
    shared_facility = models.ForeignKey("residences.SharedFacility", on_delete=models.PROTECT,
                                        null=True, blank=True,
                                        related_name="maintenance_requests")
    category = models.CharField(max_length=15, choices=CATEGORY_CHOICES)
    description = models.TextField()
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, default="medium")
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=NEW)
    photo = models.ImageField(upload_to="maintenance/", null=True, blank=True)
    # handling
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="assigned_requests")
    external_provider = models.CharField(max_length=150, blank=True)
    planned_date = models.DateTimeField(null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)  # target deadline -> late detection
    diagnosis = models.TextField(blank=True)
    actions_done = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    student_confirmed = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        if not self.room and not self.shared_facility:
            raise ValidationError("Choose a room or a shared facility.")

    def save(self, *args, **kwargs):
        if self.number is None:
            last = MaintenanceRequest.objects.aggregate(m=models.Max("number"))["m"] or 0
            self.number = last + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"MR-{self.number:06d} ({self.status})"


class Complaint(BaseModel):
    TYPE_CHOICES = [("noise", "Noise"), ("cleanliness", "Cleanliness"),
                    ("neighbour", "Neighbour"), ("service", "Service"), ("other", "Other")]
    OPEN, IN_REVIEW, RESOLVED, CLOSED = "open", "in_review", "resolved", "closed"
    STATUS_CHOICES = [(OPEN, "Open"), (IN_REVIEW, "In review"),
                      (RESOLVED, "Resolved"), (CLOSED, "Closed")]

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE,
                                related_name="complaints")
    type = models.CharField(max_length=15, choices=TYPE_CHOICES)
    description = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=OPEN)
    response = models.TextField(blank=True)
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="+")
