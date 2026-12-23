"""Student side of the application: every query is limited to the logged-in student."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Role, User
from agreements.models import Agreement
from applications import services
from applications.forms import ApplicationForm, ChoiceForm
from applications.models import Application, ApplicationChoice, Proposal
from core.permissions import role_required
from core.ui import Link, button, page_detail, page_form, page_table, run, section
from finance import services as finance
from finance.models import Invoice, Payment
from residences.models import FacilityBooking, SharedFacility

from .forms_portal import (BookingForm, MyDocumentForm, MyGuarantorForm, ProfileForm,
                           SignupForm)
from .models import Document, Student

EDITABLE = (Application.DRAFT, Application.INCOMPLETE)


def student_only(view):
    @role_required([])
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        student = getattr(request.user, "student_profile", None)
        if student is None:
            raise PermissionDenied
        return view(request, student, *args, **kwargs)
    return wrapper


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            role, _ = Role.objects.get_or_create(code=Role.STUDENT)
            user = User.objects.create_user(d["email"], d["password"], role=role,
                                            first_name=d["first_name"],
                                            last_name=d["last_name"])
            Student.objects.create(user=user, email=d["email"], first_name=d["first_name"],
                                   last_name=d["last_name"])
        login(request, user)
        return redirect("my_profile")
    return render(request, "registration/signup.html", {"form": form})


@student_only
def profile(request, student):
    form = ProfileForm(request.POST or None, instance=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("my_profile")
    return page_form(request, "My profile", form, reverse("home"))


@student_only
def documents(request, student):
    rows = [[Link(d.file_name, d.file.url), d.document_type, d.submission_date]
            for d in student.documents.all()]
    return page_table(request, "My documents", ["File", "Type", "Submitted"], rows,
                      buttons=[button("Upload a document", "my_document_add", post=False)])


@student_only
def document_add(request, student):
    form = MyDocumentForm(request.POST or None, request.FILES or None,
                          instance=Document(student=student))
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("my_documents")
    return page_form(request, "Upload a document", form, reverse("my_documents"), "Upload")


@student_only
def applications(request, student):
    rows = [[Link(str(a.academic_period), reverse("my_application", args=[a.pk])),
             a.arrival_date, a.departure_date, a.get_status_display()]
            for a in student.applications.all()]
    return page_table(request, "My applications", ["Period", "From", "To", "Status"], rows,
                      buttons=[button("New application", "my_application_new", post=False)])


class MyApplicationForm(ApplicationForm):
    class Meta(ApplicationForm.Meta):
        fields = ["academic_period", "arrival_date", "departure_date", "preferred_type",
                  "preferred_borough", "budget", "preferences"]


@student_only
def application_form(request, student, pk=None):
    app = get_object_or_404(student.applications, pk=pk) if pk else Application(student=student)
    if pk and app.status not in EDITABLE:
        raise PermissionDenied
    form = MyApplicationForm(request.POST or None, instance=app)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("my_application", pk=app.pk)
    return page_form(request, "Housing application", form, reverse("my_applications"))


@student_only
def application_detail(request, student, pk):
    app = get_object_or_404(student.applications, pk=pk)
    buttons = []
    if app.status in EDITABLE:
        buttons += [button("Edit", "my_application_edit", pk, post=False),
                    button("Add a choice", "my_choice_add", pk, post=False),
                    button("Guarantor", "my_guarantor", pk, post=False),
                    button("Submit", "my_application_action", pk, "submit", style="success")]
    if app.status not in services.FINAL_APPLICATION:
        buttons.append(button("Withdraw", "my_application_action", pk, "withdraw",
                              style="outline-danger"))
    fields = [("Period", app.academic_period),
              ("Stay", f"{app.arrival_date} to {app.departure_date}"),
              ("Type", app.preferred_type or "-"), ("Borough", app.preferred_borough or "-"),
              ("Budget", app.budget or "-"), ("Guarantor", app.guarantor or "-"),
              ("Missing", ", ".join(app.missing_items()) or "Nothing"),
              ("Refusal reason", app.rejection_reason or "-")]
    choices = [[c.preference_order, c.residence,
                Link("remove", reverse("my_choice_remove", args=[c.pk]))
                if app.status in EDITABLE else ""]
               for c in app.choices.select_related("residence")]
    proposals = [[Link(str(p.room), reverse("my_proposal", args=[p.pk])), p.arrival_date,
                  p.expiry_date, p.get_status_display()] for p in app.proposals.all()]
    return page_detail(request, "My application", fields, app.get_status_display(), buttons, [
        section("Residence choices", ["Order", "Residence", ""], choices),
        section("Proposals", ["Room", "Arrival", "Answer before", "Status"], proposals)])


@student_only
@require_POST
def application_action(request, student, pk, action):
    app = get_object_or_404(student.applications, pk=pk)
    if action == "submit":
        run(request, lambda: services.submit_for_review(app), "Application checked and sent.")
        if app.status == Application.INCOMPLETE:
            messages.warning(request, "Still missing: " + ", ".join(app.missing_items()))
    elif action == "withdraw":
        run(request, lambda: services.withdraw(app), "Application withdrawn.")
    return redirect("my_application", pk=pk)


@student_only
def choice_add(request, student, pk):
    app = get_object_or_404(student.applications, pk=pk, status__in=EDITABLE)
    form = ChoiceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        residence = form.cleaned_data["residence"]
        if not app.choices.filter(residence=residence).exists():
            last = app.choices.order_by("-preference_order").first()
            ApplicationChoice.objects.create(
                application=app, residence=residence,
                preference_order=last.preference_order + 1 if last else 1)
        return redirect("my_application", pk=pk)
    return page_form(request, "Add a residence choice", form,
                     reverse("my_application", args=[pk]), "Add")


@student_only
def choice_remove(request, student, pk):
    choice = get_object_or_404(ApplicationChoice, pk=pk, application__student=student,
                               application__status__in=EDITABLE)
    app = choice.application
    if request.method == "POST":
        choice.delete()
        for i, c in enumerate(app.choices.order_by("preference_order"), start=1):
            if c.preference_order != i:
                c.preference_order = i
                c.save()
        return redirect("my_application", pk=app.pk)
    return page_detail(request, "Remove this choice?", [("Residence", choice.residence)],
                       buttons=[button("Remove", "my_choice_remove", pk, style="danger")])


@student_only
def guarantor(request, student, pk):
    app = get_object_or_404(student.applications, pk=pk, status__in=EDITABLE)
    form = MyGuarantorForm(request.POST or None, request.FILES or None, instance=app.guarantor)
    if request.method == "POST" and form.is_valid():
        app.guarantor = form.save()
        app.save()
        proof = form.cleaned_data["proof"]
        if proof:
            Document.objects.create(guarantor=app.guarantor, document_type="Guarantor proof",
                                    file_name=proof.name, file=proof)
        return redirect("my_application", pk=pk)
    return page_form(request, "My guarantor", form, reverse("my_application", args=[pk]))


@student_only
def proposal(request, student, pk):
    p = get_object_or_404(Proposal, pk=pk, application__student=student)
    if request.method == "POST":
        accept = request.GET.get("answer") == "accept"
        run(request, lambda: services.respond_to_proposal(p, accept),
            "Accepted: your reservation is waiting for confirmation." if accept else "Declined.")
        return redirect("my_application", pk=p.application_id)
    buttons = []
    if p.status == Proposal.PENDING:
        buttons = [button("Accept", "my_proposal", pk, style="success", query="?answer=accept"),
                   button("Decline", "my_proposal", pk, style="outline-danger",
                          query="?answer=decline")]
    fields = [("Residence", p.room.residence), ("Room", p.room),
              ("Type", p.room.accommodation_type), ("Arrival", p.arrival_date),
              ("Answer before", p.expiry_date or "-")]
    return page_detail(request, "Room proposal", fields, p.get_status_display(), buttons)


@student_only
def stay(request, student):
    finance.update_overdue()
    reservations = [[r.room, r.start_date, r.end_date, r.get_status_display()]
                    for r in student.reservations.all()]
    agreements = [[Link(f"{a.room} v{a.version}", reverse("agreement_detail", args=[a.pk])),
                   a.get_status_display()]
                  for a in student.agreements.exclude(status=Agreement.DRAFT)]
    invoices = [[Link(i.number, reverse("invoice_detail", args=[i.pk])), i.due_date,
                 i.amount_due, i.balance, i.get_status_display()]
                for i in Invoice.objects.filter(agreement__students=student)]
    payments = [[Link(p.receipt_number, reverse("payment_detail", args=[p.pk])),
                 p.payment_date, p.amount, p.get_status_display()]
                for p in Payment.objects.filter(student=student)]
    total = sum(i.balance for i in finance.open_invoices(student))
    return page_detail(request, "My stay", [("Balance to pay", f"GBP {total}")], sections=[
        section("Reservations", ["Room", "From", "To", "Status"], reservations),
        section("Agreements", ["Agreement", "Status"], agreements),
        section("Invoices", ["Number", "Due", "Amount", "Balance", "Status"], invoices),
        section("Receipts", ["Number", "Date", "Amount", "Status"], payments)])


def _facilities(student):
    return SharedFacility.objects.filter(
        residence__buildings__floors__rooms__agreements__students=student,
        residence__buildings__floors__rooms__agreements__status="active").distinct()


@student_only
def bookings(request, student):
    rows = [[b.facility, b.date, b.start_time, b.end_time, b.get_status_display(),
             Link("cancel", reverse("my_booking_cancel", args=[b.pk]))
             if b.status == "booked" else ""]
            for b in student.bookings.all()]
    return page_table(request, "My bookings",
                      ["Facility", "Date", "From", "To", "Status", ""], rows,
                      buttons=[button("Book a space", "my_booking_new", post=False)])


@student_only
def booking_new(request, student):
    form = BookingForm(request.POST or None, instance=FacilityBooking(student=student))
    form.fields["facility"].queryset = _facilities(student)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("my_bookings")
    return page_form(request, "Book a shared space", form, reverse("my_bookings"), "Book")


@student_only
def booking_cancel(request, student, pk):
    booking = get_object_or_404(student.bookings, pk=pk)
    if request.method == "POST":
        booking.status = "cancelled"
        booking.save()
        return redirect("my_bookings")
    return page_detail(request, "Cancel this booking?", [("Facility", booking.facility),
                       ("Date", booking.date)],
                       buttons=[button("Cancel booking", "my_booking_cancel", pk,
                                       style="danger")])


@role_required([])
def notifications(request):
    items = list(request.user.notifications.all()[:100])
    rows = [[n.created_at.strftime("%Y-%m-%d %H:%M"), n.message,
             "" if n.is_read else "NEW"] for n in items]
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return page_table(request, "Notifications", ["Date", "Message", ""], rows)
