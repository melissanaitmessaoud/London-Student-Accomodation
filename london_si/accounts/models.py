import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from core.models import BaseModel


class Role(BaseModel):
    """ROLE table. One row per role, created by a data migration / seed."""

    STUDENT = "student"
    ACCOMMODATION_OFFICER = "accommodation_officer"
    RESIDENCE_MANAGER = "residence_manager"
    FINANCE_OFFICER = "finance_officer"
    RECEPTION = "reception"
    MAINTENANCE = "maintenance"
    ADMIN = "admin"
    CODE_CHOICES = [
        (STUDENT, "Student"),
        (ACCOMMODATION_OFFICER, "Accommodation Officer"),
        (RESIDENCE_MANAGER, "Residence Manager"),
        (FINANCE_OFFICER, "Finance Officer"),
        (RECEPTION, "Reception"),
        (MAINTENANCE, "Maintenance"),
        (ADMIN, "Administrator"),
    ]

    code = models.CharField(max_length=30, choices=CODE_CHOICES, unique=True)

    def __str__(self):
        return self.get_code_display()


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("The email is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """USER table. Login is done with the e-mail address.
    password_hash of the MLD = Django's `password` field (hashed)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(unique=True)
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, null=True, blank=True, related_name="users"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]
    objects = UserManager()

    def has_role(self, *codes):
        return self.role is not None and self.role.code in codes

    def __str__(self):
        return f"{self.first_name} {self.last_name} <{self.email}>"


class Notification(BaseModel):
    """NOTIFICATION table."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=500)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message[:50]


class AuditLog(BaseModel):
    """Journal of sensitive actions (required by the 'Securite' requirement).
    NEW table: it was missing from the MCD."""

    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=100)  # e.g. "payment.cancel"
    object_type = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action}"


class Shortcut(BaseModel):
    """Favourite features shown on a user's dashboard (Section 0)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="shortcuts")
    key = models.CharField(max_length=40)

    class Meta:
        unique_together = ("user", "key")
