from django.urls import path

from . import portal as p
from . import views

urlpatterns = [
    path("students/<uuid:pk>/create-login/", views.create_login, name="student_create_login"),
    path("signup/", p.signup, name="signup"),
    path("notifications/", p.notifications, name="notifications"),
    path("my/profile/", p.profile, name="my_profile"),
    path("my/documents/", p.documents, name="my_documents"),
    path("my/documents/new/", p.document_add, name="my_document_add"),
    path("my/applications/", p.applications, name="my_applications"),
    path("my/applications/new/", p.application_form, name="my_application_new"),
    path("my/applications/<uuid:pk>/", p.application_detail, name="my_application"),
    path("my/applications/<uuid:pk>/edit/", p.application_form, name="my_application_edit"),
    path("my/applications/<uuid:pk>/do/<str:action>/", p.application_action,
         name="my_application_action"),
    path("my/applications/<uuid:pk>/choice/", p.choice_add, name="my_choice_add"),
    path("my/applications/<uuid:pk>/guarantor/", p.guarantor, name="my_guarantor"),
    path("my/choices/<uuid:pk>/remove/", p.choice_remove, name="my_choice_remove"),
    path("my/proposals/<uuid:pk>/", p.proposal, name="my_proposal"),
    path("my/stay/", p.stay, name="my_stay"),
    path("my/bookings/", p.bookings, name="my_bookings"),
    path("my/bookings/new/", p.booking_new, name="my_booking_new"),
    path("my/bookings/<uuid:pk>/cancel/", p.booking_cancel, name="my_booking_cancel"),
]
