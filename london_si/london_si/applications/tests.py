from datetime import date, timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuditLog, Notification, User
from applications import services
from applications.models import (AcademicPeriod, Application, Proposal, Reservation)
from applications.services import RuleError
from residences.models import Room
from students.models import Document, Student, University


def make_student(email="s1@test.org", complete=True):
    uni = University.objects.first()
    kw = dict(first_name="Ada", last_name="Obi", email=email)
    if complete:
        kw.update(phone="0700", student_number="X1", course="Law",
                  emergency_contact="Mum 0701", university=uni)
    s = Student.objects.create(**kw)
    if complete:
        Document.objects.create(student=s, file_name="letter.pdf", document_type="enrolment",
                                file="documents/letter.pdf")
    return s


class FlowTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.period = AcademicPeriod.objects.get()
        cls.officer = User.objects.get(email="accommodation_officer@lsl.test")

    def new_app(self, student=None, **kw):
        return Application.objects.create(
            student=student or make_student(), academic_period=self.period,
            arrival_date=date(2026, 9, 14), departure_date=date(2027, 6, 30), **kw)

    def accepted_app(self, student=None):
        app = self.new_app(student)
        services.submit_for_review(app)
        services.decide(app, self.officer, "accepted")
        return app

    # ---------- application rules ----------
    def test_incomplete_application_cannot_be_submitted(self):
        app = self.new_app(make_student("inc@test.org", complete=False))
        missing = services.submit_for_review(app)
        self.assertTrue(missing)
        self.assertEqual(app.status, "incomplete")
        app.status = "under_review"
        with self.assertRaises(RuleError):
            services.decide(app, self.officer, "accepted")

    def test_reject_needs_reason_and_keeps_it(self):
        app = self.new_app()
        services.submit_for_review(app)
        with self.assertRaises(RuleError):
            services.decide(app, self.officer, "rejected", "")
        services.decide(app, self.officer, "rejected", "No documents")
        app.refresh_from_db()
        self.assertEqual((app.status, app.rejection_reason), ("rejected", "No documents"))
        self.assertEqual(app.decision_date, timezone.localdate())
        self.assertEqual(app.decided_by, self.officer)

    def test_proposal_only_for_accepted_and_available_room(self):
        app = self.new_app()
        room = Room.objects.first()
        with self.assertRaises(RuleError):
            services.create_proposal(app, room, app.arrival_date)
        services.submit_for_review(app)
        services.decide(app, self.officer, "accepted")
        p = services.create_proposal(app, room, app.arrival_date)
        self.assertEqual(p.status, "pending")
        self.assertEqual(p.expiry_date, timezone.localdate() + timedelta(days=7))
        # the same room cannot be offered to another student while the offer is pending
        other = self.accepted_app(make_student("s2@test.org"))
        with self.assertRaises(RuleError):
            services.create_proposal(other, room, other.arrival_date)

    # ---------- full flow ----------
    def test_proposal_to_confirmed_reservation_and_overlap(self):
        room = Room.objects.first()
        app = self.accepted_app()
        p = services.create_proposal(app, room, app.arrival_date)
        res = services.respond_to_proposal(p, accept=True)
        self.assertEqual((p.status, res.status), ("accepted", "pending"))
        self.assertEqual((res.start_date, res.end_date), (date(2026, 9, 14), date(2027, 6, 30)))
        services.change_reservation(res, "confirmed")
        res.refresh_from_db()
        self.assertEqual(res.status, "confirmed")
        # room is now taken: it disappears from the proposals of another student
        other = self.accepted_app(make_student("s2@test.org"))
        self.assertNotIn(room, services.rooms_for_proposal(other))
        with self.assertRaises(RuleError):
            services.create_proposal(other, room, other.arrival_date)

    def test_two_pending_reservations_cannot_both_be_confirmed(self):
        room = Room.objects.first()
        a1, a2 = self.accepted_app(), self.accepted_app(make_student("s2@test.org"))
        r1 = services.respond_to_proposal(services.create_proposal(a1, room, a1.arrival_date), True)
        # bypass the screens: second pending reservation on the same room
        p2 = Proposal.objects.create(application=a2, room=room, arrival_date=a2.arrival_date)
        r2 = Reservation.objects.create(proposal=p2, room=room, student=a2.student,
                                        start_date=date(2026, 9, 14), end_date=date(2027, 6, 30))
        services.change_reservation(r1, "confirmed")
        with self.assertRaises(RuleError) as cm:
            services.change_reservation(r2, "confirmed")
        self.assertIn("already has a confirmed reservation", str(cm.exception))
        r2.refresh_from_db()
        self.assertEqual(r2.status, "pending")

    def test_declined_and_expired_proposals(self):
        app = self.accepted_app()
        p = services.create_proposal(app, Room.objects.first(), app.arrival_date)
        self.assertIsNone(services.respond_to_proposal(p, accept=False))
        self.assertEqual(p.status, "declined")
        p2 = services.create_proposal(app, Room.objects.last(), app.arrival_date)
        p2.expiry_date = timezone.localdate() - timedelta(days=1)
        p2.save()
        with self.assertRaises(RuleError):
            services.respond_to_proposal(p2, accept=True)
        p2.refresh_from_db()
        self.assertEqual(p2.status, "expired")


class ScreensTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.period = AcademicPeriod.objects.get()

    def login(self, role):
        self.client.force_login(User.objects.get(email=f"{role}@lsl.test"))

    def test_lists_open_and_roles(self):
        self.login("accommodation_officer")
        for n in ["student_list", "guarantor_list", "university_list", "document_list",
                  "application_list", "proposal_list", "reservation_list",
                  "student_create", "application_create", "document_create"]:
            self.assertEqual(self.client.get(reverse(n)).status_code, 200, n)
        self.login("finance_officer")  # can read, cannot write
        self.assertEqual(self.client.get(reverse("student_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_create")).status_code, 403)
        self.assertEqual(self.client.get("/proposals/new/").status_code, 404)

    def test_web_flow_end_to_end(self):
        self.login("accommodation_officer")
        r = self.client.post(reverse("student_create"), {
            "first_name": "Ada", "last_name": "Obi", "email": "ada@test.org", "phone": "0700",
            "student_number": "S9", "university": University.objects.get().pk,
            "course": "Law", "emergency_contact": "Mum"})
        self.assertRedirects(r, reverse("student_list"))
        s = Student.objects.get(email="ada@test.org")
        Document.objects.create(student=s, file_name="l.pdf", document_type="x", file="documents/l.pdf")
        # blank form must show errors, not crash
        r = self.client.post(reverse("application_create"), {})
        self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("application_create"), {
            "student": s.pk, "academic_period": self.period.pk, "arrival_date": "2026-09-14",
            "departure_date": "2027-06-30", "channel": "desk"})
        app = Application.objects.get(student=s)
        self.assertEqual(self.client.get(reverse("application_detail", args=[app.pk])).status_code, 200)
        act = lambda a: self.client.post(reverse("application_action", args=[app.pk, a]))
        act("submit"); act("accepted")
        app.refresh_from_db()
        self.assertEqual(app.status, "accepted")
        self.assertTrue(AuditLog.objects.filter(action="application.accepted").exists())
        r = self.client.get(reverse("proposal_create", args=[app.pk]))
        self.assertEqual(len(r.context["rooms"]), 6)
        room = Room.objects.first()
        r = self.client.post(reverse("proposal_create", args=[app.pk]),
                             {"room": room.pk, "arrival_date": "2026-09-14"})
        proposal = Proposal.objects.get()
        self.assertRedirects(r, reverse("proposal_detail", args=[proposal.pk]))
        self.assertEqual(self.client.get(reverse("proposal_detail", args=[proposal.pk])).status_code, 200)
        r = self.client.post(reverse("proposal_respond", args=[proposal.pk, "accept"]))
        res = Reservation.objects.get()
        self.assertRedirects(r, reverse("reservation_detail", args=[res.pk]))
        self.client.post(reverse("reservation_action", args=[res.pk, "confirm"]))
        res.refresh_from_db()
        self.assertEqual(res.status, "confirmed")
        self.assertEqual(self.client.get(reverse("reservation_detail", args=[res.pk])).status_code, 200)
        # the room is no longer in the availability search
        r = self.client.get(reverse("availability"), {"start_date": "2026-10-01", "end_date": "2026-12-01"})
        self.assertNotIn(room, [x["room"] for x in r.context["results"]])
        self.client.post(reverse("reservation_action", args=[res.pk, "cancel"]))
        r = self.client.get(reverse("availability"), {"start_date": "2026-10-01", "end_date": "2026-12-01"})
        self.assertIn(room, [x["room"] for x in r.context["results"]])

    def test_students_cannot_be_decided_by_finance(self):
        s = make_student()
        app = Application.objects.create(student=s, academic_period=self.period,
                                         arrival_date=date(2026, 9, 14), departure_date=date(2027, 6, 30))
        self.login("finance_officer")
        r = self.client.post(reverse("application_action", args=[app.pk, "submit"]))
        self.assertEqual(r.status_code, 403)
