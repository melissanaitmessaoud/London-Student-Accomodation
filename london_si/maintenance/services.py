"""Section 6: maintenance requests."""
from datetime import timedelta

from django.db.models import F, Q
from django.utils import timezone

from applications.services import RuleError
from core.services import notify_student
from residences.models import Room, RoomStatusPeriod
from residences.services import set_room_status

from .models import MaintenanceRequest as MR

TARGET_DAYS = {"critical": 1, "high": 3, "medium": 7, "low": 14}
DONE = [MR.RESOLVED, MR.CLOSED, MR.REJECTED]
NEXT = {
    MR.NEW: [MR.TO_QUALIFY, MR.PLANNED, MR.REJECTED],
    MR.TO_QUALIFY: [MR.PLANNED, MR.REJECTED],
    MR.PLANNED: [MR.IN_PROGRESS, MR.WAITING, MR.REJECTED],
    MR.IN_PROGRESS: [MR.WAITING, MR.RESOLVED],
    MR.WAITING: [MR.PLANNED, MR.IN_PROGRESS, MR.RESOLVED],
    MR.RESOLVED: [MR.CLOSED, MR.IN_PROGRESS],
}


def late_filter():
    """Open requests past their target date, or resolved after it."""
    today = timezone.localdate()
    return (Q(target_date__lt=today) & ~Q(status__in=DONE)) | Q(resolved_at__date__gt=F("target_date"))


def open_request(item):
    item.target_date = timezone.localdate() + timedelta(days=TARGET_DAYS[item.urgency])
    item.full_clean(exclude=["number"])
    item.save()


def handle(item, old_status):
    """item already holds the values of the handling form."""
    if item.status != old_status and item.status not in NEXT.get(old_status, []):
        raise RuleError("This status change is not allowed.")
    if item.status == MR.PLANNED and not (
            (item.assigned_to or item.external_provider) and item.planned_date):
        raise RuleError("Planning needs a technician or provider and a date.")
    if item.status == MR.RESOLVED and old_status != MR.RESOLVED:
        item.resolved_at = timezone.now()
    if item.status == MR.IN_PROGRESS and old_status == MR.RESOLVED:
        item.resolved_at, item.student_confirmed = None, False
    item.save()
    if item.status != old_status:
        notify_student(item.student,
                       f"Request MR-{item.number:06d} is now: {item.get_status_display()}.")


def confirm(item, rating):
    if item.status != MR.RESOLVED:
        raise RuleError("Only a resolved request can be confirmed.")
    item.student_confirmed, item.rating, item.status = True, rating, MR.CLOSED
    item.save()


def block_room(item, start, end, user):
    if not item.room:
        raise RuleError("This request is not about a room.")
    if end and end < start:
        raise RuleError("The end date must be after the start date.")
    RoomStatusPeriod.objects.create(
        room=item.room, status=Room.MAINTENANCE, start_date=start, end_date=end,
        reason=f"MR-{item.number:06d}", maintenance_request=item)
    today = timezone.localdate()
    if start <= today and (end is None or end >= today):
        set_room_status(item.room, Room.MAINTENANCE, user, f"MR-{item.number:06d}")
