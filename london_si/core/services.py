"""Small helpers shared by several apps."""
from accounts.models import AuditLog, Notification


def audit(request, action, obj, details=""):
    """Write a line in the audit journal (who did what, on which record)."""
    AuditLog.objects.create(
        user=request.user if getattr(request, "user", None) and request.user.is_authenticated
        else None,
        action=action, object_type=obj.__class__.__name__, object_id=str(obj.pk),
        details=details, ip_address=request.META.get("REMOTE_ADDR"),
    )


def notify_student(student, message):
    """Send an in-app notification if the student has an account."""
    if student.user_id:
        Notification.objects.create(user=student.user, message=message)
