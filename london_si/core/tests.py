"""End-to-end tests of agreements, finance, maintenance, the student side and reports."""
from datetime import date
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from agreements import services as agreements
from agreements.models import Agreement
from applications import services as admissions
from applications.models import Application
from finance import services as finance
from finance.models import Payment
from maintenance.models import MaintenanceRequest
from residences.models import Room
from students.models import Student


class FullScenarioTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def user(self, role):
        return User.objects.get(email=f"{role}@lsl.test")

    def post(self, name, *args, data=None):
        return self.client.post(reverse(name, args=args), data or {})

    def reservation(self):
        app = Application.objects.get(student__email="amara@student.test")
        admissions.decide(app, self.user("accommodation_officer"), "accepted")
        room = Room.objects.order_by("room_number").first()
        proposal = admissions.create_proposal(app, room, app.arrival_date)
        res = admissions.respond_to_proposal(proposal, True)
        admissions.change_reservation(res, "confirmed")
        return res

    def test_agreement_payments_inspections_and_closing(self):
        res = self.reservation()
        self.client.force_login(self.user("admin"))
        today = timezone.localdate().isoformat()
        self.post("agreement_create", res.pk, data={
            "billing_frequency": "monthly", "deposit_amount": "500", "house_rules": "Quiet"})
        a = Agreement.objects.get()
        self.assertEqual(a.rent_amount, Decimal("1083.33"))
        self.post("agreement_action", a.pk, "send")
        self.post("agreement_action", a.pk, "accept")
        self.assertEqual(a.invoices.count(), 10)

        first = a.invoices.order_by("due_date").first()
        self.post("invoice_pay", first.pk, data={
            "amount": "100", "payment_date": today, "method": "card"})
        first.refresh_from_db()
        self.assertEqual(first.balance, Decimal("983.33"))

        self.post("agreement_step", a.pk, "right-to-rent", data={
            "student": res.student.pk, "check_date": today, "method": "share code",
            "result": "passed"})
        self.post("deposit_collect", a.deposit.pk)
        self.post("agreement_step", a.pk, "check-in",
                  data={"inspection_date": today, "keys_handed_over": "on"})
        a.refresh_from_db()
        self.assertEqual(a.status, "active")
        self.assertEqual(Room.objects.get(pk=a.room_id).status, "occupied")

        self.post("agreement_step", a.pk, "check-out", data={
            "inspection_date": today, "keys_handed_over": "on", "damage_cost": "50"})
        self.post("deposit_settle", a.deposit.pk,
                  data={"damage": "50", "arrears": "100", "reason": "Broken chair"})
        a.deposit.refresh_from_db()
        self.assertEqual(a.deposit.refunded_amount, Decimal("350"))

        owed = finance.outstanding(a)
        if owed:
            finance.record_payment(res.student, owed, date.today(), "bank_transfer", "",
                                   self.user("admin"))
        self.post("agreement_action", a.pk, "close")
        a.refresh_from_db()
        self.assertEqual(a.status, "ended")
        self.post("agreement_action", a.pk, "room-ready")
        self.assertEqual(Room.objects.get(pk=a.room_id).status, "available")
        self.assertTrue(Room.objects.get(pk=a.room_id).status_history.exists())

        payment = Payment.objects.first()
        for name, args in [("agreement_detail", [a.pk]), ("payment_detail", [payment.pk]),
                           ("invoice_detail", [first.pk]), ("deposit_detail", [a.deposit.pk]),
                           ("student_account", [res.student.pk])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)

    def test_revision_keeps_history(self):
        a = agreements.create_agreement(self.reservation(), "weekly", Decimal("0"), "Rules")
        new = agreements.revise(a)
        self.assertEqual((new.version, new.status), (2, "draft"))
        self.assertEqual(Agreement.objects.count(), 2)

    def test_staff_pages_open(self):
        self.client.force_login(self.user("admin"))
        names = ["home", "availability", "reports", "agreement_list", "invoice_list",
                 "payment_list", "balance_list", "deposit_list", "request_list",
                 "request_create", "complaint_list", "complaint_create", "booking_list",
                 "apartment_list", "facility_list", "period_list", "borough_list",
                 "academicperiod_list", "service_list", "equipment_list", "audit_list",
                 "notifications", "price_create", "period_create"]
        for name in names:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_student_side(self):
        r = self.post("signup", data={
            "first_name": "New", "last_name": "Student", "email": "new@student.test",
            "password": "Lsl-Student-2026!", "password_again": "Lsl-Student-2026!"})
        self.assertRedirects(r, reverse("my_profile"))
        for name in ["home", "my_profile", "my_documents", "my_document_add",
                     "my_applications", "my_application_new", "my_stay", "my_bookings",
                     "my_booking_new", "request_list", "request_create", "complaint_list",
                     "complaint_create", "notifications", "availability"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        for name in ["residence_list", "invoice_list", "reports", "audit_list"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_student_cannot_read_other_files(self):
        other = Student.objects.get(email="amara@student.test").documents.get()
        self.post("signup", data={
            "first_name": "New", "last_name": "Student", "email": "new@student.test",
            "password": "Lsl-Student-2026!", "password_again": "Lsl-Student-2026!"})
        self.assertEqual(self.client.get(other.file.url).status_code, 403)

    def test_maintenance_cycle_and_blocked_room(self):
        self.client.force_login(self.user("admin"))
        student = Student.objects.get(email="amara@student.test")
        room = Room.objects.first()
        self.post("request_create", data={
            "student": student.pk, "room": room.pk, "category": "heating",
            "urgency": "high", "description": "No heating"})
        m = MaintenanceRequest.objects.get()
        self.post("request_block", m.pk, data={"start_date": timezone.localdate().isoformat()})
        room.refresh_from_db()
        self.assertEqual(room.status, "maintenance")
        today = timezone.localdate()
        self.assertFalse(room.is_available(today, today.replace(year=today.year + 1, day=1)))

    def test_status_set_by_hand_blocks_the_search(self):
        room = Room.objects.first()
        room.status = "maintenance"
        room.save()
        from residences.views import find_available_rooms
        self.assertNotIn(room, find_available_rooms(date(2027, 1, 1), date(2027, 2, 1)))
