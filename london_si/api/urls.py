from django.urls import path

from . import views as v

urlpatterns = [
    path("session/", v.session),
    path("login/", v.log_in),
    path("logout/", v.log_out),
    path("register/", v.register),
    path("meta/", v.meta),
    path("homes/", v.homes),
    path("homes/<uuid:residence_id>/<uuid:type_id>/", v.home_detail),
    path("residences/<uuid:residence_id>/slots/", v.viewing_slots),
    path("viewings/", v.viewings),
    path("viewings/<uuid:pk>/cancel/", v.viewing_cancel),
    path("favourites/", v.favourites),
    path("profile/", v.profile),
    path("applications/", v.applications),
    path("proposals/<uuid:pk>/", v.proposal_answer),
    path("dashboard/", v.dashboard),
]
