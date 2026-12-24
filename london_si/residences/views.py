from datetime import date, timedelta

from django import forms
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import render

from applications.models import Reservation
from core.permissions import STAFF, RoleRequiredMixin  # noqa: F401
from core import billing
from core.permissions import user_has_role

from .forms import BootstrapMixin, DateInput
from .models import AccommodationType, Borough, Equipment, Price, Residence, Room, RoomStatusPeriod


class AvailabilityForm(BootstrapMixin, forms.Form):
    start_date = forms.DateField(widget=DateInput())
    end_date = forms.DateField(widget=DateInput(), required=False)
    duration_weeks = forms.IntegerField(min_value=1, required=False,
                                        help_text="Used if no end date")
    postcode = forms.CharField(required=False)
    max_price = forms.DecimalField(min_value=0, required=False)
    price_unit = forms.ChoiceField(choices=Price.FREQUENCY_CHOICES, required=False)
    private_bathroom = forms.BooleanField(required=False)
    accessible = forms.BooleanField(required=False)
    equipment = forms.ModelMultipleChoiceField(Equipment.objects.all(), required=False)
    borough = forms.ModelChoiceField(Borough.objects.all(), required=False)
    residence = forms.ModelChoiceField(Residence.objects.filter(status="active"), required=False)
    accommodation_type = forms.ModelChoiceField(AccommodationType.objects.all(), required=False)

    def clean(self):
        data = super().clean()
        s, e = data.get("start_date"), data.get("end_date")
        if s and not e and data.get("duration_weeks"):
            e = data["end_date"] = s + timedelta(weeks=data["duration_weeks"])
        if s and not e:
            raise forms.ValidationError("Give an end date or a duration.")
        if s and e and e <= s:
            raise forms.ValidationError("The end date must be after the start date.")
        return data


def find_available_rooms(start, end, borough=None, residence=None, accommodation_type=None):
    """Rooms of active residences with NO confirmed reservation and NO maintenance /
    unavailability period overlapping [start, end]. Same rule as Room.is_available()."""
    reserved = Reservation.objects.filter(
        room=OuterRef("pk"), status=Reservation.CONFIRMED,
        start_date__lte=end, end_date__gte=start)
    blocked = RoomStatusPeriod.objects.filter(
        room=OuterRef("pk"), status__in=[Room.MAINTENANCE, Room.UNAVAILABLE],
        start_date__lte=end).filter(Q(end_date__isnull=True) | Q(end_date__gte=start))
    # a status set by hand, with no current dated period, also blocks the room
    dated = RoomStatusPeriod.objects.filter(
        room=OuterRef("pk"), status__in=[Room.MAINTENANCE, Room.UNAVAILABLE],
        end_date__gte=date.today())
    rooms = (Room.objects
             .filter(floor__building__residence__status=Residence.ACTIVE)
             .exclude(Exists(reserved)).exclude(Exists(blocked))
             .exclude(available_from__gt=start)
             .exclude(Q(status__in=[Room.MAINTENANCE, Room.UNAVAILABLE]) & ~Exists(dated))
             .select_related("accommodation_type", "floor__building__residence__borough"))
    if borough:
        rooms = rooms.filter(floor__building__residence__borough=borough)
    if residence:
        rooms = rooms.filter(floor__building__residence=residence)
    if accommodation_type:
        rooms = rooms.filter(accommodation_type=accommodation_type)
    return rooms


def _price_for(prices, room, day):
    """Price valid on `day` for the room's residence and type (most recent start wins)."""
    key = (room.floor.building.residence_id, room.accommodation_type_id)
    for p in prices.get(key, []):
        if p.start_date <= day and (p.end_date is None or p.end_date >= day):
            return p
    return None


def availability(request):
    from django.contrib.auth.views import redirect_to_login
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    form = AvailabilityForm(request.GET or None)
    results = None
    if request.GET and form.is_valid():
        d = form.cleaned_data
        rooms = list(find_available_rooms(d["start_date"], d["end_date"], d["borough"],
                                          d["residence"], d["accommodation_type"]))
        prices = {}
        for p in Price.objects.order_by("-start_date"):
            prices.setdefault((p.residence_id, p.accommodation_type_id), []).append(p)
        if d["postcode"]:
            code = d["postcode"].strip().upper()
            rooms = [r for r in rooms if r.residence.postcode.upper().startswith(code)]
        if d["private_bathroom"]:
            rooms = [r for r in rooms if r.accommodation_type.private_bathroom]
        if d["accessible"]:
            rooms = [r for r in rooms if r.accommodation_type.accessibility]
        if d["equipment"]:
            wanted = {e.pk for e in d["equipment"]}
            rooms = [r for r in rooms if wanted <= {e.pk for e in r.equipments.all()}]
        results = []
        for r in rooms:
            price = _price_for(prices, r, d["start_date"])
            row = {"room": r, "price": price}
            if price:
                count = len(billing.periods(d["start_date"], d["end_date"],
                                            price.payment_frequency))
                row.update(count=count, total=round(price.net_amount * count, 2),
                           unit="week(s)" if price.payment_frequency == "weekly" else "month(s)")
            if d["max_price"] is not None and (not price or billing.convert(
                    price.net_amount, price.payment_frequency,
                    d["price_unit"] or "weekly") > d["max_price"]):
                continue
            results.append(row)
    return render(request, "residences/availability.html", {
        "form": form, "results": results,
        "searched": bool(request.GET),
        "can_manage": user_has_role(request.user, ["accommodation_officer", "residence_manager"]),
    })
