from django.conf import settings
from django.db import models

from core.models import BaseModel


class University(BaseModel):
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=255, blank=True)
    website = models.URLField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name_plural = "universities"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Guarantor(BaseModel):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    relationship = models.CharField(max_length=100, blank=True)  # relation with the student
    PENDING, VERIFIED, REJECTED = "pending", "verified", "rejected"
    VERIFICATION_CHOICES = [(PENDING, "Pending"), (VERIFIED, "Verified"), (REJECTED, "Rejected")]
    verification_status = models.CharField(
        max_length=10, choices=VERIFICATION_CHOICES, default=PENDING
    )

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Student(BaseModel):
    # nullable: an application can be entered by an agent at the desk (no account yet)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="student_profile",
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    current_address = models.CharField(max_length=255, blank=True)
    student_number = models.CharField(max_length=50, blank=True)
    course = models.CharField(max_length=150, blank=True)
    academic_level = models.CharField(max_length=50, blank=True)
    study_start_date = models.DateField(null=True, blank=True)
    expected_arrival_date = models.DateField(null=True, blank=True)
    emergency_contact = models.CharField(max_length=255, blank=True)
    university = models.ForeignKey(
        University, on_delete=models.PROTECT, null=True, blank=True, related_name="students"
    )

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Document(BaseModel):
    """Supporting document of a student OR of a guarantor."""
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, null=True, blank=True, related_name="documents"
    )
    guarantor = models.ForeignKey(
        Guarantor, on_delete=models.CASCADE, null=True, blank=True, related_name="documents"
    )
    file_name = models.CharField(max_length=255)
    document_type = models.CharField(max_length=100)  # enrolment letter, ID, ...
    file = models.FileField(upload_to="documents/")
    submission_date = models.DateField(auto_now_add=True)

    def clean(self):
        from django.core.exceptions import ValidationError
        if not self.student and not self.guarantor:
            raise ValidationError("A document belongs to a student or a guarantor.")

    def __str__(self):
        return self.file_name
