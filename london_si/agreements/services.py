"""Section 4: agreement life cycle.
draft -> sent -> accepted -> (check-in) active -> (check-out + closing) ended"""
from django.db import transaction
from django.utils import timezone

from applications.models import Reservation
from applications.services import RuleError
from core import billing
from core.services import notify_student
from finance import services as finance
from finance.models import SecurityDeposit
from residences.models import Room
from residences.services import price_for, release_room, set_room_status

from .models import Agreement, Inspection, RightToRentCheck


def _need(condition, message):
    if not condition:
        raise RuleError(message)


@transaction.atomic
def create_agreement(reservation, billing_frequency, deposit_amount, house_rules):
    _need(reservation.status == Reservation.CONFIRMED, "Confirm the reservation first.")
    _need(not reservation.agreements.exclude(status=Agreement.CANCELLED).exists(),
          "This reservation already has an agreement.")
    room = reservation.room
    price = price_for(room.residence.pk, room.accommodation_type_id, reservation.start_date)
    _need(price, "No price is defined for this residence and room type at the start date.")
    services = ", ".join(s.name for s in room.accommodation_type.services.all())
    version = reservation.agreements.count() + 1
    agreement = Agreement.objects.create(
        reservation=reservation, room=room, version=version,
        start_date=reservation.start_date, end_date=reservation.end_date,
        billing_frequency=billing_frequency,
        rent_amount=billing.convert(price.net_amount, price.payment_frequency, billing_frequency),
        included_services=", ".join(x for x in (price.included_charges, services) if x),
        house_rules=house_rules)
    agreement.students.add(reservation.student)
    if deposit_amount:
        SecurityDeposit.objects.create(agreement=agreement, amount=deposit_amount)
    return agreement


def add_occupant(agreement, student):
    _need(agreement.status == Agreement.DRAFT, "Occupants can only be changed on a draft.")
    _need(agreement.students.count() < agreement.room.capacity, "The room is at full capacity.")
    agreement.students.add(student)


def send(agreement):
    _need(agreement.status == Agreement.DRAFT, "Only a draft can be sent.")
    agreement.status, agreement.sent_date = Agreement.SENT, timezone.localdate()
    agreement.save()
    for student in agreement.students.all():
        notify_student(student, f"Your agreement for room {agreement.room} is ready to accept.")


@transaction.atomic
def accept(agreement):
    _need(agreement.status == Agreement.SENT, "Only a sent agreement can be accepted.")
    agreement.status = Agreement.ACCEPTED
    agreement.save()
    finance.generate_schedule(agreement)


@transaction.atomic
def revise(agreement):
    """New version (draft); the old one is kept in the history as cancelled."""
    _need(agreement.status in (Agreement.DRAFT, Agreement.SENT),
          "Only a draft or sent agreement can be revised.")
    students = list(agreement.students.all())
    deposit = SecurityDeposit.objects.filter(agreement=agreement).first()
    agreement.status = Agreement.CANCELLED
    agreement.save()
    agreement.pk = None
    agreement.id = Agreement._meta.pk.get_default()
    agreement._state.adding = True
    agreement.version = Agreement.objects.filter(reservation=agreement.reservation).count() + 1
    agreement.status, agreement.sent_date = Agreement.DRAFT, None
    agreement.save()
    agreement.students.set(students)
    if deposit:
        deposit.agreement = agreement
        deposit.save()
    return agreement


@transaction.atomic
def cancel(agreement):
    _need(agreement.status in (Agreement.DRAFT, Agreement.SENT, Agreement.ACCEPTED),
          "This agreement can no longer be cancelled.")
    _need(not any(i.amount_paid for i in agreement.invoices.all()),
          "Payments exist: cancel them first.")
    agreement.invoices.update(status="cancelled")
    agreement.status = Agreement.CANCELLED
    agreement.save()


def right_to_rent_ok(agreement):
    for student in agreement.students.all():
        last = (RightToRentCheck.objects.filter(agreement=agreement, student=student)
                .order_by("-check_date", "-created_at").first())
        if not last or last.result != RightToRentCheck.PASSED:
            return False
    return True


@transaction.atomic
def check_in(agreement, inspection, user):
    _need(agreement.status == Agreement.ACCEPTED, "The agreement must be accepted.")
    _need(right_to_rent_ok(agreement), "Every occupant needs a passed Right to Rent check.")
    deposit = SecurityDeposit.objects.filter(agreement=agreement).first()
    _need(not deposit or deposit.status == SecurityDeposit.HELD, "Collect the deposit first.")
    inspection.agreement, inspection.type = agreement, Inspection.CHECK_IN
    inspection.save()
    agreement.status = Agreement.ACTIVE
    agreement.save()
    set_room_status(agreement.room, Room.OCCUPIED, user, "Check-in")


@transaction.atomic
def check_out(agreement, inspection, user):
    _need(agreement.status == Agreement.ACTIVE, "The agreement must be active.")
    _need(not agreement.inspections.filter(type=Inspection.CHECK_OUT).exists(),
          "Check-out is already recorded.")
    inspection.agreement, inspection.type = agreement, Inspection.CHECK_OUT
    inspection.save()
    # early departure: future invoices without payment are cancelled
    for invoice in agreement.invoices.filter(period_start__gt=inspection.inspection_date):
        if not invoice.amount_paid:
            invoice.status = "cancelled"
            invoice.save()
    set_room_status(agreement.room, Room.PREPARING, user, "Check-out")


@transaction.atomic
def close(agreement):
    _need(agreement.status == Agreement.ACTIVE, "The agreement must be active.")
    out = agreement.inspections.filter(type=Inspection.CHECK_OUT).first()
    _need(out, "Record the check-out first.")
    _need(out.keys_handed_over, "The keys have not been returned.")
    _need(not finance.outstanding(agreement), "Invoices are still unpaid.")
    deposit = SecurityDeposit.objects.filter(agreement=agreement).first()
    _need(not deposit or deposit.status in (SecurityDeposit.REFUNDED,
                                            SecurityDeposit.PARTIALLY_REFUNDED),
          "Settle the deposit first.")
    agreement.status = Agreement.ENDED
    agreement.save()
    reservation = agreement.reservation
    reservation.status = Reservation.COMPLETED
    reservation.save()


def room_ready(agreement, user):
    _need(agreement.status == Agreement.ENDED and agreement.room.status == Room.PREPARING,
          "The room can be released only after the file is closed.")
    release_room(agreement.room, user)
