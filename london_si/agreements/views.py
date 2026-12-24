from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from applications.models import Reservation
from core.permissions import AGREEMENT_STAFF, STAFF, role_required, user_has_role
from core.services import audit
from core.ui import Link, button, page_detail, page_form, page_table, run, section
from residences.forms import BootstrapMixin
from residences.models import Residence, Room

from . import forms as f
from . import services
from .models import Agreement, Inspection


class FilterForm(BootstrapMixin, forms.Form):
    q = forms.CharField(required=False, label="Student")
    residence = forms.ModelChoiceField(Residence.objects.all(), required=False)
    status = forms.ChoiceField(choices=[("", "All")] + Agreement.STATUS_CHOICES, required=False)


@role_required(STAFF)
def agreement_list(request):
    form = FilterForm(request.GET or None)
    qs = Agreement.objects.select_related("room__floor__building__residence")
    if form.is_valid():
        d = form.cleaned_data
        if d["q"]:
            qs = qs.filter(Q(students__last_name__icontains=d["q"])
                           | Q(students__first_name__icontains=d["q"])).distinct()
        if d["residence"]:
            qs = qs.filter(room__floor__building__residence=d["residence"])
        if d["status"]:
            qs = qs.filter(status=d["status"])
    rows = [[Link(f"{a.room} v{a.version}", reverse("agreement_detail", args=[a.pk])),
             ", ".join(map(str, a.students.all())), a.start_date, a.end_date,
             a.get_status_display()] for a in qs]
    return page_table(request, "Accommodation agreements",
                      ["Agreement", "Occupants", "From", "To", "Status"], rows, form)


@role_required(AGREEMENT_STAFF)
def agreement_create(request, reservation_pk):
    reservation = get_object_or_404(Reservation, pk=reservation_pk)
    form = f.AgreementForm(request.POST or None)
    back = reverse("reservation_detail", args=[reservation.pk])
    if request.method == "POST" and form.is_valid():
        made = []
        if run(request, lambda: made.append(
                services.create_agreement(reservation, **form.cleaned_data)), "Agreement created."):
            audit(request, "agreement.create", made[0])
            return redirect("agreement_detail", pk=made[0].pk)
    return page_form(request, f"New agreement - {reservation.student}", form, back, "Generate")


def _get(request, pk):
    """Staff see every agreement; a student sees only their own."""
    agreement = get_object_or_404(Agreement, pk=pk)
    if user_has_role(request.user, STAFF):
        return agreement, user_has_role(request.user, AGREEMENT_STAFF)
    student = getattr(request.user, "student_profile", None)
    if student is None or not agreement.students.filter(pk=student.pk).exists() \
            or agreement.status == Agreement.DRAFT:
        raise PermissionDenied
    return agreement, False


@role_required([])
def agreement_detail(request, pk):
    a, staff = _get(request, pk)
    st, buttons = a.status, []
    act = lambda label, name, style="primary": button(label, "agreement_action", a.pk, name,
                                                      style=style)
    form_link = lambda label, step: button(label, "agreement_step", a.pk, step, post=False)
    if st == "sent" and (staff or not user_has_role(request.user, STAFF)):
        buttons.append(act("Accept agreement", "accept", "success"))
    if staff:
        if st == "draft":
            buttons += [act("Send to student", "send"), form_link("Add occupant", "occupant")]
        if st in ("draft", "sent"):
            buttons.append(act("New version", "revise", "outline-primary"))
        if st == "accepted":
            buttons += [form_link("Right to Rent check", "right-to-rent"),
                        form_link("Check-in", "check-in")]
        if st == "active":
            if not a.inspections.filter(type=Inspection.CHECK_OUT).exists():
                buttons.append(form_link("Check-out", "check-out"))
            else:
                buttons.append(act("Close file", "close", "success"))
        if st == "ended" and a.room.status == Room.PREPARING:
            buttons.append(act("Room is ready", "room-ready", "success"))
        if st in ("draft", "sent", "accepted"):
            buttons.append(act("Cancel agreement", "cancel", "outline-danger"))
    fields = [
        ("Residence", a.room.residence), ("Room", a.room), ("Version", a.version),
        ("Occupants", ", ".join(map(str, a.students.all()))),
        ("Duration", f"{a.start_date} to {a.end_date}"),
        ("Rent", f"GBP {a.rent_amount} ({a.get_billing_frequency_display()})"),
        ("Payment terms", "Due at the start of each billing period"),
        ("Included", a.included_services or "-"), ("House rules", a.house_rules or "-"),
        ("Sent on", a.sent_date or "-"),
    ]
    deposit = getattr(a, "deposit", None)
    if deposit:
        fields.append(("Deposit", Link(f"GBP {deposit.amount} - {deposit.get_status_display()}",
                                       reverse("deposit_detail", args=[deposit.pk]))))
    sections = [
        section("Right to Rent", ["Occupant", "Date", "Method", "Result", "Proof"], [
            [c.student, c.check_date, c.method, c.get_result_display(),
             Link("open", c.proof.url) if c.proof else "-"]
            for c in a.right_to_rent_checks.all()]),
        section("Inspections", ["Type", "Date", "Keys", "Remarks", "Damage (GBP)", "Photo"], [
            [i.get_type_display(), i.inspection_date, "Yes" if i.keys_handed_over else "No",
             i.remarks, i.damage_cost, Link("open", i.photo.url) if i.photo else "-"]
            for i in a.inspections.order_by("inspection_date", "created_at")]),
        section("Payment schedule", ["Invoice", "Due", "Amount", "Balance", "Status"], [
            [Link(i.number, reverse("invoice_detail", args=[i.pk])), i.due_date, i.amount_due,
             i.balance, i.get_status_display()] for i in a.invoices.all()]),
        section("Version history", ["Version", "Status", "Created"], [
            [Link(f"v{v.version}", reverse("agreement_detail", args=[v.pk])),
             v.get_status_display(), v.created_at.date()]
            for v in a.reservation.agreements.order_by("version")]),
    ]
    return page_detail(request, "Accommodation Agreement", fields, a.get_status_display(),
                       buttons, sections)


@role_required([])
@require_POST
def agreement_action(request, pk, action):
    a, staff = _get(request, pk)
    if not staff and not (action == "accept" and not user_has_role(request.user, STAFF)):
        raise PermissionDenied
    actions = {
        "send": lambda: services.send(a), "accept": lambda: services.accept(a),
        "cancel": lambda: services.cancel(a), "close": lambda: services.close(a),
        "room-ready": lambda: services.room_ready(a, request.user),
    }
    if action == "revise":
        made = []
        if run(request, lambda: made.append(services.revise(a)), "New version created."):
            return redirect("agreement_detail", pk=made[0].pk)
    elif action in actions:
        if run(request, actions[action], "Done."):
            audit(request, f"agreement.{action}", a)
    else:
        raise Http404
    return redirect("agreement_detail", pk=pk)


@role_required(AGREEMENT_STAFF)
def agreement_step(request, pk, step):
    """The forms of the agreement: occupant, right to rent, check-in, check-out."""
    a = get_object_or_404(Agreement, pk=pk)
    data, files = request.POST or None, request.FILES or None
    if step == "occupant":
        title, form = "Add occupant", f.OccupantForm(data)
        save = lambda: services.add_occupant(a, form.cleaned_data["student"])
    elif step == "right-to-rent":
        title, form = "Right to Rent check", f.RightToRentForm(data, files, agreement=a)

        def save():
            check = form.save(commit=False)
            check.agreement = a
            check.save()
    elif step == "check-in":
        title, form = "Check-in inspection", f.CheckInForm(data, files)
        save = lambda: services.check_in(a, form.save(commit=False), request.user)
    elif step == "check-out":
        title, form = "Check-out inspection", f.CheckOutForm(data, files)
        save = lambda: services.check_out(a, form.save(commit=False), request.user)
    else:
        raise Http404
    back = reverse("agreement_detail", args=[a.pk])
    if request.method == "POST" and form.is_valid() and run(request, save, "Saved."):
        audit(request, f"agreement.{step}", a)
        return redirect(back)
    return page_form(request, title, form, back)
