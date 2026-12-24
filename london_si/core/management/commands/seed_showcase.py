"""Fictional demo content for the React app.  python manage.py seed_showcase
The company, residences, prices and viewing times are invented for the project."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from residences.models import (AccommodationType, Borough, Building, Equipment, Floor, Price,
                               Residence, Room, Service, ViewingSlot)
from students.models import University

RESIDENCES = [  # code, name, borough, address, postcode, lat, lng, types, description
    ("CAM01", "Camden House", "Camden", "1 High St", "NW1 0AA", 51.5390, -0.1426,
     {"en_suite": 250},
     "Mornings here smell of coffee and canal water. The market is for weekends; the quiet "
     "side streets are for everything else."),
    ("GRE01", "Meridian Yard", "Greenwich", "12 Creek Road", "SE10 9SW", 51.4813, -0.0150,
     {"studio": 320, "single_room": 195},
     "River air, a park with the best view of the skyline, and a short ride when the city calls."),
    ("ISL01", "Canonbury Row", "Islington", "40 Upper Street", "N1 0PN", 51.5380, -0.1030,
     {"en_suite": 275, "shared_flat": 210},
     "Bookshops, small theatres and Georgian terraces. A neighbourhood that rewards slow walks."),
    ("SOU01", "Borough Wharf", "Southwark", "8 Tooley Street", "SE1 2TU", 51.5052, -0.0860,
     {"studio": 365},
     "Lunch from the market, lectures across the bridge, evenings beside the Thames."),
    ("TOW01", "Spitalfields Court", "Tower Hamlets", "22 Commercial Street", "E1 6LP",
     51.5197, -0.0750, {"single_room": 180, "shared_flat": 190},
     "Street art, late bagels and every cuisine you can name within ten minutes."),
]
UNIVERSITIES = [
    ("University College London", 51.5246, -0.1340),
    ("King's College London", 51.5115, -0.1160),
    ("University of Greenwich", 51.4827, -0.0055),
    ("Queen Mary University of London", 51.5241, -0.0404),
]


class Command(BaseCommand):
    help = "Add fictional residences, rooms, prices and viewing times"

    def handle(self, *args, **opts):
        call_command("seed_demo", verbosity=0)
        for name, lat, lng in UNIVERSITIES:
            uni, _ = University.objects.get_or_create(name=name)
            uni.latitude, uni.longitude = lat, lng
            uni.save()
        desk = Equipment.objects.get_or_create(name="Desk")[0]
        wardrobe = Equipment.objects.get_or_create(name="Wardrobe")[0]
        internet = Service.objects.get_or_create(name="Internet")[0]
        for kind in AccommodationType.objects.all():
            kind.furniture = kind.furniture or "Bed, desk, chair, wardrobe"
            kind.save()
            kind.services.add(internet)
        for code, name, borough, address, postcode, lat, lng, types, text in RESIDENCES:
            area = Borough.objects.get_or_create(name=borough)[0]
            residence, created = Residence.objects.get_or_create(code=code, defaults=dict(
                name=name, borough=area, address=address, postcode=postcode))
            residence.latitude, residence.longitude = Decimal(str(lat)), Decimal(str(lng))
            residence.description = residence.description or text
            residence.save()
            building = residence.buildings.first() or Building.objects.create(
                residence=residence, name="Block A")
            for level, (type_code, weekly) in enumerate(types.items(), start=2):
                kind = AccommodationType.objects.get(type=type_code)
                if not Room.objects.filter(floor__building=building,
                                           accommodation_type=kind).exists():
                    floor = Floor.objects.get_or_create(building=building, floor_number=level)[0]
                    for i in range(1, 4):
                        room = Room.objects.create(
                            floor=floor, room_number=f"{level}{i:02d}", accommodation_type=kind,
                            surface_area=14 + level * 2)
                        room.equipments.add(desk, wardrobe)
                Price.objects.get_or_create(
                    residence=residence, accommodation_type=kind, start_date=date(2026, 9, 1),
                    defaults=dict(amount=weekly, payment_frequency="weekly",
                                  included_charges="Internet, water, electricity"))
            today = timezone.localdate()
            for offset in range(1, 45):
                day = today + timedelta(days=offset)
                holiday = (day.month, day.day) in {(12, 25), (12, 26), (1, 1)}
                if day.weekday() in (1, 3, 5) and not holiday:
                    for hour in (10, 11, 14, 16):
                        ViewingSlot.objects.get_or_create(
                            residence=residence, starts_at=timezone.make_aware(
                                datetime.combine(day, time(hour, 30))))
        self.stdout.write(self.style.SUCCESS("Showcase data ready."))
