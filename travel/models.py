from django.conf import settings
from django.db import models
from transport.models import TransportDestination

class TravelGradeAllowance(models.Model):
    grade = models.CharField(max_length=50, unique=True)
    commutation_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subsistence_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    out_of_pocket_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bnb_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.grade


class TravelRequest(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("AMENDMENTS_REQUESTED", "Amendments Requested"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("CANCELLED", "Cancelled"),
    ]

    TRAVEL_MODE_CHOICES = [
        ("COMPANY_CAR", "Company Car"),
        ("PRIVATE_CAR", "Private Car"),
        ("BUS", "Bus"),
        ("AIR", "Air"),
        ("OTHER", "Other"),
    ]

    ACCOMMODATION_CHOICES = [
        ("HOTEL", "Hotel"),
        ("MOTEL", "Motel"),
        ("LODGE", "Lodge"),
        ("REST_HOUSE", "Rest House"),
        ("COTTAGE", "Cottage"),
        ("OTHER", "Other"),
    ]

    memo = models.ForeignKey(
        "memo.Memo",
        null = True,
        blank = True,
        on_delete=models.PROTECT,
        related_name="travel_requests",
    )
    reference = models.CharField(max_length=50, unique=True)
    travel_number = models.PositiveIntegerField()
    team_leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="led_travel_requests",
    )
    team_leader_name = models.CharField(max_length=255, blank=True, default="")
    team_leader_grade = models.CharField(max_length=50, blank=True, default="")
    purpose_of_travel = models.TextField()
    estimated_transport_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    vehicles_required = models.PositiveIntegerField(default=0)
    drivers_required = models.PositiveIntegerField(default=0)
    company_car_users = models.PositiveIntegerField(default=0)
    pool_passengers = models.PositiveIntegerField(default=0)
    estimated_trip_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    estimated_local_running_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    estimated_total_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_commutation = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_subsistence = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_out_of_pocket = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_bnb = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_travel_requests",
    )
    current_holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_travel_requests",
    )
    endorser_group = models.CharField(max_length=100, blank=True, null=True)
    signature_name = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["reference"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return self.reference


class TravelTraveller(models.Model):
    
    # ---- Travel Logistics (per traveller) ----
    from transport.models import TransportDestination

    destination = models.ForeignKey(
        TransportDestination,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="travel_travellers",
    )
    use_custom_trip = models.BooleanField(default=False)
    custom_destination_name = models.CharField(max_length=255, blank=True, default="")
    custom_distance_km = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    custom_fuel_litres = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    departure_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)

    travel_mode = models.CharField(
        max_length=30,
        choices=[
            ("COMPANY_CAR", "Company Car"),
            ("PRIVATE_CAR", "Pool Car"),
            ("BUS", "Bus"),
            ("AIR", "Air"),
            ("OTHER", "Other"),
        ],
        default="COMPANY_CAR",
    )

    own_car_reg = models.CharField(max_length=50, blank=True, default="")

    accommodation = models.CharField(
        max_length=50,
        blank=True,
        default=""
    )

    placeholder_hotel = models.ForeignKey(
        "admin_assist.Hotel",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="travel_placeholder_lines",
    )

    travel_request = models.ForeignKey(
        TravelRequest,
        on_delete=models.CASCADE,
        related_name="travellers",
    )
    internal_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="travel_entries",
    )
    full_name = models.CharField(max_length=255)
    grade = models.CharField(max_length=50, blank=True, default="")
    t_and_t_category = models.CharField(max_length=100, blank=True, default="")

    external_allowance_type = models.CharField(
        max_length=30,
        choices=[
            ("ACCOMMODATION", "Accommodation"),
            ("T_AND_T", "T & T"),
        ],
        blank=True,
        default="",
    )
    allowance_type = models.CharField(
        max_length=30,
        choices=[
            ("COMMUTATION", "Commutation"),
            ("SUBSISTENCE", "Subsistence"),
            ("OUT_OF_POCKET", "Out of Pocket"),
            ("BNB", "B & B"),
        ],
        blank=True,
        default="",
    )
    commutation_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subsistence_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    out_of_pocket_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_commutation = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_subsistence = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_out_of_pocket = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cost_code = models.CharField(max_length=100, blank=True, default="")
    is_external = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.travel_request.reference} - {self.full_name}"


class TravelVehicleAssignment(models.Model):
    travel_request = models.ForeignKey(
        "TravelRequest",
        on_delete=models.CASCADE,
        related_name="vehicle_assignments",
    )
    vehicle_identifier = models.CharField(max_length=100)
    vehicle_type = models.CharField(max_length=50, blank=True, default="")
    is_pool_vehicle = models.BooleanField(default=True)

    assigned_driver_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="travel_vehicle_driver_assignments",
    )
    assigned_driver_name = models.CharField(max_length=255, blank=True, default="")

    trip_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    local_running_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.travel_request.reference} - {self.vehicle_identifier}"


class TravelTravellerVehicleAssignment(models.Model):
    travel_vehicle_assignment = models.ForeignKey(
        "TravelVehicleAssignment",
        on_delete=models.CASCADE,
        related_name="traveller_links",
    )
    traveller = models.ForeignKey(
        "TravelTraveller",
        on_delete=models.CASCADE,
        related_name="vehicle_links",
    )

    class Meta:
        ordering = ["id"]
        unique_together = [("travel_vehicle_assignment", "traveller")]

    def __str__(self):
        return f"{self.travel_vehicle_assignment} - {self.traveller.full_name}"



class TravelAction(models.Model):
    ACTION_CHOICES = [
        ("DRAFT_SAVE", "Draft Save"),
        ("SUBMIT", "Submit"),
        ("ENDORSE", "Endorse"),
        ("REDIRECT", "Redirect"),
        ("REQUEST_AMENDMENTS", "Request Amendments"),
        ("APPROVE", "Approve"),
        ("REJECT", "Reject"),
    ]

    travel_request = models.ForeignKey(
        "TravelRequest",
        on_delete=models.CASCADE,
        related_name="actions",
    )
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    action_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="travel_actions_done",
    )
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="travel_actions_from",
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="travel_actions_to",
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.travel_request.reference} - {self.action}"
