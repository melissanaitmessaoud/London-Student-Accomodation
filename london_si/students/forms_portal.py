from django import forms
from django.contrib.auth.password_validation import validate_password

from accounts.models import User
from residences.forms import BootstrapMixin, DateInput
from residences.models import FacilityBooking

from .models import Document, Guarantor, Student


class SignupForm(BootstrapMixin, forms.Form):
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    password_again = forms.CharField(widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        # never attach an existing record to a new password without a check by staff
        if User.objects.filter(email__iexact=email).exists() or \
                Student.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This e-mail is already registered. Log in, or ask reception for access.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("password_again"):
            raise forms.ValidationError("The two passwords are different.")
        if data.get("password"):
            validate_password(data["password"])
        return data


class ProfileForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = ["first_name", "last_name", "phone", "current_address", "university",
                  "student_number", "course", "academic_level", "study_start_date",
                  "expected_arrival_date", "emergency_contact"]
        widgets = {"study_start_date": DateInput(), "expected_arrival_date": DateInput()}


class MyDocumentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Document
        fields = ["document_type", "file_name", "file"]


class MyGuarantorForm(BootstrapMixin, forms.ModelForm):
    proof = forms.FileField(required=False, label="Supporting document")

    class Meta:
        model = Guarantor
        fields = ["first_name", "last_name", "email", "phone", "address", "relationship"]


class BookingForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = FacilityBooking
        fields = ["facility", "date", "start_time", "end_time"]
        widgets = {"date": DateInput(),
                   "start_time": forms.TimeInput(attrs={"type": "time"}),
                   "end_time": forms.TimeInput(attrs={"type": "time"})}
