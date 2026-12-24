"""JSON endpoints used by the React app. Session login + CSRF, same rules as the Django pages."""
import json
from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role, User
from applications import services
from applications.models import AcademicPeriod, Application, ApplicationChoice, Proposal
from applications.services import RuleError
from core.permissions import STAFF, user_has_role
from core.views import _staff_cards, _student_cards
from residences.models import (AccommodationType, Borough, Favourite, Residence,
                               ViewingRequest, ViewingSlot)
from students.forms_portal import ProfileForm, SignupForm
from students.models import Student, University
from students.portal import MyApplicationForm

from . import listings


def error(message, status=400, fields=None):
    return JsonResponse({"error": message, "fields": fields or {}}, status=status)


def form_error(form):
    fields = {k: " ".join(v) for k, v in form.errors.items()}
    return error(" ".join(fields.values()), fields=fields)


def body(request):
    try:
        data = json.loads(request.body or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def signed_in(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("Please log in first.", 401)
        return view(request, *args, **kwargs)
    return wrapper


def student_only(view):
    @signed_in
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        student = getattr(request.user, "student_profile", None)
        if student is None:
            return error("This is for student accounts.", 403)
        return view(request, student, *args, **kwargs)
    return wrapper


def who(user):
    if not user.is_authenticated:
        return None
    return {"name": f"{user.first_name} {user.last_name}".strip(), "email": user.email,
            "role": str(user.role) if user.role else "",
            "isStaff": user_has_role(user, STAFF),
            "isStudent": hasattr(user, "student_profile")}


# ---------- session ----------
@ensure_csrf_cookie
@require_GET
def session(request):
    return JsonResponse({"user": who(request.user)})


@require_POST
def log_in(request):
    data = body(request)
    user = authenticate(request, username=data.get("email", ""),
                        password=data.get("password", ""))
    if not user:
        return error("That e-mail and password do not match.")
    login(request, user)
    return JsonResponse({"user": who(user)})


@require_POST
def log_out(request):
    logout(request)
    return JsonResponse({"user": None})


@require_POST
def register(request):
    form = SignupForm(body(request))
    if not form.is_valid():
        return form_error(form)
    d = form.cleaned_data
    with transaction.atomic():
        role, _ = Role.objects.get_or_create(code=Role.STUDENT)
        user = User.objects.create_user(d["email"], d["password"], role=role,
                                        first_name=d["first_name"], last_name=d["last_name"])
        Student.objects.create(user=user, email=d["email"], first_name=d["first_name"],
                               last_name=d["last_name"])
    login(request, user)
    return JsonResponse({"user": who(user)}, status=201)


# ---------- public catalogue ----------
@require_GET
def meta(request):
    print("MAPS KEY LOADED IN REQUEST:", bool(settings.GOOGLE_MAPS_API_KEY))
    return JsonResponse({
        "mapsKey": settings.GOOGLE_MAPS_API_KEY,
        "boroughs": list(Borough.objects.values_list("name", flat=True)),
        "types": [{"value": v, "label": l} for v, l in AccommodationType.TYPE_CHOICES],
        "universities": [{"id": str(u.pk), "name": u.name} for u in University.objects.all()],
        "periods": [{"id": str(p.pk), "label": p.label, "start": p.start_date,
                     "end": p.end_date} for p in AcademicPeriod.objects.all()],
    })


def _search(request):
    q = request.GET
    try:
        move_in = parse_date(q.get("moveIn", ""))
        weeks = min(max(int(q.get("weeks") or listings.DEFAULT_WEEKS), 1), 104)
        university = University.objects.filter(pk=q["university"]).first() \
            if q.get("university") else None
    except Exception:
        move_in, weeks, university = None, listings.DEFAULT_WEEKS, None
    return listings.build(move_in, weeks, university)


@require_GET
def homes(request):
    return JsonResponse({"homes": _search(request)})


@require_GET
def home_detail(request, residence_id, type_id):
    residence = get_object_or_404(Residence, pk=residence_id, status=Residence.ACTIVE)
    found = _search(request)
    home = next((h for h in found if h["id"] == f"{residence_id}_{type_id}"), None)
    if not home:
        return error("No room of this type is free for those dates.", 404)
    return JsonResponse({
        "home": home, "universities": listings.nearby_universities(residence),
        "phone": residence.phone, "email": residence.email,
        "facilities": [{"name": f.name, "category": f.get_category_display()}
                       for f in residence.facilities.all()],
    })


# ---------- viewings ----------
def _slot(slot):
    return {"id": str(slot.pk), "startsAt": timezone.localtime(slot.starts_at).isoformat(),
            "free": slot.free_places()}


@require_GET
def viewing_slots(request, residence_id):
    slots = ViewingSlot.objects.filter(residence_id=residence_id,
                                       starts_at__gt=timezone.now()).order_by("starts_at")
    return JsonResponse({"slots": [_slot(s) for s in slots]})


def _viewing(v):
    return {"id": str(v.pk), "residence": v.slot.residence.name,
            "startsAt": timezone.localtime(v.slot.starts_at).isoformat(),
            "status": v.status, "statusLabel": v.get_status_display()}


@require_http_methods(["GET", "POST"])
@signed_in
def viewings(request):
    if request.method == "GET":
        items = request.user.viewing_requests.select_related("slot__residence")
        return JsonResponse({"viewings": [_viewing(v) for v in items]})
    data = body(request)
    name, phone = str(data.get("name", "")).strip(), str(data.get("phone", "")).strip()
    if not name or not phone:
        return error("Please give your name and a phone number.")
    with transaction.atomic():
        try:
            slot = ViewingSlot.objects.select_for_update().get(
                pk=data.get("slot"), starts_at__gt=timezone.now())
        except Exception:
            return error("That time is no longer offered.")
        if slot.free_places() < 1:
            return error("Someone just took that time. Please pick another.", 409)
        if slot.requests.filter(user=request.user).exclude(status="cancelled").exists():
            return error("You have already asked for this time.", 409)
        kind = AccommodationType.objects.filter(type=data.get("type", "")).first()
        item = ViewingRequest.objects.create(
            slot=slot, user=request.user, accommodation_type=kind, name=name[:200],
            phone=phone[:30], message=str(data.get("message", ""))[:1000])
    return JsonResponse({"viewing": _viewing(item)}, status=201)


@require_POST
@signed_in
def viewing_cancel(request, pk):
    item = get_object_or_404(request.user.viewing_requests, pk=pk)
    item.status = ViewingRequest.CANCELLED
    item.save()
    return JsonResponse({"viewing": _viewing(item)})


# ---------- favourites ----------
@require_http_methods(["GET", "POST"])
@signed_in
def favourites(request):
    if request.method == "POST":
        residence_id, _, type_id = str(body(request).get("id", "")).partition("_")
        try:
            residence = Residence.objects.get(pk=residence_id)
            kind = AccommodationType.objects.get(pk=type_id)
        except Exception:
            return error("Unknown home.", 404)
        item, created = Favourite.objects.get_or_create(
            user=request.user, residence=residence, accommodation_type=kind)
        if not created:
            item.delete()
    return JsonResponse({"favourites": [f"{f.residence_id}_{f.accommodation_type_id}"
                                        for f in request.user.favourites.all()]})


# ---------- student account ----------
@require_http_methods(["GET", "POST"])
@student_only
def profile(request, student):
    if request.method == "POST":
        form = ProfileForm(body(request), instance=student)
        if not form.is_valid():
            return form_error(form)
        form.save()
    data = {f: getattr(student, f) or "" for f in ProfileForm.Meta.fields if f != "university"}
    data["university"] = str(student.university_id or "")
    return JsonResponse({"profile": data})


def _application(a):
    return {
        "id": str(a.pk), "period": a.academic_period.label, "arrival": a.arrival_date,
        "departure": a.departure_date, "status": a.status,
        "statusLabel": a.get_status_display(), "missing": a.missing_items(),
        "residences": [c.residence.name for c in a.choices.select_related("residence")],
        "proposals": [{"id": str(p.pk), "room": str(p.room), "status": p.status,
                       "statusLabel": p.get_status_display(), "arrival": p.arrival_date,
                       "expires": p.expiry_date} for p in a.proposals.all()],
    }


@require_http_methods(["GET", "POST"])
@student_only
def applications(request, student):
    if request.method == "POST":
        data = body(request)
        kind = AccommodationType.objects.filter(type=data.get("type", "")).first()
        residence = Residence.objects.filter(code=data.get("residence", "")).first()
        data["preferred_type"] = kind.pk if kind else ""
        data["preferred_borough"] = residence.borough_id if residence else ""
        form = MyApplicationForm(data, instance=Application(student=student))
        if not form.is_valid():
            return form_error(form)
        with transaction.atomic():
            app = form.save()
            if residence:
                ApplicationChoice.objects.create(application=app, residence=residence,
                                                 preference_order=1)
            services.submit_for_review(app)
        return JsonResponse({"application": _application(app)}, status=201)
    return JsonResponse({"applications": [_application(a) for a in student.applications.all()]})


@require_POST
@student_only
def proposal_answer(request, student, pk):
    proposal = get_object_or_404(Proposal, pk=pk, application__student=student)
    try:
        services.respond_to_proposal(proposal, bool(body(request).get("accept")))
    except RuleError as e:
        return error(str(e), 409)
    return JsonResponse({"application": _application(proposal.application)})


@require_GET
@signed_in
def dashboard(request):
    student = getattr(request.user, "student_profile", None)
    if student:
        cards = _student_cards(request.user, student)
    elif user_has_role(request.user, STAFF):
        cards = _staff_cards(request.user)
    else:
        cards = []
    notes = [{"message": n.message, "date": n.created_at.date(), "unread": not n.is_read}
             for n in request.user.notifications.all()[:8]]
    return JsonResponse({"cards": cards, "notifications": notes})
