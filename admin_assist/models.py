from django.db import models
from django.conf import settings

class District(models.Model):
    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Hotel(models.Model):
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    district = models.ForeignKey(
        District,
        on_delete=models.PROTECT,
        related_name="hotels",
        null=True,
        blank=True,
    )
    price_per_night = models.DecimalField(max_digits=12, decimal_places=2)
    bank_name = models.CharField(max_length=150, blank=True, default="")
    bank_account_name = models.CharField(max_length=200, blank=True, default="")
    bank_account_number = models.CharField(max_length=100, blank=True, default="")
    bank_sort_code = models.CharField(max_length=100, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["location", "name"]
        unique_together = ("name", "location")

    def __str__(self):
        return f"{self.name} - {self.location}"

class HotelGrade(models.Model):
    hotel = models.ForeignKey(
        Hotel,
        on_delete=models.CASCADE,
        related_name="grade_rules",
    )
    grade = models.CharField(max_length=50)
    authorized_level = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["grade", "hotel__location", "hotel__name"]
        unique_together = ("hotel", "grade")

    def __str__(self):
        return f"{self.grade} - {self.hotel.name}"

class EmployeeHotelPreference(models.Model):
    CITY_CHOICES = [
        ("BLANTYRE", "Blantyre"),
        ("LILONGWE", "Lilongwe"),
        ("MZUZU", "Mzuzu"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hotel_preferences",
    )

    city = models.CharField(max_length=20, choices=CITY_CHOICES)

    preferred_hotel_1 = models.ForeignKey(
        Hotel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    preferred_hotel_2 = models.ForeignKey(
        Hotel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    preferred_hotel_3 = models.ForeignKey(
        Hotel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        unique_together = ("user", "city")
        ordering = ["user__username", "city"]

    def __str__(self):
        return f"{self.user} - {self.city}"


class AdminHotelBooking(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("BOOKED", "Booked"),
        ("UNAVAILABLE", "Unavailable"),
        ("REPLACED", "Replaced"),
        ("CANCELLED", "Cancelled"),
    ]

    travel_request = models.ForeignKey(
        "travel.TravelRequest",
        on_delete=models.CASCADE,
        related_name="admin_hotel_bookings",
    )

    traveller = models.ForeignKey(
        "travel.TravelTraveller",
        on_delete=models.CASCADE,
        related_name="admin_hotel_bookings",
    )

    placeholder_hotel = models.ForeignKey(
        Hotel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    booked_hotel = models.ForeignKey(
        Hotel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booked_travel_lines",
    )

    price_per_night = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    number_of_nights = models.PositiveIntegerField(default=0)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    booking_comment = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="admin_hotel_bookings_done",
    )

    booked_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["travel_request_id", "traveller_id", "id"]
        unique_together = [("travel_request", "traveller")]

    def __str__(self):
        return f"{self.travel_request.reference} - {self.traveller.full_name}"

class AdminConferenceCost(models.Model):
    STATUS_CHOICES = [
        ("PENDING_ESTIMATE", "Pending Estimate"),
        ("AWAITING_ACTUAL", "Awaiting Actual"),
        ("FINALIZED", "Finalized"),
        ("CANCELLED", "Cancelled"),
    ]

    travel_request = models.OneToOneField(
        "travel.TravelRequest",
        on_delete=models.CASCADE,
        related_name="admin_conference_cost",
    )

    estimated_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    actual_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    estimate_comment = models.TextField(blank=True, default="")
    actual_comment = models.TextField(blank=True, default="")

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="PENDING_ESTIMATE")

    estimated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="conference_cost_estimates_done",
    )
    estimated_at = models.DateTimeField(null=True, blank=True)

    actualized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="conference_cost_actuals_done",
    )
    actualized_at = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Conference Cost - {self.travel_request.reference}"

# ============================
# ATTENDANCE REGISTER
# ============================

class AttendanceRegister(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("OPEN", "Open"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    ]

    travel_request = models.ForeignKey(
        "travel.TravelRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_registers",
    )

    title = models.CharField(max_length=255)
    meeting_date = models.DateField()
    venue = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="attendance_registers_created",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        if self.travel_request:
            return f"{self.title} - {self.meeting_date} - {self.travel_request.reference}"
        return f"{self.title} - {self.meeting_date}"

class AttendanceRegisterLine(models.Model):
    register = models.ForeignKey(
        AttendanceRegister,
        on_delete=models.CASCADE,
        related_name="lines",
    )

    travel_traveller = models.ForeignKey(
        "travel.TravelTraveller",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_lines",
    )

    internal_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="attendance_lines",
    )

    full_name = models.CharField(max_length=255)
    organisation = models.CharField(max_length=255, blank=True, default="")
    position = models.CharField(max_length=255, blank=True, default="")
    email = models.CharField(max_length=255, blank=True, default="")
    grade = models.CharField(max_length=50, blank=True, default="")

    is_external = models.BooleanField(default=False)

    attendance_date = models.DateField(null=True, blank=True)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    attended = models.BooleanField(default=False)

    password_confirmed = models.BooleanField(default=False)
    password_confirmed_at = models.DateTimeField(null=True, blank=True)

    external_signature = models.ImageField(
        upload_to="attendance/signatures/",
        null=True,
        blank=True,
    )

    external_id_image = models.ImageField(
        upload_to="attendance/ids/",
        null=True,
        blank=True,
    )

    marked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.full_name} - {self.register}"

class ExternalAttendeeProfile(models.Model):
    full_name = models.CharField(max_length=255)
    email = models.CharField(max_length=255, blank=True, default="")
    organisation = models.CharField(max_length=255, blank=True, default="")
    position = models.CharField(max_length=255, blank=True, default="")

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["full_name", "email"]

    def __str__(self):
        if self.email:
            return f"{self.full_name} ({self.email})"
        return self.full_name
