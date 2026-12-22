from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import BaseModel


class AcademicPeriod(BaseModel):
    label = models.CharField(max_length=50, unique=True)  # e.g. "2026/2027 - Term 1"
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.label


class Application(BaseModel):
    DRAFT, INCOMPLETE, UNDER_REVIEW = "draft", "incomplete", "under_review"
    ACCEPTED, REJECTED, WAITLISTED, WITHDRAWN = (
        "accepted", "rejected", "waitlisted", "withdrawn",
    )
    STATUS_CHOICES = [
        (DRAFT, "Draft"), (INCOMPLETE, "To complete"), (UNDER_REVIEW, "Under review"),
        (ACCEPTED, "Accepted"), (REJECTED, "Rejected"),
        (WAITLISTED, "Waiting list"), (WITHDRAWN, "Withdrawn"),
    ]
    CHANNEL_CHOICES = [("online", "Online"), ("desk", "Front desk"), ("email", "E-mail")]

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE,
                                related_name="applications")
    academic_period = models.ForeignKey(AcademicPeriod, on_delete=models.PROTECT,
                                        related_name="applications")
    guarantor = models.ForeignKey("students.Guarantor", on_delete=models.SET_NULL,
                                  null=True, blank=True, related_name="applications")
    preferred_type = models.ForeignKey("residences.AccommodationType", on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name="+")
    preferred_borough = models.ForeignKey("residences.Borough", on_delete=models.SET_NULL,
                                          null=True, blank=True, related_name="+")
    submission_date = models.DateField(auto_now_add=True)
    arrival_date = models.DateField()
    departure_date = models.DateField()
    budget = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    preferences = models.TextField(blank=True)
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default="online")
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=DRAFT)
    observations = models.TextField(blank=True)
    rejection_reason = models.CharField(max_length=255, blank=True)
    decision_date = models.DateField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-submission_date"]

    def clean(self):
        if self.arrival_date and self.departure_date and self.departure_date <= self.arrival_date:
            raise ValidationError("departure_date must be after arrival_date")
        # rule: a refused application keeps its date and reason
        if self.status == self.REJECTED and (not self.rejection_reason or not self.decision_date):
            raise ValidationError("A rejected application needs a reason and a decision date.")

    def missing_items(self):
        """Completeness check (Section 3.2). Returns a list of what is missing."""
        missing = []
        s = self.student
        for field in ("phone", "student_number", "course", "emergency_contact"):
            if not getattr(s, field):
                missing.append(f"student.{field}")
        if not s.university_id:
            missing.append("student.university")
        if not s.documents.exists():
            missing.append("supporting document")
        if self.preferred_type and self.preferred_type.guarantor_policy == "mandatory" \
                and not self.guarantor_id:
            missing.append("guarantor")
        return missing

    def __str__(self):
        return f"Application {self.student} / {self.academic_period} ({self.status})"


class ApplicationChoice(BaseModel):
    """Ranked choices of residence."""
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="choices")
    residence = models.ForeignKey("residences.Residence", on_delete=models.CASCADE,
                                  related_name="+")
    preference_order = models.PositiveSmallIntegerField()

    class Meta:
        unique_together = ("application", "preference_order")
        ordering = ["application", "preference_order"]


class Proposal(BaseModel):
    PENDING, ACCEPTED, DECLINED, EXPIRED = "pending", "accepted", "declined", "expired"
    STATUS_CHOICES = [(PENDING, "Pending"), (ACCEPTED, "Accepted"),
                      (DECLINED, "Declined"), (EXPIRED, "Expired")]

    application = models.ForeignKey(Application, on_delete=models.CASCADE,
                                    related_name="proposals")
    room = models.ForeignKey("residences.Room", on_delete=models.PROTECT,
                             related_name="proposals")
    proposal_date = models.DateField(auto_now_add=True)
    arrival_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)

    def __str__(self):
        return f"Proposal {self.room} -> {self.application.student}"


class Reservation(BaseModel):
    PENDING, CONFIRMED, CANCELLED, COMPLETED = "pending", "confirmed", "cancelled", "completed"
    STATUS_CHOICES = [(PENDING, "To confirm"), (CONFIRMED, "Confirmed"),
                      (CANCELLED, "Cancelled"), (COMPLETED, "Completed")]

    proposal = models.OneToOneField(Proposal, on_delete=models.PROTECT,
                                    related_name="reservation")
    # room and student are copied from the proposal to make the overlap checks simple
    room = models.ForeignKey("residences.Room", on_delete=models.PROTECT,
                             related_name="reservations")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT,
                                related_name="reservations")
    reservation_date = models.DateField(auto_now_add=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)

    def clean(self):
        if self.end_date <= self.start_date:
            raise ValidationError("end_date must be after start_date")
        if self.status != self.CONFIRMED:
            return
        others = Reservation.objects.filter(
            status=self.CONFIRMED, start_date__lte=self.end_date, end_date__gte=self.start_date
        ).exclude(pk=self.pk)
        # RULE 1: a room cannot have two confirmed reservations on overlapping periods
        if others.filter(room=self.room_id).exists():
            raise ValidationError("This room already has a confirmed reservation on this period.")
        # RULE 2: a student cannot have two incompatible confirmed reservations
        if others.filter(student=self.student_id).exists():
            raise ValidationError("This student already has a confirmed reservation on this period.")
        # RULE 3: a room in maintenance / unavailable cannot be reserved
        if not self.room.is_available_ignoring_reservations(self.start_date, self.end_date):
            raise ValidationError("The room is under maintenance / unavailable on this period.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Reservation {self.room} {self.start_date} -> {self.end_date}"
