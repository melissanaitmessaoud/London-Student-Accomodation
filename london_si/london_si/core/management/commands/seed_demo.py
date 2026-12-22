"""Usage:  python manage.py seed_demo
Creates the roles + a small set of demo data (safe to run several times)."""
from datetime import date
from decimal import Decimal

from django.core.files.base import ContentFile

from django.core.management.base import BaseCommand

from accounts.models import Role, User
from applications.models import AcademicPeriod, Application, ApplicationChoice
from residences.models import (AccommodationType, Borough, Building, Equipment, Floor,
                               Price, Residence, Room, Service)
from students.models import Document, Student, University


class Command(BaseCommand):
    help = "Create roles and demo data"

    def handle(self, *args, **opts):
        roles = {}
        for code, _ in Role.CODE_CHOICES:
            roles[code], _ = Role.objects.get_or_create(code=code)

        # one demo account per staff role (password: Demo1234!)
        for code, _ in Role.CODE_CHOICES:
            if code == "student":
                continue
            email = f"{code}@lsl.test"
            if not User.objects.filter(email=email).exists():
                User.objects.create_user(
                    email=email, password="Demo1234!", first_name=code.split("_")[0].title(),
                    last_name="Demo", role=roles[code], is_staff=(code == "admin"),
                    is_superuser=(code == "admin"),
                )

        boroughs = {n: Borough.objects.get_or_create(name=n)[0]
                    for n in ["Camden", "Greenwich", "Islington", "Southwark", "Tower Hamlets"]}
        types = {}
        for t, label in AccommodationType.TYPE_CHOICES:
            types[t], _ = AccommodationType.objects.get_or_create(
                type=t, defaults={"private_bathroom": t in ("en_suite", "studio")})
        for n in ["Internet", "Laundry", "Reception"]:
            Service.objects.get_or_create(name=n)
        for n in ["Desk", "Wardrobe", "Fridge"]:
            Equipment.objects.get_or_create(name=n)
        University.objects.get_or_create(name="University College London")
        AcademicPeriod.objects.get_or_create(
            label="2026/2027", defaults={"start_date": date(2026, 9, 14),
                                         "end_date": date(2027, 6, 30)})

        res, created = Residence.objects.get_or_create(
            code="CAM01", defaults={"name": "Camden House", "address": "1 High St",
                                    "postcode": "NW1 0AA", "borough": boroughs["Camden"]})
        if created:
            b = Building.objects.create(name="Block A", residence=res)
            for n in (0, 1):
                f = Floor.objects.create(building=b, floor_number=n)
                for i in range(1, 4):
                    Room.objects.create(floor=f, room_number=f"{n}{i:02d}",
                                        accommodation_type=types["en_suite"])
            Price.objects.create(residence=res, accommodation_type=types["en_suite"],
                                 amount=Decimal("250.00"), payment_frequency="weekly",
                                 start_date=date(2026, 9, 1), included_charges="Internet, water")
        self.seed_students(res, types)
        self.stdout.write(self.style.SUCCESS("Demo data ready. Staff password: Demo1234!"))

    def seed_students(self, res, types):
        """Two applications under review (one complete) + one incomplete student."""
        uni = University.objects.first()
        period = AcademicPeriod.objects.first()
        demo = [("Amara", "Okafor", "amara@student.test", True),
                ("Liam", "Chen", "liam@student.test", True),
                ("Sofia", "Rossi", "sofia@student.test", False)]
        for first, last, email, complete in demo:
            student, created = Student.objects.get_or_create(email=email, defaults=dict(
                first_name=first, last_name=last, phone="07000 000000" if complete else "",
                student_number=f"UCL{abs(hash(email)) % 10000:04d}" if complete else "",
                course="Computer Science", emergency_contact="Parent 07111 111111",
                university=uni))
            if not created:
                continue
            if complete:
                doc = Document(student=student, file_name="enrolment_letter.txt",
                               document_type="Enrolment letter")
                doc.file.save("enrolment_letter.txt", ContentFile(b"demo"), save=True)
            app = Application.objects.create(
                student=student, academic_period=period, arrival_date=date(2026, 9, 14),
                departure_date=date(2027, 6, 30), preferred_type=types["en_suite"],
                budget=Decimal("300"), channel="online",
                status="under_review" if complete else "draft")
            ApplicationChoice.objects.create(application=app, residence=res, preference_order=1)
