from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from residences.models import Residence, ViewingSlot


class ApiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def post(self, url, data):
        return self.client.post(url, data, content_type="application/json")

    def register(self):
        return self.post("/api/register/", {
            "first_name": "Ada", "last_name": "Obi", "email": "ada@student.test",
            "password": "Lsl-Student-2026!", "password_again": "Lsl-Student-2026!"})

    def test_catalogue_is_public_and_accounts_are_not(self):
        homes = self.client.get("/api/homes/").json()["homes"]
        self.assertEqual(len(homes), 1)
        self.assertEqual(homes[0]["freeRooms"], 6)
        self.assertEqual(self.client.get("/api/favourites/").status_code, 401)
        self.assertEqual(self.client.get("/app/").status_code, 200)
        self.assertEqual(self.client.get("/app/explore").status_code, 200)

    def test_viewing_request_and_favourite(self):
        slot = ViewingSlot.objects.create(residence=Residence.objects.get(),
                                          starts_at=timezone.now() + timedelta(days=3))
        self.assertEqual(self.register().status_code, 201)
        data = {"slot": str(slot.pk), "name": "Ada", "phone": "0700"}
        self.assertEqual(self.post("/api/viewings/", data).status_code, 201)
        self.assertEqual(self.post("/api/viewings/", data).status_code, 409)
        home = self.client.get("/api/homes/").json()["homes"][0]
        saved = self.post("/api/favourites/", {"id": home["id"]}).json()["favourites"]
        self.assertEqual(saved, [home["id"]])

    def test_media_path_cannot_escape_public_folders(self):
        User.objects.get(email="reception@lsl.test")
        response = self.client.get("/media/rooms/../documents/enrolment_letter.txt")
        self.assertEqual(response.status_code, 403)
