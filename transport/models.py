from django.conf import settings
from django.db import models


class TransportGrade(models.Model):
    name = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class TransportDestination(models.Model):
    REGION_CHOICES = [
        ("NORTHERN", "Northern Region"),
        ("CENTRAL", "Central Region"),
        ("SOUTHERN", "Southern Region"),
    ]

    name = models.CharField(max_length=100, unique=True)
    region = models.CharField(max_length=20, choices=REGION_CHOICES)
    is_active = models.BooleanField(default=True)
    allows_manual_distance = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class TransportEmployeeProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transport_profile",
    )
    grade = models.ForeignKey(
        "TransportGrade",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employee_profiles",
    )
    base_destination = models.ForeignKey(
        "TransportDestination",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="based_employees",
    )
    assigned_vehicle = models.ForeignKey(
        "TransportVehicle",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_employee_profiles",
    )
    bank_name = models.CharField(max_length=150, blank=True, default="")
    bank_account_name = models.CharField(max_length=200, blank=True, default="")
    bank_account_number = models.CharField(max_length=100, blank=True, default="")
    bank_sort_code = models.CharField(max_length=100, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["user__first_name", "user__last_name", "user__username"]

    def __str__(self):
        full_name = (self.user.get_full_name() or "").strip()
        return full_name or self.user.username

class TransportDriver(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transport_driver_profile",
    )
    full_name = models.CharField(max_length=150, blank=True, default="")
    phone_number = models.CharField(max_length=50, blank=True, default="")
    license_number = models.CharField(max_length=100, blank=True, default="")
    base_destination = models.ForeignKey(
        "TransportDestination",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="drivers",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

class TransportVehicle(models.Model):
    VEHICLE_ASSIGNMENT_TYPE_CHOICES = [
        ("COMPANY_CAR", "Company Car"),
        ("POOL_CAR", "Pool Car"),
    ]

    FUEL_TYPE_CHOICES = [
        ("PETROL", "Petrol"),
        ("DIESEL", "Diesel"),
    ]

    registration_number = models.CharField(max_length=50, unique=True)
    make = models.CharField(max_length=100)
    model = models.CharField(max_length=100, blank=True, default="")
    fuel_type = models.CharField(max_length=20, choices=FUEL_TYPE_CHOICES)
    assignment_type = models.CharField(max_length=20, choices=VEHICLE_ASSIGNMENT_TYPE_CHOICES)
    base_destination = models.ForeignKey(
        "TransportDestination",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="based_vehicles",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_transport_vehicles",
    )
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["base_destination__name", "registration_number"]

    def __str__(self):
        base = self.base_destination.name if self.base_destination else "No Base"
        return f"{self.registration_number} - {self.make} {self.model} ({base})"

class TransportFuelSetting(models.Model):
    fuel_type = models.CharField(max_length=20, choices=TransportVehicle.FUEL_TYPE_CHOICES, unique=True)
    litres_per_km = models.DecimalField(max_digits=12, decimal_places=4)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["fuel_type"]

    def __str__(self):
        return f"{self.fuel_type} - {self.litres_per_km} L/km"

class TransportSetting(models.Model):
    key = models.CharField(max_length=100, unique=True)
    value = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return f"{self.key} = {self.value}"


class TransportRouteDistance(models.Model):
    from_destination = models.ForeignKey(
        "TransportDestination",
        on_delete=models.CASCADE,
        related_name="route_distances_from",
    )
    to_destination = models.ForeignKey(
        "TransportDestination",
        on_delete=models.CASCADE,
        related_name="route_distances_to",
    )
    distance_km = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["from_destination__name", "to_destination__name"]
        unique_together = [("from_destination", "to_destination")]

    def __str__(self):
        return f"{self.from_destination} -> {self.to_destination} ({self.distance_km} km)"
