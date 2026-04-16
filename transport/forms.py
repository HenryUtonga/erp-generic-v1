from django import forms

from .models import (
    TransportDestination,
    TransportEmployeeProfile,
    TransportGrade,
    TransportVehicle,
    TransportDriver,
    TransportRouteDistance,
)


class TransportEmployeeProfileForm(forms.ModelForm):
    class Meta:
        model = TransportEmployeeProfile
        fields = [
            "base_destination",
            "grade",
            "assigned_vehicle",
            "is_active",
            "bank_name",
            "bank_account_name",
            "bank_account_number",
            "bank_sort_code",
        ]
        widgets = {
            "base_destination": forms.Select(attrs={"class": "form-select"}),
            "grade": forms.Select(attrs={"class": "form-select"}),
            "assigned_vehicle": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "bank_name": forms.TextInput(attrs={"class": "form-control"}),
            "bank_account_name": forms.TextInput(attrs={"class": "form-control"}),
            "bank_account_number": forms.TextInput(attrs={"class": "form-control"}),
            "bank_sort_code": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["base_destination"].queryset = TransportDestination.objects.filter(
            name__in=["Lilongwe", "Blantyre", "Mzuzu"],
            is_active=True,
        ).order_by("name")

        self.fields["grade"].queryset = TransportGrade.objects.filter(
            is_active=True,
        ).order_by("name")

        self.fields["assigned_vehicle"].queryset = TransportVehicle.objects.filter(
            is_active=True,
        ).select_related("base_destination").order_by(
            "base_destination__name",
            "registration_number",
        )

        self.fields["base_destination"].required = False
        self.fields["grade"].required = False
        self.fields["assigned_vehicle"].required = False

    def clean(self):
        cleaned = super().clean()
        base_destination = cleaned.get("base_destination")
        assigned_vehicle = cleaned.get("assigned_vehicle")

        if assigned_vehicle and base_destination and assigned_vehicle.base_destination_id != base_destination.id:
            self.add_error(
                "assigned_vehicle",
                "Assigned vehicle office must match the employee base office.",
            )

        return cleaned

class TransportDriverForm(forms.ModelForm):
    class Meta:
        model = TransportDriver
        fields = [
            "user",
            "phone_number",
            "license_number",
            "base_destination",
            "is_active",
        ]
        widgets = {
            "user": forms.Select(attrs={"class": "form-select"}),
            "phone_number": forms.TextInput(attrs={"class": "form-control"}),
            "license_number": forms.TextInput(attrs={"class": "form-control"}),
            "base_destination": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        from django.contrib.auth import get_user_model
        User = get_user_model()

        used_driver_user_ids = TransportDriver.objects.exclude(
            pk=self.instance.pk if self.instance and self.instance.pk else None
        ).filter(
            user__isnull=False
        ).values_list("user_id", flat=True)

        self.fields["user"].queryset = User.objects.filter(
            is_active=True,
        ).exclude(
            id__in=used_driver_user_ids
        ).order_by("first_name", "last_name", "username")

        self.fields["base_destination"].queryset = TransportDestination.objects.filter(
            name__in=["Lilongwe", "Blantyre", "Mzuzu"],
            is_active=True,
        ).order_by("name")

        self.fields["base_destination"].required = False
        self.fields["user"].required = True

        self.fields["user"].label_from_instance = self._user_label

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            return f"{full_name} - {user.username}"
        return user.username

    def clean(self):
        cleaned = super().clean()
        user = cleaned.get("user")
        base_destination = cleaned.get("base_destination")

        if user and not base_destination:
            profile = getattr(user, "transport_profile", None)
            if profile and profile.base_destination:
                cleaned["base_destination"] = profile.base_destination

        return cleaned


class TransportRouteDistanceForm(forms.ModelForm):
    class Meta:
        model = TransportRouteDistance
        fields = [
            "from_destination",
            "to_destination",
            "distance_km",
            "is_active",
        ]
        widgets = {
            "from_destination": forms.Select(attrs={"class": "form-select"}),
            "to_destination": forms.Select(attrs={"class": "form-select"}),
            "distance_km": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["from_destination"].queryset = TransportDestination.objects.filter(
            is_active=True,
        ).order_by("name")

        self.fields["to_destination"].queryset = TransportDestination.objects.filter(
            is_active=True,
        ).order_by("name")

    def clean(self):
        cleaned = super().clean()
        from_destination = cleaned.get("from_destination")
        to_destination = cleaned.get("to_destination")

        if from_destination and to_destination and from_destination == to_destination:
            self.add_error("to_destination", "From and To destinations cannot be the same.")

        return cleaned

# ===============================
# TRANSPORT DEFAULTS FORMS
# ===============================

from .models import TransportFuelSetting, TransportSetting
from travel.models import TravelGradeAllowance


class TransportFuelSettingForm(forms.ModelForm):
    class Meta:
        model = TransportFuelSetting
        fields = ["fuel_type", "litres_per_km", "is_active"]
        widgets = {
            "fuel_type": forms.Select(attrs={"class": "form-select"}),
            "litres_per_km": forms.NumberInput(attrs={"class": "form-control", "step": "0.0001"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class TransportSettingForm(forms.ModelForm):
    class Meta:
        model = TransportSetting
        fields = ["key", "value", "description", "is_active"]
        widgets = {
            "key": forms.TextInput(attrs={"class": "form-control"}),
            "value": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "description": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class TravelGradeAllowanceForm(forms.ModelForm):
    class Meta:
        model = TravelGradeAllowance
        fields = [
            "grade",
            "commutation_rate",
            "subsistence_rate",
            "out_of_pocket_rate",
            "bnb_rate",
            "is_active",
        ]
        widgets = {
            "grade": forms.TextInput(attrs={"class": "form-control"}),
            "commutation_rate": forms.NumberInput(attrs={"class": "form-control"}),
            "subsistence_rate": forms.NumberInput(attrs={"class": "form-control"}),
            "out_of_pocket_rate": forms.NumberInput(attrs={"class": "form-control"}),
            "bnb_rate": forms.NumberInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

class TransportVehicleForm(forms.ModelForm):
    class Meta:
        model = TransportVehicle
        fields = [
            "registration_number",
            "make",
            "model",
            "fuel_type",
            "assignment_type",
            "base_destination",
            "assigned_to",
            "is_active",
        ]
        widgets = {
            "registration_number": forms.TextInput(attrs={"class": "form-control"}),
            "make": forms.TextInput(attrs={"class": "form-control"}),
            "model": forms.TextInput(attrs={"class": "form-control"}),
            "fuel_type": forms.Select(attrs={"class": "form-select"}),
            "assignment_type": forms.Select(attrs={"class": "form-select"}),
            "base_destination": forms.Select(attrs={"class": "form-select"}),
            "assigned_to": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].required = False
