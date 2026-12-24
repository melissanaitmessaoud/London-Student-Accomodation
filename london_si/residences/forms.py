from django import forms

from .models import (AccommodationType, Building, Floor, Price, Residence, Room)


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
                  "borough", "manager", "status"]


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
                  "start_date", "end_date", "included_charges"]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}


class RoomForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Room
        fields = ["floor", "room_number", "accommodation_type", "apartment", "surface_area",
                  "capacity", "status", "available_from", "description", "equipments", "photo"]
        widgets = {"available_from": DateInput()}
