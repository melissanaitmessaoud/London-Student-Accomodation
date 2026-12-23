"""Section 7: occupancy, applications, revenue and quality indicators."""
from collections import Counter
from datetime import timedelta

from django import forms
from django.db.models import Avg, Sum
from django.shortcuts import render
from django.utils import timezone

from applications.models import Application, Reservation
from core.billing import add_months
from core.permissions import role_required
from finance import services as finance
from finance.models import Invoice, Payment
from maintenance.models import Complaint, MaintenanceRequest
from maintenance.services import DONE, late_filter
from residences.forms import BootstrapMixin, DateInput
from residences.models import AccommodationType, Borough, Residence, Room

READERS = ["residence_manager", "finance_officer", "accommodation_officer"]


class ReportFilter(BootstrapMixin, forms.Form):
    residence = forms.ModelChoiceField(Residence.objects.all(), required=False)
    borough = forms.ModelChoiceField(Borough.objects.all(), required=False)
    accommodation_type = forms.ModelChoiceField(AccommodationType.objects.all(), required=False)
    status = forms.ChoiceField(choices=[("", "All")] + Application.STATUS_CHOICES,
                               required=False, label="Application status")
    date_from = forms.DateField(widget=DateInput(), required=False)
    date_to = forms.DateField(widget=DateInput(), required=False)


def _rate(part, whole):
    return round(100 * part / whole, 1) if whole else 0


@role_required(READERS)
def reports(request):
    finance.update_overdue()
    today = timezone.localdate()
    form = ReportFilter(request.GET or None)
    d = form.cleaned_data if form.is_valid() else {}
    first = (d.get("date_from") or add_months(today, -6)).replace(day=1)
    last = d.get("date_to") or add_months(today, 6)

    rooms = Room.objects.select_related("accommodation_type", "floor__building__residence__borough")
    if d.get("residence"):
        rooms = rooms.filter(floor__building__residence=d["residence"])
    if d.get("borough"):
        rooms = rooms.filter(floor__building__residence__borough=d["borough"])
    if d.get("accommodation_type"):
        rooms = rooms.filter(accommodation_type=d["accommodation_type"])
    rooms = list(rooms)
    ids = {r.pk for r in rooms}
    usable = [r for r in rooms if r.status not in ("maintenance", "unavailable")]
    stays = list(Reservation.objects.filter(status__in=["confirmed", "completed"],
                                            room_id__in=ids))

    def taken(a, b):
        return {s.room_id for s in stays if s.start_date <= b and s.end_date >= a}

    occupied = taken(today, today)
    usable_ids = {r.pk for r in usable}
    kpis = [
        ("Exploitable rooms", len(usable)),
        ("Occupied today", len(occupied & usable_ids)),
        ("Reserved (future)", len({s.room_id for s in stays if s.start_date > today})),
        ("Available today", len(usable_ids - occupied)),
        ("Occupancy rate %", _rate(len(occupied & usable_ids), len(usable))),
    ]

    def grouped(label):
        groups = {}
        for r in usable:
            groups.setdefault(str(label(r)), set()).add(r.pk)
        return [(name, len(v), len(v & occupied), _rate(len(v & occupied), len(v)))
                for name, v in sorted(groups.items())]

    months, month = [], first
    while month <= last and len(months) < 36:
        end = add_months(month, 1) - timedelta(days=1)
        months.append((month.strftime("%Y-%m"),
                       _rate(len(taken(month, end) & usable_ids), len(usable))))
        month = add_months(month, 1)

    apps = Application.objects.select_related("preferred_type", "preferred_borough")
    apps = apps.filter(submission_date__lte=last, submission_date__gte=first)
    if d.get("status"):
        apps = apps.filter(status=d["status"])
    if d.get("residence"):
        apps = apps.filter(choices__residence=d["residence"]).distinct()
    if d.get("borough"):
        apps = apps.filter(preferred_borough=d["borough"])
    if d.get("accommodation_type"):
        apps = apps.filter(preferred_type=d["accommodation_type"])
    apps = list(apps.prefetch_related("choices__residence", "proposals__reservation"))
    complete = [a for a in apps if a.status != "draft" and a.status != "incomplete"]
    converted = [a for a in complete if any(
        getattr(p, "reservation", None) and p.reservation.status in ("confirmed", "completed")
        for p in a.proposals.all())]
    by_status = Counter(a.get_status_display() for a in apps)
    application_kpis = [("Received", len(apps))] + sorted(by_status.items()) + [
        ("Conversion rate %", _rate(len(converted), len(complete)))]

    payments = Payment.objects.filter(status="valid", payment_date__range=(first, last))
    invoices = Invoice.objects.filter(status__in=finance.OPEN)
    if any(d.get(k) for k in ("residence", "borough", "accommodation_type")):
        payments = payments.filter(allocations__invoice__agreement__room_id__in=ids).distinct()
        invoices = invoices.filter(agreement__room_id__in=ids)
    revenue = Counter()
    for p in payments:
        revenue[p.payment_date.strftime("%Y-%m")] += float(p.amount)
    late = [i for i in invoices if i.status == "overdue"]

    requests = MaintenanceRequest.objects.filter(room_id__in=ids)
    rating = requests.aggregate(a=Avg("rating"))["a"]
    quality = [
        ("Open requests", requests.exclude(status__in=DONE).count()),
        ("Late requests", requests.filter(late_filter()).count()),
        ("Average rating / 5", round(rating, 1) if rating else "-"),
        ("Open complaints", Complaint.objects.filter(status__in=["open", "in_review"]).count()),
    ]

    charts = [
        ("Monthly occupancy rate %", "line", [m for m, _ in months], [v for _, v in months]),
        ("Revenue by month (GBP)", "bar", sorted(revenue), [revenue[k] for k in sorted(revenue)]),
        ("Applications by status", "doughnut", list(by_status), list(by_status.values())),
    ]
    distributions = [
        ("Demand by borough", Counter(str(a.preferred_borough or "No preference")
                                      for a in apps)),
        ("Demand by residence (all choices)",
         Counter(str(c.residence) for a in apps for c in a.choices.all())),
        ("Demand by type", Counter(str(a.preferred_type or "No preference") for a in apps)),
    ]
    return render(request, "reports/index.html", {
        "form": form, "kpis": kpis, "application_kpis": application_kpis,
        "by_residence": grouped(lambda r: r.floor.building.residence),
        "by_type": grouped(lambda r: r.accommodation_type),
        "distributions": [(t, c.most_common()) for t, c in distributions],
        "quality": quality, "late_count": len(late), "late_total": sum(i.balance for i in late),
        "peak": max(months, key=lambda m: m[1], default=None),
        "low": min(months, key=lambda m: m[1], default=None),
        "charts": [{"title": t, "type": k, "labels": l, "values": v} for t, k, l, v in charts],
    })
