from pathlib import Path

path = Path("/opt/workflow/django/travel/forms.py")
text = path.read_text()

if "class TravelTransportAssignmentForm(forms.ModelForm):" in text:
    print("Transport assignment form already exists. No changes made.")
    raise SystemExit(0)

insert_after = """from .models import TravelRequest, TravelTraveller
"""
addition = """
from transport.models import TransportDriver, TransportVehicle
"""

if addition.strip() not in text:
    text = text.replace(insert_after, insert_after + addition, 1)

new_form = """


class TravelTransportAssignmentForm(forms.ModelForm):
    class Meta:
        model = TravelVehicleAssignment
        fields = [
            "vehicle_identifier",
            "vehicle_type",
            "assigned_driver_user",
            "assigned_driver_name",
            "notes",
        ]
        widgets = {
            "vehicle_identifier": forms.Select(attrs={"class": "form-select"}),
            "vehicle_type": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "assigned_driver_user": forms.Select(attrs={"class": "form-select"}),
            "assigned_driver_name": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["vehicle_identifier"].required = True
        self.fields["assigned_driver_user"].required = False
        self.fields["assigned_driver_name"].required = False
        self.fields["notes"].required = False

        vehicle_choices = [("", "Select vehicle")]
        for vehicle in TransportVehicle.objects.filter(is_active=True).select_related("base_destination").order_by(
            "base_destination__name", "registration_number"
        ):
            base = vehicle.base_destination.name if vehicle.base_destination else "No Base"
            label = f"{vehicle.registration_number} - {vehicle.make} {vehicle.model} ({base})"
            vehicle_choices.append((vehicle.registration_number, label))

        self.fields["vehicle_identifier"].widget.choices = vehicle_choices

        self.fields["assigned_driver_user"].queryset = (
            User.objects.filter(
                is_active=True,
                transport_driver_profile__isnull=False,
                transport_driver_profile__is_active=True,
            )
            .select_related("transport_driver_profile")
            .order_by("first_name", "last_name", "username")
            .distinct()
        )
        self.fields["assigned_driver_user"].label_from_instance = self._user_label

        if self.instance and self.instance.pk:
            selected_vehicle = TransportVehicle.objects.filter(
                registration_number=self.instance.vehicle_identifier,
                is_active=True,
            ).first()
            if selected_vehicle:
                self.fields["vehicle_type"].initial = selected_vehicle.get_assignment_type_display()

            if self.instance.assigned_driver_user_id:
                driver = TransportDriver.objects.filter(
                    user=self.instance.assigned_driver_user,
                    is_active=True,
                ).first()
                if driver:
                    self.fields["assigned_driver_name"].initial = driver.full_name
                else:
                    self.fields["assigned_driver_name"].initial = (
                        self.instance.assigned_driver_user.get_full_name()
                        or self.instance.assigned_driver_user.username
                    )

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        driver = getattr(user, "transport_driver_profile", None)
        base = ""
        if driver and driver.base_destination:
            base = f" ({driver.base_destination.name})"

        if full_name:
            return f"{full_name} - {user.username}{base}"
        return f"{user.username}{base}"

    def clean(self):
        cleaned = super().clean()

        vehicle_identifier = (cleaned.get("vehicle_identifier") or "").strip()
        assigned_driver_user = cleaned.get("assigned_driver_user")

        cleaned["vehicle_identifier"] = vehicle_identifier

        vehicle = None
        if vehicle_identifier:
            vehicle = TransportVehicle.objects.filter(
                registration_number=vehicle_identifier,
                is_active=True,
            ).first()
            if not vehicle:
                self.add_error("vehicle_identifier", "Selected vehicle is invalid or inactive.")
            else:
                cleaned["vehicle_type"] = vehicle.assignment_type

        if assigned_driver_user:
            driver = TransportDriver.objects.filter(
                user=assigned_driver_user,
                is_active=True,
            ).first()
            if not driver:
                self.add_error("assigned_driver_user", "Selected user is not an active transport driver.")
            else:
                cleaned["assigned_driver_name"] = driver.full_name or (
                    assigned_driver_user.get_full_name() or assigned_driver_user.username
                )
        else:
            cleaned["assigned_driver_name"] = ""

        return cleaned
"""

replace_target = "class TravelTravellerForm(forms.ModelForm):"
if replace_target not in text:
    raise SystemExit("Could not find insertion point for new transport assignment form.")

text = text.replace(
    replace_target,
    "from .models import TravelRequest, TravelTraveller, TravelVehicleAssignment\n\n\n" + new_form + "\n\n" + replace_target,
    1,
)

text = text.replace(
    "from .models import TravelRequest, TravelTraveller\n\n\nfrom transport.models import TransportDriver, TransportVehicle\n",
    "from .models import TravelRequest, TravelTraveller, TravelVehicleAssignment\nfrom transport.models import TransportDriver, TransportVehicle\n",
    1,
)

path.write_text(text)
print("Updated django/travel/forms.py")
