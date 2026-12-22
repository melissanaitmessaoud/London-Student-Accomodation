from .permissions import PROPERTY_MANAGERS, STAFF, user_has_role


def nav(request):
    """Flags used by templates/base.html to show the right menu entries."""
    u = request.user
    return {
        "is_staff_role": user_has_role(u, STAFF),
        "can_manage_properties": user_has_role(u, PROPERTY_MANAGERS),
    }
