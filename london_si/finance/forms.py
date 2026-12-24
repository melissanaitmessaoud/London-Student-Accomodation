from django import forms
from django.utils import timezone

from residences.forms import BootstrapMixin, DateInput
from residences.models import Residence
from students.models import Student

from .models import Invoice, Payment

METHODS = [m for m in Payment.METHOD_CHOICES if m[0] != "deposit"]


class PaymentForm(BootstrapMixin, forms.Form):
    amount = forms.DecimalField(max_digits=9, decimal_places=2, min_value=0.01)
    payment_date = forms.DateField(widget=DateInput(), initial=timezone.localdate)
    method = forms.ChoiceField(choices=METHODS)
    reference = forms.CharField(required=False, max_length=100)


class SettleForm(BootstrapMixin, forms.Form):
    damage = forms.DecimalField(min_value=0, initial=0, label="Damage deduction")
    arrears = forms.DecimalField(min_value=0, initial=0, label="Unpaid rent deduction")
    reason = forms.CharField(required=False, max_length=255)


class CancelForm(BootstrapMixin, forms.Form):
    reason = forms.CharField(max_length=255)


class InvoiceFilter(BootstrapMixin, forms.Form):
    student = forms.ModelChoiceField(Student.objects.all(), required=False)
    residence = forms.ModelChoiceField(Residence.objects.all(), required=False)
    status = forms.ChoiceField(choices=[("", "All")] + Invoice.STATUS_CHOICES, required=False)
    due_from = forms.DateField(widget=DateInput(), required=False)
    due_to = forms.DateField(widget=DateInput(), required=False)


class PaymentFilter(BootstrapMixin, forms.Form):
    student = forms.ModelChoiceField(Student.objects.all(), required=False)
    residence = forms.ModelChoiceField(Residence.objects.all(), required=False)
    agent = forms.EmailField(required=False, label="Recorded by (e-mail)")
    date_from = forms.DateField(widget=DateInput(), required=False)
    date_to = forms.DateField(widget=DateInput(), required=False)
