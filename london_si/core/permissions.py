"""Role-based access. Use it on any view:

    class MyView(RoleRequiredMixin, ListView):
        allowed_roles = ["residence_manager"]      # the admin is always allowed

If allowed_roles is empty, any logged-in user can open the view.
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

ADMIN = "admin"
STAFF = ["accommodation_officer", "residence_manager", "finance_officer", "reception",
         "maintenance", "admin"]
# who may create / edit / delete reference data (residences, rooms, types, prices)
PROPERTY_MANAGERS = ["residence_manager", "admin"]
# who handles students, applications, proposals and reservations
ADMISSIONS = ["accommodation_officer", "reception", "admin"]


# who prepares agreements and inspections
AGREEMENT_STAFF = ["accommodation_officer", "residence_manager", "admin"]
FINANCE = ["finance_officer", "admin"]
MAINTENANCE = ["maintenance", "residence_manager", "admin"]


def user_has_role(user, roles):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role is not None and (user.role.code == ADMIN or user.role.code in roles)


class RoleRequiredMixin(LoginRequiredMixin):
    allowed_roles = []

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.allowed_roles and not user_has_role(request.user, self.allowed_roles):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


def role_required(roles):
    """Decorator for function views: login needed, then one of `roles` (admin always ok)."""
    from functools import wraps
    from django.contrib.auth.views import redirect_to_login

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if roles and not user_has_role(request.user, roles):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
