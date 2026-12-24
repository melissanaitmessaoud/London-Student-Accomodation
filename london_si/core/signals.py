"""Journal of logins and logouts."""
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from .services import audit


@receiver(user_logged_in)
def logged_in(sender, request, user, **kwargs):
    if request:
        audit(request, "login", user)


@receiver(user_logged_out)
def logged_out(sender, request, user, **kwargs):
    if user and request:
        audit(request, "logout", user)
