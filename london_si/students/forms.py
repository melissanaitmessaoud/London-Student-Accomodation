from django import forms

from residences.forms import BootstrapMixin, DateInput

from .models import Document, Guarantor, Student, University


class UniversityForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = University
        fields = ["name", "address", "website", "latitude", "longitude"]


class GuarantorForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Guarantor
        fields = ["first_name", "last_name", "email", "phone", "address", "relationship",
                  "verification_status"]


class StudentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = ["first_name", "last_name", "email", "phone", "current_address",
                  "student_number", "university", "course", "academic_level",
                  "study_start_date", "expected_arrival_date", "emergency_contact"]
        widgets = {"study_start_date": DateInput(), "expected_arrival_date": DateInput()}


class DocumentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Document
        fields = ["student", "guarantor", "document_type", "file_name", "file"]
        help_texts = {"document_type": "e.g. enrolment letter, passport, proof of income"}

    def clean(self):
        data = super().clean()
        if not data.get("student") and not data.get("guarantor"):
            raise forms.ValidationError("Choose a student or a guarantor for this document.")
        return data
