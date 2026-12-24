from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.permissions import ADMISSIONS, STAFF, role_required
from core.services import audit, notify_student
from residences.models import Room

from . import services
from .forms import ChoiceForm, ProposalForm
from .models import Application, ApplicationChoice, Proposal, Reservation
from .services import RuleError


def _run(request, action, success_message):
    """Run a business action, show its message, never crash on a RuleError."""
    try:
        result = action()
    except RuleError as e:
        messages.error(request, str(e))
        return None, False
    messages.success(request, success_message)
    return result, True


@role_required(STAFF)
def application_detail(request, pk):
    app = get_object_or_404(Application.objects.select_related(
        "student", "academic_period", "preferred_type", "preferred_borough", "guarantor"), pk=pk)
    return render(request, "applications/application_detail.html", {
        "app": app, "missing": app.missing_items(),
        "choices": app.choices.select_related("residence"), "choice_form": ChoiceForm(),
        "proposals": app.proposals.select_related("room__floor__building__residence"),
        "can_write": request.user.is_superuser or (request.user.role and
                     request.user.role.code in ADMISSIONS),
    })


@role_required(ADMISSIONS)
@require_POST
def application_action(request, pk, action):
    app = get_object_or_404(Application, pk=pk)
    if action == "submit":
        try:
            missing = services.submit_for_review(app)
        except RuleError as e:
            messages.error(request, str(e))
        else:
            if missing:
                messages.warning(request, "Application incomplete, missing: " + ", ".join(missing))
            else:
                messages.success(request, "Application submitted for review.")
    elif action in ("accepted", "rejected", "waitlisted"):
        reason = request.POST.get("reason", "")
        _, ok = _run(request, lambda: services.decide(app, request.user, action, reason),
                     f"Application {action}.")
        if ok:
            audit(request, f"application.{action}", app, reason)
            notify_student(app.student, f"Your application is now: {app.get_status_display()}.")
    elif action == "withdraw":
        _run(request, lambda: services.withdraw(app), "Application withdrawn.")
    return redirect("application_detail", pk=app.pk)


@role_required(ADMISSIONS)
@require_POST
def choice_add(request, pk):
    app = get_object_or_404(Application, pk=pk)
    form = ChoiceForm(request.POST)
    if form.is_valid():
        residence = form.cleaned_data["residence"]
        if app.choices.filter(residence=residence).exists():
            messages.error(request, "This residence is already in the list.")
        else:
            order = (app.choices.order_by("-preference_order").values_list(
                "preference_order", flat=True).first() or 0) + 1
            ApplicationChoice.objects.create(application=app, residence=residence,
                                             preference_order=order)
            messages.success(request, "Choice added.")
    return redirect("application_detail", pk=app.pk)


@role_required(ADMISSIONS)
@require_POST
def choice_delete(request, pk):
    choice = get_object_or_404(ApplicationChoice, pk=pk)
    app = choice.application
    choice.delete()
    # keep the ranking 1..n without holes
    for i, c in enumerate(app.choices.order_by("preference_order"), start=1):
        if c.preference_order != i:
            c.preference_order = i
            c.save()
    return redirect("application_detail", pk=app.pk)


@role_required(ADMISSIONS)
def proposal_create(request, pk):
    app = get_object_or_404(Application, pk=pk)
    if app.status != Application.ACCEPTED:
        messages.error(request, "Only an accepted application can receive a proposal.")
        return redirect("application_detail", pk=app.pk)
    rooms = list(services.rooms_for_proposal(app))
    # rooms of the student's preferred residences first, in their order of preference
    rank = {c.residence_id: c.preference_order for c in app.choices.all()}
    rooms.sort(key=lambda r: (rank.get(r.floor.building.residence_id, 99), str(r)))
    form = ProposalForm(request.POST or None, initial={"arrival_date": app.arrival_date})
    if request.method == "POST" and form.is_valid():
        room = get_object_or_404(Room, pk=request.POST.get("room"))
        proposal, ok = _run(
            request, lambda: services.create_proposal(
                app, room, form.cleaned_data["arrival_date"], form.cleaned_data["expiry_date"]),
            "Proposal created.")
        if ok:
            audit(request, "proposal.create", proposal, str(room))
            notify_student(app.student, f"A room has been proposed to you: {room}.")
            return redirect("proposal_detail", pk=proposal.pk)
    return render(request, "applications/proposal_form.html",
                  {"app": app, "rooms": rooms, "rank": rank, "form": form})


@role_required(ADMISSIONS)
@require_POST
def proposal_respond(request, pk, answer):
    proposal = get_object_or_404(Proposal, pk=pk)
    reservation, ok = _run(
        request, lambda: services.respond_to_proposal(proposal, answer == "accept"),
        "Proposal accepted, reservation created." if answer == "accept" else "Proposal declined.")
    if ok and reservation:
        audit(request, "reservation.create", reservation)
        return redirect("reservation_detail", pk=reservation.pk)
    return redirect("proposal_detail", pk=proposal.pk)


@role_required(ADMISSIONS)
@require_POST
def reservation_action(request, pk, action):
    reservation = get_object_or_404(Reservation, pk=pk)
    status = {"confirm": Reservation.CONFIRMED, "cancel": Reservation.CANCELLED}[action]
    _, ok = _run(request, lambda: services.change_reservation(reservation, status),
                 f"Reservation {status}.")
    if ok:
        audit(request, f"reservation.{status}", reservation)
        notify_student(reservation.student, f"Your reservation for {reservation.room} is {status}.")
    return redirect("reservation_detail", pk=reservation.pk)
