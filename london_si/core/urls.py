from django.urls import path

from accounts.models import AuditLog

from . import views
from .crud import crud_urls

urlpatterns = [
    path("", views.home, name="home"),
    path("shortcuts/", views.save_shortcuts, name="save_shortcuts"),
    path("media/<path:path>", views.protected_media, name="media"),
]

urlpatterns += crud_urls(
    "audit", AuditLog, None, readonly=True, read_roles=["admin"], title="Audit journal",
    plural="audit-journal",
    columns=[("Date", "created_at"), ("User", "user"), ("Action", "action"),
             ("Object", "object_type"), ("Details", "details"), ("IP", "ip_address")],
    search_fields=["action", "user__email", "object_type"])
