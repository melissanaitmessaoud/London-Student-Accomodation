from django.urls import path

from . import views as v

urlpatterns = [
    path("maintenance/", v.request_list, name="request_list"),
    path("maintenance/new/", v.request_create, name="request_create"),
    path("maintenance/<uuid:pk>/", v.request_detail, name="request_detail"),
    path("maintenance/<uuid:pk>/handle/", v.request_handle, name="request_handle"),
    path("maintenance/<uuid:pk>/block/", v.request_block, name="request_block"),
    path("maintenance/<uuid:pk>/confirm/", v.request_confirm, name="request_confirm"),
    path("complaints/", v.complaint_list, name="complaint_list"),
    path("complaints/new/", v.complaint_create, name="complaint_create"),
    path("complaints/<uuid:pk>/", v.complaint_detail, name="complaint_detail"),
    path("complaints/<uuid:pk>/respond/", v.complaint_respond, name="complaint_respond"),
]
