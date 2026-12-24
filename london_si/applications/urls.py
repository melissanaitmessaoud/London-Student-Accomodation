from django.urls import path

from core.crud import crud_urls
from core.permissions import ADMISSIONS

from . import views
from .forms import AcademicPeriodForm, ApplicationForm
from .models import AcademicPeriod, Application, Proposal, Reservation

urlpatterns = [
    path("applications/<uuid:pk>/", views.application_detail, name="application_detail"),
    path("applications/<uuid:pk>/do/<str:action>/", views.application_action,
         name="application_action"),
    path("applications/<uuid:pk>/choices/add/", views.choice_add, name="choice_add"),
    path("choices/<uuid:pk>/delete/", views.choice_delete, name="choice_delete"),
    path("applications/<uuid:pk>/propose/", views.proposal_create, name="proposal_create"),
    path("proposals/<uuid:pk>/<str:answer>/", views.proposal_respond, name="proposal_respond"),
    path("reservations/<uuid:pk>/do/<str:action>/", views.reservation_action,
         name="reservation_action"),
]

# list / create / edit / delete of applications (the detail page above is custom)
urlpatterns += [u for u in crud_urls(
    "application", Application, ApplicationForm,
    columns=[("Student", "student"), ("Period", "academic_period"), ("Arrival", "arrival_date"),
             ("Departure", "departure_date"), ("Type", "preferred_type"),
             ("Budget", "budget"), ("Channel", "channel"), ("Status", "status")],
    search_fields=["student__first_name", "student__last_name", "student__email"],
    filters=["status", "academic_period", "channel"], write_roles=ADMISSIONS,
    select_related=["student", "academic_period", "preferred_type"],
) if u.name != "application_detail"]

# proposals and reservations are created by the workflow only: read-only screens
urlpatterns += crud_urls(
    "proposal", Proposal, None,
    columns=[("Student", "application.student"), ("Room", "room"), ("Arrival", "arrival_date"),
             ("Expires", "expiry_date"), ("Status", "status")],
    search_fields=["application__student__last_name", "application__student__first_name"],
    filters=["status"], readonly=True, detail_template="applications/proposal_detail.html",
    select_related=["application__student", "room__floor__building__residence"],
)
urlpatterns += crud_urls(
    "reservation", Reservation, None,
    columns=[("Student", "student"), ("Room", "room"), ("From", "start_date"),
             ("To", "end_date"), ("Status", "status")],
    search_fields=["student__last_name", "student__first_name"],
    filters=["status"], readonly=True, detail_template="applications/reservation_detail.html",
    select_related=["student", "room__floor__building__residence"],
)

urlpatterns += crud_urls(
    "academicperiod", AcademicPeriod, AcademicPeriodForm, plural="academic-periods",
    title="Academic periods", write_roles=ADMISSIONS,
    columns=[("Label", "label"), ("From", "start_date"), ("To", "end_date")],
    search_fields=["label"])
