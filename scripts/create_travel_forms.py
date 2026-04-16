from pathlib import Path

target = Path("/opt/workflow/django/travel/forms.py")

content = '''from django import forms
from django.contrib.auth import get_user_model

from .models import TravelRequest, TravelTraveller, TravelGradeAllowance

User = get_user_model()


class TravelRequestForm(forms.ModelForm):
    class Meta:
        model = TravelRequest
        fields = [
            "team_leader",
            "team_leader_name",
            "team_leader_grade",
            "purpose_of_travel",
            "travel_mode",
            "own_car_reg",
            "departure_date",
            "return_date",
            "number_of_nights",
            "accommodation_type",
            "destination",
            "signature_name",
        ]
        widgets = {
            "team_leader": forms.Select(attrs={"class": "form-select"}),
            "team_leader_name": forms.TextInput(attrs={"class": "form-control"}),
            "team_leader_grade": forms.Select(attrs={"class": "form-select"}),
            "purpose_of_travel": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "travel_mode": forms.Select(attrs={"class": "form-select"}),
            "own_car_reg": forms.TextInput(attrs={"class": "form-control"}),
            "departure_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "return_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "number_of_nights": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "accommodation_type": forms.Select(attrs={"class": "form-select"}),
            "destination": forms.TextInput(attrs={"class": "form-control"}),
            "signature_name": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["team_leader"].queryset = User.objects.filter(is_active=True).order_by(
            "first_name", "last_name", "username"
        )
        self.fields["team_leader"].required = False
        self.fields["team_leader_name"].required = False
        self.fields["team_leader_grade"].required = False

        grade_choices = [("", "Select grade")]
        grades = TravelGradeAllowance.objects.filter(is_active=True).order_by("grade").values_list("grade", flat=True)
        grade_choices.extend((g, g) for g in grades)
        self.fields["team_leader_grade"].widget.choices = grade_choices

        self.fields["team_leader"].label_from_instance = self._user_label

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            return f"{full_name} - {user.username}"
        return user.username

    def clean(self):
        cleaned = super().clean()
        departure_date = cleaned.get("departure_date")
        return_date = cleaned.get("return_date")
        number_of_nights = cleaned.get("number_of_nights")

        if departure_date and return_date and return_date < departure_date:
            self.add_error("return_date", "Return date cannot be earlier than departure date.")

        if number_of_nights is not None and number_of_nights < 0:
            self.add_error("number_of_nights", "Number of nights cannot be negative.")

        travel_mode = cleaned.get("travel_mode")
        own_car_reg = (cleaned.get("own_car_reg") or "").strip()

        if travel_mode == "PRIVATE_CAR" and not own_car_reg:
            self.add_error("own_car_reg", "Own car registration is required for private car travel.")

        team_leader = cleaned.get("team_leader")
        team_leader_name = (cleaned.get("team_leader_name") or "").strip()

        if not team_leader and not team_leader_name:
            self.add_error("team_leader", "Select an internal team leader or enter the team leader name.")

        return cleaned


class TravelTravellerForm(forms.ModelForm):
    class Meta:
        model = TravelTraveller
        fields = [
            "internal_user",
            "full_name",
            "grade",
            "number_of_nights",
            "commutation_rate",
            "subsistence_rate",
            "out_of_pocket_rate",
            "cost_code",
            "is_external",
        ]
        widgets = {
            "internal_user": forms.Select(attrs={"class": "form-select"}),
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "grade": forms.Select(attrs={"class": "form-select"}),
            "number_of_nights": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "commutation_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "subsistence_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "out_of_pocket_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "cost_code": forms.TextInput(attrs={"class": "form-control"}),
            "is_external": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["internal_user"].queryset = User.objects.filter(is_active=True).order_by(
            "first_name", "last_name", "username"
        )
        self.fields["internal_user"].required = False
        self.fields["full_name"].required = False

        grade_choices = [("", "Select grade")]
        grades = TravelGradeAllowance.objects.filter(is_active=True).order_by("grade").values_list("grade", flat=True)
        grade_choices.extend((g, g) for g in grades)
        self.fields["grade"].widget.choices = grade_choices

        self.fields["internal_user"].label_from_instance = self._user_label

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            return f"{full_name} - {user.username}"
        return user.username

    def clean(self):
        cleaned = super().clean()
        internal_user = cleaned.get("internal_user")
        full_name = (cleaned.get("full_name") or "").strip()
        is_external = cleaned.get("is_external")

        if not internal_user and not full_name:
            self.add_error("internal_user", "Select an internal traveller or enter the traveller name.")

        if is_external and internal_user:
            self.add_error("internal_user", "External travellers should not have an internal user selected.")

        if not is_external and not internal_user and full_name:
            # Allow manually entered names for now, even if not external
            pass

        return cleaned
'''

target.write_text(content)
print(f"Wrote: {target}")
