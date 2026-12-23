from django import forms

from .models import (AccommodationType, Apartment, Borough, Building, Equipment, Floor,
                     Price, Residence, Room, RoomStatusPeriod, Service, SharedFacility)


class BootstrapMixin:
    """Adds the Bootstrap CSS class to every widget."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = "form-select"
            else:
                w.attrs["class"] = "form-control"


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kw):
        super().__init__(format="%Y-%m-%d", **kw)


class ResidenceForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Residence
        fields = ["code", "name", "address", "postcode", "phone", "email",
                  "borough", "manager", "status", "description", "photo", "latitude", "longitude"]


class BuildingForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Building
        fields = ["residence", "name"]


class FloorForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Floor
        fields = ["building", "floor_number"]


class AccommodationTypeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = AccommodationType
        fields = ["type", "capacity", "surface", "private_bathroom", "furniture",
                  "accessibility", "guarantor_policy", "services"]


class PriceForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Price
        fields = ["residence", "accommodation_type", "amount", "payment_frequency",
                  "start_date", "end_date", "included_charges", "discount_percent", "conditions"]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}


class RoomForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Room
        fields = ["floor", "room_number", "accommodation_type", "apartment", "surface_area",
                  "capacity", "status", "available_from", "description", "equipments", "photo"]
        widgets = {"available_from": DateInput()}


def _form(model_class, names, **widget_map):
    """Short way to declare the simple reference forms."""
    meta = type("Meta", (), {"model": model_class, "fields": names, "widgets": widget_map})
    return type(forms.ModelForm)(f"{model_class.__name__}Form", (BootstrapMixin, forms.ModelForm), {"Meta": meta})


BoroughForm = _form(Borough, ["name"])
ApartmentForm = _form(Apartment, ["floor", "apartment_number", "surface_area"])
ServiceForm = _form(Service, ["name"])
EquipmentForm = _form(Equipment, ["name", "description"])
FacilityForm = _form(SharedFacility, ["residence", "name", "category", "capacity"])
PeriodForm = _form(RoomStatusPeriod, ["room", "status", "start_date", "end_date", "reason"],
                   start_date=DateInput(), end_date=DateInput())
