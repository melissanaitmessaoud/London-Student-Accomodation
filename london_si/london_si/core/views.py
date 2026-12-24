from django.db.models import Count
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from residences.models import Residence, Room


@login_required
def home(request):
    by_status = {code: 0 for code, _ in Room.STATUS_CHOICES}
    for row in Room.objects.values("status").annotate(n=Count("id")):
        by_status[row["status"]] = row["n"]
    statuses = [(label, by_status[code]) for code, label in Room.STATUS_CHOICES]
    return render(request, "home.html", {
        "residences": Residence.objects.count(),
        "rooms": Room.objects.count(),
        "statuses": statuses,
    })
