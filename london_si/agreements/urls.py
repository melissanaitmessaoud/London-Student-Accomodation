from django.urls import path

from . import views

urlpatterns = [
    path("agreements/", views.agreement_list, name="agreement_list"),
    path("agreements/new/<uuid:reservation_pk>/", views.agreement_create,
         name="agreement_create"),
    path("agreements/<uuid:pk>/", views.agreement_detail, name="agreement_detail"),
    path("agreements/<uuid:pk>/do/<str:action>/", views.agreement_action,
         name="agreement_action"),
    path("agreements/<uuid:pk>/step/<str:step>/", views.agreement_step, name="agreement_step"),
]
