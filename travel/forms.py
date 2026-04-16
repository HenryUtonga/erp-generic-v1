from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.db import models

from .models import TravelRequest, TravelTraveller, TravelVehicleAssignment
from transport.models import TransportDriver, TransportVehicle
from admin_assist.models import Hotel

User = get_user_model()


class TravelRequestForm(forms.ModelForm):
    class Meta:
        model = TravelRequest
        fields = [
            "team_leader",
            "team_leader_name",
            "team_leader_grade",
            "purpose_of_travel",
            "signature_name",
        ]
        widgets = {
            "team_leader": forms.Select(attrs={"class": "form-select"}),
            "team_leader_name": forms.TextInput(attrs={"class": "form-control"}),
            "team_leader_grade": forms.Select(attrs={"class": "form-select"}),
            "purpose_of_travel": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "signature_name": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["team_leader"].queryset = User.objects.filter(
            is_active=True
        ).order_by("first_name", "last_name", "username")
        self.fields["team_leader"].required = False
        self.fields["team_leader_name"].required = False
        self.fields["team_leader_grade"].required = False
        self.fields["team_leader"].label_from_instance = self._user_label

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            return f"{full_name} - {user.username}"
        return user.username

    def clean(self):
        cleaned = super().clean()
        team_leader = cleaned.get("team_leader")
        team_leader_name = (cleaned.get("team_leader_name") or "").strip()

        if not team_leader and not team_leader_name:
            self.add_error("team_leader", "Select an internal team leader or enter the team leader name.")

        return cleaned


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

        if vehicle_identifier:
            vehicle = TransportVehicle.objects.filter(
                registration_number=vehicle_identifier,
                is_active=True,
            ).first()
            if not vehicle:
                self.add_error("vehicle_identifier", "Selected vehicle is invalid or inactive.")
            else:
                cleaned["vehicle_type"] = vehicle.assignment_type
                current_travel = getattr(self.instance, "travel_request", None)

                if current_travel:
                    current_dates = current_travel.travellers.aggregate(
                        min_departure=models.Min("departure_date"),
                        max_return=models.Max("return_date"),
                    )
                    current_start = current_dates.get("min_departure")
                    current_end = current_dates.get("max_return")

                    if current_start and current_end:
                        vehicle_conflicts = TravelVehicleAssignment.objects.filter(
                            vehicle_identifier=vehicle_identifier,
                            travel_request__status__in=["APPROVED", "ENDORSED", "SUBMITTED"],
                            travel_request__travellers__departure_date__lte=current_end,
                            travel_request__travellers__return_date__gte=current_start,
                        ).exclude(pk=self.instance.pk).exclude(
                            travel_request=current_travel
                        ).distinct()

                        if vehicle_conflicts.exists():
                            conflict = vehicle_conflicts.first()
                            self.add_error(
                                "vehicle_identifier",
                                (
                                    f"Selected vehicle is already assigned to "
                                    f"{conflict.travel_request.reference} "
                                    f"for overlapping travel dates."
                                ),
                            )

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
                current_travel = getattr(self.instance, "travel_request", None)

                if current_travel:
                    current_dates = current_travel.travellers.aggregate(
                        min_departure=models.Min("departure_date"),
                        max_return=models.Max("return_date"),
                    )
                    current_start = current_dates.get("min_departure")
                    current_end = current_dates.get("max_return")

                    if current_start and current_end:
                        driver_conflicts = TravelVehicleAssignment.objects.filter(
                            assigned_driver_user=assigned_driver_user,
                            travel_request__status__in=["APPROVED", "ENDORSED", "SUBMITTED"],
                            travel_request__travellers__departure_date__lte=current_end,
                            travel_request__travellers__return_date__gte=current_start,
                        ).exclude(pk=self.instance.pk).exclude(
                            travel_request=current_travel
                        ).distinct()

                        if driver_conflicts.exists():
                            conflict = driver_conflicts.first()
                            self.add_error(
                                "assigned_driver_user",
                                (
                                    f"Selected driver is already assigned to "
                                    f"{conflict.travel_request.reference} "
                                    f"for overlapping travel dates."
                                ),
                            )

        else:
            cleaned["assigned_driver_name"] = ""

        return cleaned


class TravelTravellerForm(forms.ModelForm):
    number_of_nights = forms.IntegerField(
        required=False,
        disabled=True,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 0}),
    )

    class Meta:
        model = TravelTraveller
        fields = [
            "internal_user",
            "full_name",
            "destination",
            "use_custom_trip",
            "custom_destination_name",
            "custom_distance_km",
            "custom_fuel_litres",
            "departure_date",
            "return_date",
            "number_of_nights",
            "travel_mode",
            "own_car_reg",
            "allowance_type",
            "accommodation",
            "placeholder_hotel",
            "t_and_t_category",
            "external_allowance_type",
            "commutation_rate",
            "subsistence_rate",
            "out_of_pocket_rate",
            "cost_code",
            "is_external",
        ]
        widgets = {
            "internal_user": forms.Select(attrs={"class": "form-select"}),
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "destination": forms.Select(attrs={"class": "form-select"}),
            "use_custom_trip": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "custom_destination_name": forms.TextInput(attrs={"class": "form-control"}),
            "custom_distance_km": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "custom_fuel_litres": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "departure_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "return_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "travel_mode": forms.Select(attrs={"class": "form-select"}),
            "own_car_reg": forms.TextInput(attrs={"class": "form-control"}),
            "allowance_type": forms.Select(attrs={"class": "form-select"}),
            "accommodation": forms.TextInput(attrs={"class": "form-control"}),
            "placeholder_hotel": forms.Select(attrs={"class": "form-select"}),
            "t_and_t_category": forms.TextInput(attrs={"class": "form-control"}),
            "external_allowance_type": forms.Select(attrs={"class": "form-select"}),
            "commutation_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "subsistence_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "out_of_pocket_rate": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "cost_code": forms.TextInput(attrs={"class": "form-control"}),
            "is_external": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["internal_user"].queryset = User.objects.filter(
            is_active=True
        ).order_by("first_name", "last_name", "username")
        self.fields["internal_user"].required = False
        self.fields["full_name"].required = False
        self.fields["destination"].required = False
        self.fields["use_custom_trip"].required = False
        self.fields["custom_destination_name"].required = False
        self.fields["custom_distance_km"].required = False
        self.fields["custom_fuel_litres"].required = False
        self.fields["departure_date"].required = False
        self.fields["return_date"].required = False
        self.fields["travel_mode"].required = False
        self.fields["own_car_reg"].required = False
        self.fields["allowance_type"].required = False
        self.fields["accommodation"].required = False
        self.fields["placeholder_hotel"].required = False
        self.fields["t_and_t_category"].required = False
        self.fields["external_allowance_type"].required = False
        self.fields["commutation_rate"].required = False
        self.fields["subsistence_rate"].required = False
        self.fields["out_of_pocket_rate"].required = False
        self.fields["cost_code"].required = False
        self.fields["is_external"].required = False
        self.fields["internal_user"].label_from_instance = self._user_label
        from transport.models import TransportDestination
        self.fields["destination"].queryset = TransportDestination.objects.filter(
            is_active=True,
        ).order_by("name")
        self.fields["internal_user"].label = "Traveller"
        self.fields["full_name"].label = "Traveller Name"
        self.fields["external_allowance_type"].label = "Allowance Type"
        self.fields["placeholder_hotel"].queryset = Hotel.objects.filter(
            is_active=True,
        ).order_by("location", "name")


        if self.instance and self.instance.pk and self.instance.departure_date and self.instance.return_date:
            self.fields["number_of_nights"].initial = (self.instance.return_date - self.instance.departure_date).days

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

        departure_date = cleaned.get("departure_date")
        return_date = cleaned.get("return_date")

        use_custom_trip = cleaned.get("use_custom_trip")
        custom_destination_name = (cleaned.get("custom_destination_name") or "").strip()
        custom_distance_km = cleaned.get("custom_distance_km")
        custom_fuel_litres = cleaned.get("custom_fuel_litres")

        travel_mode = cleaned.get("travel_mode")
        own_car_reg = (cleaned.get("own_car_reg") or "").strip()
        accommodation = (cleaned.get("accommodation") or "").strip()
        allowance_type = cleaned.get("allowance_type")
        external_allowance_type = cleaned.get("external_allowance_type")
        visible_destination = cleaned.get("destination")
        visible_t_and_t = (cleaned.get("t_and_t_category") or "").strip()

        if is_external:
            cleaned["travel_mode"] = "COMPANY_CAR"
            cleaned["own_car_reg"] = ""
            travel_mode = "COMPANY_CAR"
            own_car_reg = ""
        if is_external:
            row_has_data = any([
                full_name,
                visible_destination,
                use_custom_trip,
                custom_destination_name,
                custom_distance_km,
                custom_fuel_litres,
                departure_date,
                return_date,
                accommodation,
                external_allowance_type,
                visible_t_and_t,
            ])
        else:
            row_has_data = any([
                internal_user,
                full_name,
                visible_destination,
                use_custom_trip,
                custom_destination_name,
                custom_distance_km,
                custom_fuel_litres,
                departure_date,
                return_date,
                own_car_reg,
                allowance_type,
                accommodation,
            ])

        if not row_has_data:
            return cleaned


        # -----------------------------
        # INTERNAL vs EXTERNAL VALIDATION
        # -----------------------------

        # -----------------------------
        # INTERNAL vs EXTERNAL VALIDATION
        # -----------------------------
        if is_external:
            if internal_user:
                self.add_error("internal_user", "External travellers should not have an internal user selected.")
            if not full_name:
                self.add_error("full_name", "Enter the external traveller name.")
            if not external_allowance_type:
                self.add_error("external_allowance_type", "Select the external allowance type.")

        else:
            if not internal_user:
                self.add_error("internal_user", "Select the internal traveller.")
            cleaned["full_name"] = full_name
        # -----------------------------
        # DATE VALIDATION
        # -----------------------------
        if departure_date and return_date and return_date < departure_date:
            self.add_error("return_date", "Return date cannot be earlier than departure date.")
        # -----------------------------
        # CUSTOM TRIP VALIDATION
        # -----------------------------
        if use_custom_trip:
            if not custom_destination_name:
                self.add_error("custom_destination_name", "Enter the custom destination.")
            if custom_distance_km in [None, ""]:
                self.add_error("custom_distance_km", "Enter the custom distance in KM.")
            elif custom_distance_km <= 0:
                self.add_error("custom_distance_km", "Custom distance must be greater than zero.")

            if cleaned.get("destination"):
                cleaned["destination"] = None
        else:
            cleaned["custom_destination_name"] = ""
            cleaned["custom_distance_km"] = None
            cleaned["custom_fuel_litres"] = None
        # -----------------------------
        # EXTERNAL LOGIC
        # -----------------------------
        if is_external:
            cleaned["allowance_type"] = ""
            cleaned["commutation_rate"] = 0
            cleaned["subsistence_rate"] = 0
            cleaned["out_of_pocket_rate"] = 0
            cleaned["placeholder_hotel"] = None

            if external_allowance_type == "ACCOMMODATION" and not accommodation:
                self.add_error("accommodation", "Accommodation amount/details are required.")

            if external_allowance_type == "T_AND_T" and not (cleaned.get("t_and_t_category") or "").strip():
                self.add_error("t_and_t_category", "T & T details are required.")

        # -----------------------------
        # INTERNAL LOGIC
        # -----------------------------
        else:
            cleaned["external_allowance_type"] = ""
            cleaned["t_and_t_category"] = ""

            # Subsistence and Commutation do not use hotel
            if allowance_type in ["SUBSISTENCE", "COMMUTATION"]:
                cleaned["accommodation"] = ""
                cleaned["placeholder_hotel"] = None

        # -----------------------------
        # NIGHTS CALCULATION
        # -----------------------------
        if departure_date and return_date:
            cleaned["number_of_nights"] = (return_date - departure_date).days
        else:
            cleaned["number_of_nights"] = 0

        # -----------------------------
        # TRAVEL CONFLICT ENGINE
        # -----------------------------
        if internal_user and departure_date and return_date:
            conflicts = TravelTraveller.objects.filter(
                internal_user=internal_user
            ).exclude(
                pk=self.instance.pk
            )

            if self.instance.pk and self.instance.travel_request_id:
                conflicts = conflicts.exclude(
                    travel_request_id=self.instance.travel_request_id
                )

            conflicts = conflicts.filter(
                Q(departure_date__lte=return_date) &
                Q(return_date__gte=departure_date)
            )

            if conflicts.exists():
                conflict = conflicts.first()
                ref = conflict.travel_request.reference
                raise forms.ValidationError(
                    f"{internal_user} is already scheduled for travel "
                    f"({conflict.departure_date} to {conflict.return_date}) "
                    f"on {ref}."
                )

        return cleaned
