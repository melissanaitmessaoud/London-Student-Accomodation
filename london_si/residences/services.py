"""Room status changes and price selection."""
from datetime import date, timedelta

from django.db.models import Q

from .models import Price, Room, RoomStatusPeriod

BLOCKING = [Room.MAINTENANCE, Room.UNAVAILABLE]


def set_room_status(room, status, user=None, comment=""):
    """Change the status; the history line is written by residences/signals.py."""
    if room.status != status:
        room._changed_by, room._comment = user, comment
        room.status = status
        room.save()


def release_room(room, user=None):
    """Preparation finished: end the current blocking periods and make the room available."""
    today = date.today()
    current = RoomStatusPeriod.objects.filter(room=room, status__in=BLOCKING).filter(
        Q(end_date__isnull=True) | Q(end_date__gte=today), start_date__lte=today)
    current.filter(start_date__gte=today).delete()
    current.update(end_date=today - timedelta(days=1))
    set_room_status(room, Room.AVAILABLE, user, "Room ready")


def price_for(residence_id, type_id, day):
    return (Price.objects.filter(residence_id=residence_id, accommodation_type_id=type_id,
                                 start_date__lte=day)
            .filter(Q(end_date__isnull=True) | Q(end_date__gte=day))
            .order_by("-start_date").first())
