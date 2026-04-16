from pathlib import Path

target = Path("/opt/workflow/django/travel/models.py")

content = '''from django.conf import settings
from django.db import models


class TravelGradeAllowance(models.Model):
    grade = models.CharField(max_length=50, unique=True)
    commutation_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subsistence_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    out_of_pocket_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["grade"]

    def __str__(self):
        return self.grade


class TravelRequest(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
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
        on_delete=models.PROTECT,
        related_name="travel_requests",
    )
    reference = models.CharField(max_length=50, unique=True)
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
    travel_mode = models.CharField(max_length=30, choices=TRAVEL_MODE_CHOICES, default="COMPANY_CAR")
    own_car_reg = models.CharField(max_length=50, blank=True, default="")
    departure_date = models.DateField()
    return_date = models.DateField()
    number_of_nights = models.PositiveIntegerField(default=0)
    accommodation_type = models.CharField(max_length=30, choices=ACCOMMODATION_CHOICES, default="HOTEL")
    destination = models.CharField(max_length=255, blank=True, default="")
    estimated_transport_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_commutation = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_subsistence = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_out_of_pocket = models.DecimalField(max_digits=14, decimal_places=2, default=0)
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
    number_of_nights = models.PositiveIntegerField(default=0)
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
'''

target.write_text(content)
print(f"Wrote: {target}")
