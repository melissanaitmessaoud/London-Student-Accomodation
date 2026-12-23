from django.urls import path

from core.crud import crud_urls
from core.permissions import STAFF

from . import views
from .forms import (AccommodationTypeForm, ApartmentForm, BoroughForm, BuildingForm,
                    EquipmentForm, FacilityForm, FloorForm, PeriodForm, PriceForm,
                    ResidenceForm, RoomForm, ServiceForm)
from .models import (AccommodationType, Apartment, Borough, Building, Equipment,
                     FacilityBooking, Floor, Price, Residence, Room, RoomStatusPeriod,
                     Service, SharedFacility)

urlpatterns = [
    path("availability/", views.availability, name="availability"),
]

urlpatterns += crud_urls(
    "residence", Residence, ResidenceForm,
    columns=[("Code", "code"), ("Name", "name"), ("Borough", "borough"),
             ("Address", "address"), ("Postcode", "postcode"), ("Status", "status")],
    search_fields=["code", "name", "address", "postcode"], filters=["borough", "status"],
    detail_template="residences/residence_detail.html", select_related=["borough"],
)
urlpatterns += crud_urls(
    "building", Building, BuildingForm,
    columns=[("Residence", "residence"), ("Name", "name")],
    search_fields=["name", "residence__name"], filters=["residence"],
    select_related=["residence"],
)
urlpatterns += crud_urls(
    "floor", Floor, FloorForm,
    columns=[("Building", "building"), ("Floor", "floor_number")],
    search_fields=["building__name"], filters=["building"],
    select_related=["building__residence"],
)
urlpatterns += crud_urls(
    "type", AccommodationType, AccommodationTypeForm,
    columns=[("Type", "type"), ("Capacity", "capacity"), ("Surface m2", "surface"),
             ("Private bathroom", "private_bathroom"), ("Furniture", "furniture"),
             ("Accessibility", "accessibility"), ("Guarantor", "guarantor_policy")],
    title="Accommodation types",
)
urlpatterns += crud_urls(
    "price", Price, PriceForm,
    columns=[("Residence", "residence"), ("Type", "accommodation_type"),
             ("Amount (GBP)", "amount"), ("Frequency", "payment_frequency"),
             ("From", "start_date"), ("To", "end_date"), ("Included", "included_charges")],
    search_fields=["residence__name", "residence__code"],
    filters=["residence", "accommodation_type", "payment_frequency"],
    select_related=["residence", "accommodation_type"],
)
urlpatterns += crud_urls(
    "room", Room, RoomForm,
    columns=[("Room", "__str__"), ("Type", "accommodation_type"), ("Floor", "floor"),
             ("Capacity", "capacity"), ("Surface m2", "surface_area"), ("Status", "status")],
    search_fields=["room_number", "floor__building__residence__name",
                   "floor__building__residence__code"],
    filters=["accommodation_type", "status"],
    select_related=["accommodation_type", "floor__building__residence"],
)

urlpatterns += crud_urls("borough", Borough, BoroughForm, columns=[("Name", "name")],
                         search_fields=["name"])
urlpatterns += crud_urls(
    "apartment", Apartment, ApartmentForm,
    columns=[("Floor", "floor"), ("Number", "apartment_number"), ("Surface m2", "surface_area")],
    search_fields=["apartment_number"], filters=["floor"])
urlpatterns += crud_urls("service", Service, ServiceForm, columns=[("Name", "name")],
                         search_fields=["name"])
urlpatterns += crud_urls(
    "equipment", Equipment, EquipmentForm, title="Equipment", plural="equipment-items",
    columns=[("Name", "name"), ("Description", "description")], search_fields=["name"])
urlpatterns += crud_urls(
    "facility", SharedFacility, FacilityForm, plural="facilities", title="Shared facilities",
    columns=[("Name", "name"), ("Category", "category"), ("Capacity", "capacity"),
             ("Residence", "residence")],
    search_fields=["name"], filters=["residence", "category"])
urlpatterns += crud_urls(
    "period", RoomStatusPeriod, PeriodForm, title="Unavailability periods",
    columns=[("Room", "room"), ("Status", "status"), ("From", "start_date"),
             ("To", "end_date"), ("Reason", "reason")], filters=["status"])
urlpatterns += crud_urls(
    "booking", FacilityBooking, None, readonly=True, title="Facility bookings",
    columns=[("Facility", "facility"), ("Student", "student"), ("Date", "date"),
             ("From", "start_time"), ("To", "end_time"), ("Status", "status")],
    filters=["facility", "status"])
