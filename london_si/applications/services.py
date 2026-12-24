r"""Business rules of the admissions flow (Section 3). Views only call these functions,
so the rules can be tested without the web layer.

    application:  draft/incomplete --submit--> under_review --decide--> accepted
                                                                    \-> rejected / waitlisted
    accepted application --propose room--> proposal (pending) --accept--> reservation (pending)
    reservation: pending --confirm--> confirmed   (overlap rules are checked here)
"""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from residences.services import set_room_status
from residences.views import find_available_rooms

from .models import Application, Proposal, Reservation

FINAL_APPLICATION = {Application.REJECTED, Application.WITHDRAWN}


class RuleError(Exception):
    """A business rule forbids the action. The message is shown to the user."""


def submit_for_review(app):
    """Completeness check: incomplete applications go back to the officer's to-do list."""
    if app.status not in (Application.DRAFT, Application.INCOMPLETE):
        raise RuleError("Only a draft or incomplete application can be submitted.")
    missing = app.missing_items()
    app.status = Application.INCOMPLETE if missing else Application.UNDER_REVIEW
    app.save()
    return missing


def decide(app, user, decision, reason=""):
    """decision: accepted | rejected | waitlisted"""
    if decision not in (Application.ACCEPTED, Application.REJECTED, Application.WAITLISTED):
        raise RuleError("Unknown decision.")
    if app.status not in (Application.UNDER_REVIEW, Application.WAITLISTED):
        raise RuleError("Only an application under review or on the waiting list can be decided.")
    if decision == Application.REJECTED and not reason.strip():
        raise RuleError("A reason is required to reject an application.")
    if decision == Application.ACCEPTED and app.missing_items():
        raise RuleError("The application is incomplete: " + ", ".join(app.missing_items()))
    app.status = decision
    app.decision_date = timezone.localdate()
    app.decided_by = user
    app.rejection_reason = reason.strip() if decision == Application.REJECTED else ""
    app.save()


def withdraw(app):
    if app.status in FINAL_APPLICATION:
        raise RuleError("This application is already closed.")
    app.status = Application.WITHDRAWN
    app.save()


def rooms_for_proposal(app):
    """Rooms that can be offered: free for the whole stay, of the preferred type if any,
    and not already offered to someone else (pending proposal)."""
    rooms = find_available_rooms(app.arrival_date, app.departure_date,
                                 accommodation_type=app.preferred_type)
    held = Proposal.objects.filter(status=Proposal.PENDING).exclude(application=app)
    return rooms.exclude(pk__in=held.values("room_id"))


def create_proposal(app, room, arrival_date, expiry_date=None):
    if app.status != Application.ACCEPTED:
        raise RuleError("Only an accepted application can receive a proposal.")
    if not rooms_for_proposal(app).filter(pk=room.pk).exists():
        raise RuleError("This room is not available for the whole stay.")
    if not (app.arrival_date <= arrival_date < app.departure_date):
        raise RuleError("The arrival date must be inside the requested stay.")
    expiry_date = expiry_date or timezone.localdate() + timedelta(days=7)
    # a new offer replaces the previous pending one of the same application
    app.proposals.filter(status=Proposal.PENDING).update(status=Proposal.DECLINED)
    return Proposal.objects.create(application=app, room=room, arrival_date=arrival_date,
                                   expiry_date=expiry_date)


def respond_to_proposal(proposal, accept):
    """The student accepts (-> pending reservation) or declines the offer."""
    if proposal.status != Proposal.PENDING:
        raise RuleError("This proposal has already been answered.")
    if proposal.expiry_date and proposal.expiry_date < timezone.localdate():
        # saved BEFORE raising, outside any transaction, so the new status is kept
        proposal.status = Proposal.EXPIRED
        proposal.save()
        raise RuleError("This proposal has expired.")
    if not accept:
        proposal.status = Proposal.DECLINED
        proposal.save()
        return None
    return _accept_proposal(proposal)


@transaction.atomic
def _accept_proposal(proposal):
    app = proposal.application
    if not find_available_rooms(proposal.arrival_date, app.departure_date).filter(
            pk=proposal.room_id).exists():
        raise RuleError("The room is no longer available for this period.")
    proposal.status = Proposal.ACCEPTED
    proposal.save()
    return Reservation.objects.create(
        proposal=proposal, room=proposal.room, student=app.student,
        start_date=proposal.arrival_date, end_date=app.departure_date,
        status=Reservation.PENDING)


def change_reservation(reservation, new_status):
    """confirm / cancel. Confirming runs the overlap rules of Reservation.clean()."""
    if reservation.status in (Reservation.CANCELLED, Reservation.COMPLETED):
        raise RuleError("This reservation is closed.")
    if new_status == Reservation.CONFIRMED and reservation.status != Reservation.PENDING:
        raise RuleError("Only a reservation to confirm can be confirmed.")
    if new_status == Reservation.CANCELLED and reservation.agreements.exclude(
            status="cancelled").exists():
        raise RuleError("Cancel the agreement of this reservation first.")
    reservation.status = new_status
    try:
        reservation.save()
    except ValidationError as e:
        raise RuleError(" ".join(e.messages))
    _sync_room(reservation)


def _sync_room(reservation):
    room = reservation.room
    if reservation.status == Reservation.CONFIRMED and room.status == room.AVAILABLE:
        set_room_status(room, room.RESERVED, comment="Reservation confirmed")
    elif reservation.status == Reservation.CANCELLED and room.status == room.RESERVED \
            and not room.reservations.filter(status=Reservation.CONFIRMED).exists():
        set_room_status(room, room.AVAILABLE, comment="Reservation cancelled")
