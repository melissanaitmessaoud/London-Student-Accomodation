from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from core.permissions import MAINTENANCE, STAFF, role_required, user_has_role
from core.services import audit, notify_student
from core.ui import Link, button, page_detail, page_form, page_table, run

from . import forms as f
from . import services
from .models import Complaint, MaintenanceRequest


def _is_staff(request):
    return user_has_role(request.user, STAFF)


def _student(request):
    student = getattr(request.user, "student_profile", None)
    if student is None:
        raise PermissionDenied
    return student


@role_required([])
def request_list(request):
    qs = MaintenanceRequest.objects.select_related("room", "shared_facility", "student")
    form = None
    if _is_staff(request):
        form = f.RequestFilter(request.GET or None)
        if form.is_valid():
            d = form.cleaned_data
            if d["residence"]:
                qs = qs.filter(Q(room__floor__building__residence=d["residence"])
                               | Q(shared_facility__residence=d["residence"]))
            lookups = {"room": "room", "category": "category", "urgency": "urgency",
                       "status": "status", "technician": "assigned_to",
                       "date_from": "created_at__date__gte", "date_to": "created_at__date__lte"}
            qs = qs.filter(**{v: d[k] for k, v in lookups.items() if d[k]})
            if d["late_only"]:
                qs = qs.filter(services.late_filter())
    else:
        qs = qs.filter(student=_student(request))
    late = set(MaintenanceRequest.objects.filter(services.late_filter())
               .values_list("pk", flat=True))
    rows = [[Link(f"MR-{m.number:06d}", reverse("request_detail", args=[m.pk])), m.student,
             m.room or m.shared_facility, m.get_category_display(), m.get_urgency_display(),
             m.get_status_display(), "LATE" if m.pk in late else ""] for m in qs]
    return page_table(request, "Maintenance requests",
                      ["Number", "Student", "Place", "Category", "Urgency", "Status", ""],
                      rows, form,
                      [button("New request", "request_create", post=False)])


@role_required([])
def request_create(request):
    student = None if _is_staff(request) else _student(request)
    form = f.RequestForm(request.POST or None, request.FILES or None, student=student)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if run(request, lambda: services.open_request(item), "Request sent."):
            return redirect("request_detail", pk=item.pk)
    return page_form(request, "New maintenance request", form, reverse("request_list"))


def _get_request(request, pk):
    item = get_object_or_404(MaintenanceRequest, pk=pk)
    if not _is_staff(request) and item.student_id != _student(request).pk:
        raise PermissionDenied
    return item


@role_required([])
def request_detail(request, pk):
    m = _get_request(request, pk)
    buttons = []
    if user_has_role(request.user, MAINTENANCE):
        buttons.append(button("Handle", "request_handle", pk, post=False))
    if user_has_role(request.user, ["residence_manager"]) and m.room:
        buttons.append(button("Make room unavailable", "request_block", pk, post=False,
                              style="outline-danger"))
    if not _is_staff(request) and m.status == "resolved":
        buttons.append(button("Confirm and rate", "request_confirm", pk, post=False,
                              style="success"))
    fields = [
        ("Student", m.student), ("Place", m.room or m.shared_facility),
        ("Residence", m.room.residence if m.room else m.shared_facility.residence),
        ("Category", m.get_category_display()), ("Urgency", m.get_urgency_display()),
        ("Description", m.description), ("Created", m.created_at.date()),
        ("Target date", m.target_date or "-"), ("Technician", m.assigned_to or "-"),
        ("External provider", m.external_provider or "-"),
        ("Planned", m.planned_date or "-"), ("Diagnosis", m.diagnosis or "-"),
        ("Actions", m.actions_done or "-"), ("Duration (min)", m.duration_minutes or "-"),
        ("Resolved", m.resolved_at or "-"), ("Rating", m.rating or "-"),
        ("Photo", Link("open", m.photo.url) if m.photo else "-"),
    ]
    return page_detail(request, f"Request MR-{m.number:06d}", fields, m.get_status_display(),
                       buttons)


@role_required(MAINTENANCE)
def request_handle(request, pk):
    item = get_object_or_404(MaintenanceRequest, pk=pk)
    old = item.status
    form = f.HandleForm(request.POST or None, instance=item)
    back = reverse("request_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        if run(request, lambda: services.handle(form.instance, old), "Saved."):
            audit(request, "maintenance.handle", item, item.status)
            return redirect(back)
    return page_form(request, "Handle request", form, back)


@role_required(["residence_manager"])
def request_block(request, pk):
    item = get_object_or_404(MaintenanceRequest, pk=pk)
    form = f.BlockForm(request.POST or None)
    back = reverse("request_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if run(request, lambda: services.block_room(item, d["start_date"], d["end_date"],
                                                    request.user), "Room blocked."):
            audit(request, "room.block", item)
            return redirect(back)
    return page_form(request, "Declare the room unavailable", form, back)


@role_required([])
def request_confirm(request, pk):
    item = _get_request(request, pk)
    if _is_staff(request):
        raise PermissionDenied
    form = f.ConfirmForm(request.POST or None)
    back = reverse("request_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        if run(request, lambda: services.confirm(item, form.cleaned_data["rating"]),
               "Thank you."):
            return redirect(back)
    return page_form(request, "Confirm the problem is solved", form, back)


@role_required([])
def complaint_list(request):
    qs = Complaint.objects.select_related("student").order_by("-created_at")
    if not _is_staff(request):
        qs = qs.filter(student=_student(request))
    rows = [[Link(c.get_type_display(), reverse("complaint_detail", args=[c.pk])), c.student,
             c.created_at.date(), c.get_status_display()] for c in qs]
    return page_table(request, "Complaints", ["Type", "Student", "Date", "Status"], rows,
                      buttons=[button("New complaint", "complaint_create", post=False)])


@role_required([])
def complaint_create(request):
    student = None if _is_staff(request) else _student(request)
    form = f.ComplaintForm(request.POST or None, student=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("complaint_list")
    return page_form(request, "New complaint", form, reverse("complaint_list"))


@role_required([])
def complaint_detail(request, pk):
    c = get_object_or_404(Complaint, pk=pk)
    if not _is_staff(request) and c.student_id != _student(request).pk:
        raise PermissionDenied
    buttons = []
    if user_has_role(request.user, ["residence_manager", "reception"]):
        buttons.append(button("Respond", "complaint_respond", pk, post=False))
    fields = [("Student", c.student), ("Type", c.get_type_display()),
              ("Date", c.created_at.date()), ("Description", c.description),
              ("Response", c.response or "-"), ("Handled by", c.handled_by or "-")]
    return page_detail(request, "Complaint", fields, c.get_status_display(), buttons)


@role_required(["residence_manager", "reception"])
def complaint_respond(request, pk):
    item = get_object_or_404(Complaint, pk=pk)
    form = f.ResponseForm(request.POST or None, instance=item)
    back = reverse("complaint_detail", args=[pk])
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.handled_by = request.user
        obj.save()
        notify_student(obj.student, f"Your complaint is now: {obj.get_status_display()}.")
        audit(request, "complaint.respond", obj)
        return redirect(back)
    return page_form(request, "Respond to complaint", form, back)
