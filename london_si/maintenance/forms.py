from django import forms

from accounts.models import User
from residences.forms import BootstrapMixin, DateInput
from residences.models import Residence, Room, SharedFacility
from students.models import Student

from .models import Complaint, MaintenanceRequest
from .services import NEXT


class RequestForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceRequest
        fields = ["student", "room", "shared_facility", "category", "urgency",
                  "description", "photo"]

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        if student:  # a student only reports about where they live
            del self.fields["student"]
            self.instance.student = student
            rooms = Room.objects.filter(agreements__students=student,
                                        agreements__status="active")
            self.fields["room"].queryset = rooms.distinct()
            self.fields["shared_facility"].queryset = SharedFacility.objects.filter(
                residence__buildings__floors__rooms__in=rooms).distinct()


class HandleForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceRequest
        fields = ["status", "urgency", "assigned_to", "external_provider", "planned_date",
                  "target_date", "diagnosis", "actions_done", "duration_minutes"]
        widgets = {"planned_date": forms.DateTimeInput(attrs={"type": "datetime-local"},
                                                       format="%Y-%m-%dT%H:%M"),
                   "target_date": DateInput()}
        labels = {"actions_done": "Actions done and observations"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current = self.instance.status
        allowed = [current] + NEXT.get(current, [])
        self.fields["status"].choices = [
            c for c in MaintenanceRequest.STATUS_CHOICES if c[0] in allowed]
        self.fields["assigned_to"].queryset = User.objects.filter(role__code="maintenance")


class BlockForm(BootstrapMixin, forms.Form):
    start_date = forms.DateField(widget=DateInput())
    end_date = forms.DateField(widget=DateInput(), required=False)


class ConfirmForm(BootstrapMixin, forms.Form):
    rating = forms.IntegerField(min_value=1, max_value=5, label="Your rating (1 to 5)")


class RequestFilter(BootstrapMixin, forms.Form):
    residence = forms.ModelChoiceField(Residence.objects.all(), required=False)
    room = forms.ModelChoiceField(Room.objects.all(), required=False)
    category = forms.ChoiceField(
        choices=[("", "All")] + MaintenanceRequest.CATEGORY_CHOICES, required=False)
    urgency = forms.ChoiceField(
        choices=[("", "All")] + MaintenanceRequest.URGENCY_CHOICES, required=False)
    status = forms.ChoiceField(
        choices=[("", "All")] + MaintenanceRequest.STATUS_CHOICES, required=False)
    technician = forms.ModelChoiceField(
        User.objects.filter(role__code="maintenance"), required=False)
    date_from = forms.DateField(widget=DateInput(), required=False)
    date_to = forms.DateField(widget=DateInput(), required=False)
    late_only = forms.BooleanField(required=False)


class ComplaintForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ["student", "type", "description"]

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        if student:
            del self.fields["student"]
            self.instance.student = student


class ResponseForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ["status", "response"]
