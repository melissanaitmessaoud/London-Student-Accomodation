from django import forms

from residences.forms import BootstrapMixin, DateInput

from .models import Application, ApplicationChoice, Proposal


class ApplicationForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Application
        fields = ["student", "academic_period", "arrival_date", "departure_date",
                  "preferred_type", "preferred_borough", "budget", "guarantor", "channel",
                  "preferences", "observations"]
        widgets = {"arrival_date": DateInput(), "departure_date": DateInput(),
                   "preferences": forms.Textarea(attrs={"rows": 2}),
                   "observations": forms.Textarea(attrs={"rows": 2})}


class ChoiceForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = ApplicationChoice
        fields = ["residence"]


class ProposalForm(BootstrapMixin, forms.Form):
    arrival_date = forms.DateField(widget=DateInput())
    expiry_date = forms.DateField(widget=DateInput(), required=False,
                                  help_text="Empty = 7 days from today")
