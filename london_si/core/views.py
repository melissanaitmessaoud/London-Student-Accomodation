"""Role-based dashboards, shortcuts and protected media files."""
import posixpath
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.static import serve
from django.conf import settings

from accounts.models import Shortcut
from agreements.models import Agreement, Inspection, RightToRentCheck
from applications.models import Application, Reservation
from finance import services as finance
from finance.models import Invoice, Payment
from maintenance.models import MaintenanceRequest
from maintenance.services import DONE, late_filter
from residences.models import Residence, Room
from students.models import Document

from .permissions import ADMISSIONS, STAFF, user_has_role

# key -> (label, url name, roles allowed)
SHORTCUTS = {
    "new_application": ("New application", "application_create", ADMISSIONS),
    "new_room": ("Add a room", "room_create", ["residence_manager"]),
    "availability": ("Check availability", "availability", STAFF),
    "invoices": ("Invoices", "invoice_list", ["finance_officer"]),
    "maintenance": ("Maintenance requests", "request_list", STAFF),
    "reports": ("Reports", "reports", ["residence_manager", "finance_officer",
                                       "accommodation_officer"]),
}


def _card(label, value, url_name=None, query="", group="Overview", alert=False):
    return {"label": label, "value": value, "group": group, "alert": alert,
            "url": reverse(url_name) + query if url_name else ""}


def _student_cards(user, student):
    app = student.applications.order_by("-created_at").first()
    res = student.reservations.order_by("-created_at").first()
    due = finance.open_invoices(student)
    return [
        _card("Application", app.get_status_display() if app else "None", "my_applications"),
        _card("Reservation", res.get_status_display() if res else "None", "my_stay"),
        _card("Next due date", due[0].due_date if due else "-", "my_stay"),
        _card("Balance (GBP)", sum(i.balance for i in due), "my_stay"),
        _card("Open maintenance requests",
              student.maintenance_requests.exclude(status__in=DONE).count(), "request_list"),
        _card("Unread messages", user.notifications.filter(is_read=False).count(),
              "notifications"),
    ]


def _staff_cards(user):
    today, soon = timezone.localdate(), timezone.localdate() + timedelta(days=14)
    cards = []
    if user_has_role(user, ADMISSIONS):
        apps = Application.objects
        cards += [
            _card("New applications (7 days)",
                  apps.filter(submission_date__gte=today - timedelta(days=7)).count(),
                  "application_list"),
            _card("Incomplete files", apps.filter(status="incomplete").count(),
                  "application_list", "?status=incomplete", alert=True),
            _card("Waiting for a decision", apps.filter(status="under_review").count(),
                  "application_list", "?status=under_review"),
            _card("Reservations to confirm",
                  Reservation.objects.filter(status="pending").count(),
                  "reservation_list", "?status=pending"),
        ]
        for card in cards[-4:]:
            card["group"] = "Admissions"
    if user_has_role(user, ["residence_manager", "maintenance"]):
        by = dict(Room.objects.values_list("status").annotate(n=Count("id")).order_by())
        confirmed = Reservation.objects.filter(status="confirmed")
        open_requests = MaintenanceRequest.objects.exclude(status__in=DONE)
        cards += [
            _card("Occupied rooms", by.get("occupied", 0), "room_list", "?status=occupied"),
            _card("Available rooms", by.get("available", 0), "room_list", "?status=available"),
            _card("Unavailable / maintenance",
                  by.get("unavailable", 0) + by.get("maintenance", 0), "room_list"),
            _card("Arrivals (14 days)",
                  confirmed.filter(start_date__range=(today, soon)).count(), "reservation_list"),
            _card("Departures (14 days)",
                  confirmed.filter(end_date__range=(today, soon)).count(), "reservation_list"),
            _card("Open incidents", open_requests.count(), "request_list"),
            _card("Late interventions", open_requests.filter(late_filter()).count(),
                  "request_list", "?late_only=on", alert=True),
        ]
        for card in cards[-7:]:
            card["group"] = "Rooms and residents"
    if user_has_role(user, ["finance_officer"]):
        finance.update_overdue()
        month = Payment.objects.filter(status="valid", payment_date__year=today.year,
                                       payment_date__month=today.month)
        unpaid = Invoice.objects.filter(status__in=finance.OPEN)
        cards += [
            _card("Due in 14 days", unpaid.filter(due_date__range=(today, soon)).count(),
                  "invoice_list"),
            _card("Received this month (GBP)", month.aggregate(t=Sum("amount"))["t"] or 0,
                  "payment_list"),
            _card("Late invoices", unpaid.filter(status="overdue").count(),
                  "invoice_list", "?status=overdue", alert=True),
            _card("Student balances (GBP)", sum(i.balance for i in unpaid), "balance_list"),
        ]
        for card in cards[-4:]:
            card["group"] = "Finance"
    if not cards:
        cards = [_card("Residences", Residence.objects.count(), "residence_list"),
                 _card("Rooms", Room.objects.count(), "room_list")]
    return cards


@login_required
def home(request):
    user = request.user
    student = getattr(user, "student_profile", None)
    allowed = {k: v for k, v in SHORTCUTS.items() if user_has_role(user, v[2])}
    if student:
        cards = _student_cards(user, student)
    elif user_has_role(user, STAFF):
        cards = _staff_cards(user)
    else:
        cards = []
    chosen = set(user.shortcuts.values_list("key", flat=True))
    return render(request, "home.html", {
        "cards": cards,
        "shortcuts": [(k, v[0], reverse(v[1]), k in chosen) for k, v in allowed.items()],
    })


@login_required
def save_shortcuts(request):
    if request.method == "POST":
        request.user.shortcuts.all().delete()
        for key in set(request.POST.getlist("key")) & set(SHORTCUTS):
            Shortcut.objects.create(user=request.user, key=key)
    return redirect("home")


def _may_read(user, path):
    student = getattr(user, "student_profile", None)
    if path.startswith(("documents/", "right_to_rent/")):
        if user_has_role(user, ADMISSIONS + ["residence_manager"]):
            return True
    elif user_has_role(user, STAFF):
        return True
    if not student:
        return False
    return (Document.objects.filter(file=path, student=student).exists()
            or RightToRentCheck.objects.filter(proof=path, student=student).exists()
            or Inspection.objects.filter(photo=path, agreement__students=student).exists()
            or MaintenanceRequest.objects.filter(photo=path, student=student).exists())


def protected_media(request, path):
    """Room and residence photos are public; every other upload is private."""
    clean = posixpath.normpath(path)
    if clean != path or clean.startswith(("/", "..")) or "\\" in path:
        raise PermissionDenied
    if not clean.startswith(("rooms/", "residences/")):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _may_read(request.user, clean):
            raise PermissionDenied
    return serve(request, clean, document_root=settings.MEDIA_ROOT)
