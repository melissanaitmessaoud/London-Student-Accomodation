"""Keep the history of every room status change, wherever it comes from."""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Room, RoomStatusHistory


@receiver(pre_save, sender=Room)
def remember_status(sender, instance, raw=False, **kwargs):
    instance._old_status = None
    if not raw and not instance._state.adding:
        instance._old_status = sender.objects.filter(pk=instance.pk).values_list(
            "status", flat=True).first()


@receiver(post_save, sender=Room)
def write_history(sender, instance, created, **kwargs):
    old = getattr(instance, "_old_status", None)
    if old and old != instance.status:
        RoomStatusHistory.objects.create(
            room=instance, old_status=old, new_status=instance.status,
            changed_by=getattr(instance, "_changed_by", None),
            comment=getattr(instance, "_comment", ""))
