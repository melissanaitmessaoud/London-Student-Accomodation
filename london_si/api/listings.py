"""A "home" shown in React = one residence + one accommodation type.
Availability and prices come from the existing business rules."""
from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from django.utils import timezone

from core import billing
from residences.models import Room
from residences.services import price_for
from residences.views import find_available_rooms
from students.models import University

DEFAULT_WEEKS = 44


def distance_km(a_lat, a_lng, b_lat, b_lng):
    a_lat, a_lng, b_lat, b_lng = map(radians, map(float, (a_lat, a_lng, b_lat, b_lng)))
    h = sin((b_lat - a_lat) / 2) ** 2 + cos(a_lat) * cos(b_lat) * sin((b_lng - a_lng) / 2) ** 2
    return round(12742 * asin(sqrt(h)), 1)


def _coords(obj):
    if obj.latitude is None or obj.longitude is None:
        return None
    return [float(obj.latitude), float(obj.longitude)]


def build(move_in=None, weeks=DEFAULT_WEEKS, university=None):
    """All homes with at least one free room for the whole stay."""
    start = move_in or timezone.localdate()
    end = start + timedelta(weeks=weeks)
    groups = {}
    for room in find_available_rooms(start, end).prefetch_related(
            "equipments", "accommodation_type__services"):
        groups.setdefault((room.residence.pk, room.accommodation_type_id), []).append(room)
    homes = []
    for (residence_id, type_id), rooms in groups.items():
        room, kind = rooms[0], rooms[0].accommodation_type
        residence = room.residence
        price = price_for(residence_id, type_id, start)
        weekly = monthly = None
        if price:
            weekly = float(billing.convert(price.net_amount, price.payment_frequency, "weekly"))
            monthly = float(billing.convert(price.net_amount, price.payment_frequency, "monthly"))
        amenities = sorted({e.name for r in rooms for e in r.equipments.all()}
                           | {s.name for s in kind.services.all()})
        photos = [r.photo.url for r in rooms if r.photo]
        if residence.photo:
            photos.insert(0, residence.photo.url)
        location = _coords(residence)
        km = None
        if university and location and _coords(university):
            km = distance_km(*location, *_coords(university))
        surfaces = [float(r.surface_area) for r in rooms if r.surface_area]
        homes.append({
            "id": f"{residence_id}_{type_id}", "residenceId": str(residence_id),
            "typeId": str(type_id), "name": residence.name, "code": residence.code,
            "type": kind.type, "typeLabel": kind.get_type_display(),
            "borough": residence.borough.name, "address": residence.address,
            "postcode": residence.postcode, "location": location,
            "weekly": weekly, "monthly": monthly,
            "includedCharges": price.included_charges if price else "",
            "privateBathroom": kind.private_bathroom, "furnished": bool(kind.furniture),
            "furniture": kind.furniture, "accessibility": kind.accessibility,
            "capacity": max(r.capacity for r in rooms),
            "surface": min(surfaces) if surfaces else None,
            "amenities": amenities, "freeRooms": len(rooms), "photos": photos,
            "description": residence.description, "distanceKm": km,
            "guarantor": kind.get_guarantor_policy_display(),
        })
    return homes


def nearby_universities(residence):
    here = _coords(residence)
    if not here:
        return []
    found = [{"name": u.name, "km": distance_km(*here, *_coords(u)), "location": _coords(u)}
             for u in University.objects.all() if _coords(u)]
    return sorted(found, key=lambda x: x["km"])[:4]
