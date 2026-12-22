from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from applications.models import Application, Proposal, Reservation, AcademicPeriod
from residences.models import Residence, Room, RoomStatusPeriod
from students.models import Student


class ScreensTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, role):
        self.client.force_login(User.objects.get(email=f"{role}@lsl.test"))

    def test_anonymous_redirected_to_login(self):
        r = self.client.get(reverse("residence_list"))
        self.assertRedirects(r, "/login/?next=/residences/")

    def test_login_with_email(self):
        r = self.client.post("/login/", {"username": "admin@lsl.test", "password": "Demo1234!"})
        self.assertRedirects(r, "/", fetch_redirect_response=False)

    def test_all_list_pages_open_for_manager(self):
        self.login("residence_manager")
        for name in ["home", "residence_list", "building_list", "floor_list", "room_list",
                     "type_list", "price_list", "availability"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        res = Residence.objects.get()
        self.assertEqual(self.client.get(reverse("residence_detail", args=[res.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("residence_update", args=[res.pk])).status_code, 200)
        room = Room.objects.first()
        self.assertEqual(self.client.get(reverse("room_detail", args=[room.pk])).status_code, 200)

    def test_search_and_filter(self):
        self.login("residence_manager")
        r = self.client.get(reverse("residence_list"), {"q": "camden"})
        self.assertContains(r, "CAM01")
        r = self.client.get(reverse("residence_list"), {"q": "zzzz"})
        self.assertContains(r, "Nothing found")

    def test_reception_can_read_not_write(self):
        self.login("reception")
        self.assertEqual(self.client.get(reverse("residence_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("residence_create")).status_code, 403)
        res = Residence.objects.get()
        self.assertEqual(self.client.post(reverse("residence_delete", args=[res.pk])).status_code, 403)

    def test_manager_creates_edits_prices(self):
        self.login("residence_manager")
        res = Residence.objects.get()
        t = Room.objects.first().accommodation_type
        r = self.client.post(reverse("price_create"), {
            "residence": res.pk, "accommodation_type": t.pk, "amount": "300.00",
            "payment_frequency": "weekly", "start_date": "2027-01-01", "end_date": "2027-06-30",
            "included_charges": "Internet"})
        self.assertRedirects(r, reverse("price_list"))
        self.assertEqual(res.prices.count(), 2)

    def test_delete_protected_residence_shows_error(self):
        self.login("admin")
        res = Residence.objects.get()
        # rooms are PROTECTed via Floor -> deleting the residence cascades to buildings/floors,
        # which hold PROTECTed rooms: must not crash
        r = self.client.post(reverse("residence_delete", args=[res.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "cannot be deleted")
        self.assertTrue(Residence.objects.filter(pk=res.pk).exists())


class AvailabilityTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def ids(self, start, end, **extra):
        self.client.force_login(User.objects.get(email="accommodation_officer@lsl.test"))
        r = self.client.get(reverse("availability"), {"start_date": start, "end_date": end, **extra})
        self.assertEqual(r.status_code, 200)
        return [x["room"].pk for x in r.context["results"]], r

    def test_all_free(self):
        ids, r = self.ids("2026-09-14", "2027-06-30")
        self.assertEqual(len(ids), 6)
        self.assertContains(r, "GBP 250.00")

    def test_confirmed_reservation_and_maintenance_block_room(self):
        rooms = list(Room.objects.order_by("room_number"))
        stu = Student.objects.create(first_name="A", last_name="B", email="a@b.test")
        period = AcademicPeriod.objects.get()
        app = Application.objects.create(student=stu, academic_period=period, arrival_date=date(2026, 9, 14), departure_date=date(2027, 6, 30))
        prop = Proposal.objects.create(application=app, room=rooms[0], arrival_date=date(2026, 9, 14))
        Reservation.objects.create(proposal=prop, room=rooms[0], student=stu,
                                   start_date=date(2026, 9, 14), end_date=date(2027, 6, 30),
                                   status="confirmed")
        RoomStatusPeriod.objects.create(room=rooms[1], status="maintenance",
                                        start_date=date(2026, 10, 1), end_date=date(2026, 10, 31))
        ids, _ = self.ids("2026-10-15", "2026-11-15")
        self.assertNotIn(rooms[0].pk, ids)       # reserved
        self.assertNotIn(rooms[1].pk, ids)       # maintenance overlaps
        self.assertEqual(len(ids), 4)
        ids, _ = self.ids("2026-11-01", "2026-12-01")  # maintenance finished the day before
        self.assertIn(rooms[1].pk, ids)
        self.assertNotIn(rooms[0].pk, ids)

    def test_end_before_start_rejected(self):
        self.client.force_login(User.objects.get(email="admin@lsl.test"))
        r = self.client.get(reverse("availability"), {"start_date": "2027-01-10", "end_date": "2027-01-01"})
        self.assertContains(r, "end date must be after")
