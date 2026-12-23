from django import forms

from residences.forms import BootstrapMixin, DateInput
from students.models import Student

from .models import Agreement, Inspection, RightToRentCheck

HOUSE_RULES = ("Respect quiet hours from 23:00 to 07:00. No smoking indoors. "
               "Guests must be registered at reception. Report any damage quickly.")


class AgreementForm(BootstrapMixin, forms.Form):
    billing_frequency = forms.ChoiceField(choices=Agreement.BILLING_CHOICES, initial="monthly")
    deposit_amount = forms.DecimalField(min_value=0, max_digits=9, decimal_places=2,
                                        initial=500, help_text="0 = no deposit")
    house_rules = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), initial=HOUSE_RULES)


class OccupantForm(BootstrapMixin, forms.Form):
    student = forms.ModelChoiceField(Student.objects.all())


class RightToRentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = RightToRentCheck
        fields = ["student", "check_date", "method", "result", "proof"]
        widgets = {"check_date": DateInput()}

    def __init__(self, *args, agreement, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = agreement.students.all()


class CheckInForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Inspection
        fields = ["inspection_date", "keys_handed_over", "remarks", "photo"]
        widgets = {"inspection_date": DateInput()}
        labels = {"keys_handed_over": "Keys / access cards handed over",
                  "remarks": "Instructions and condition of room, furniture, equipment"}


class CheckOutForm(CheckInForm):
    class Meta(CheckInForm.Meta):
        fields = ["inspection_date", "keys_handed_over", "remarks", "damage_cost", "photo"]
        labels = {"keys_handed_over": "Keys / access cards returned",
                  "remarks": "Condition compared with check-in, damage, missing items"}
