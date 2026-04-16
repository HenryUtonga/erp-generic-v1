from django.db import models
from django.conf import settings


class AccountsBatch(models.Model):
    STATUS_CHOICES = [
        ("OPEN", "Open"),
        ("PROCESSED", "Processed"),
    ]

    reference = models.CharField(max_length=50, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="accounts_processed_batches")
    processed_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN")

    total_allowances = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_hotel_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_transport_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    def __str__(self):
        return self.reference


class AccountsBatchItem(models.Model):
    batch = models.ForeignKey(AccountsBatch, on_delete=models.CASCADE, related_name="items")
    travel_request = models.ForeignKey("travel.TravelRequest", on_delete=models.CASCADE)
    internal_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accounts_batch_items",
    )
    traveller_name = models.CharField(max_length=255)
    grade = models.CharField(max_length=100, blank=True)
    allowance_type = models.CharField(max_length=100, blank=True)

    destination = models.CharField(max_length=255, blank=True)
    purpose = models.TextField(blank=True)

    total_allowance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_hotel_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.traveller_name} - {self.travel_request}"

class AccountsPaymentRequest(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("SPLIT_READY", "Split Ready"),
        ("BATCHED", "Batched"),
    ]

    memo = models.OneToOneField(
        "memo.Memo",
        on_delete=models.CASCADE,
        related_name="accounts_payment_request",
    )

    requested_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.memo.reference} - {self.requested_amount}"


class AccountsPaymentLine(models.Model):
    payment_request = models.ForeignKey(
        AccountsPaymentRequest,
        on_delete=models.CASCADE,
        related_name="lines",
    )

    beneficiary_name = models.CharField(max_length=255)
    description = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    bank_name = models.CharField(max_length=150, blank=True, default="")
    account_name = models.CharField(max_length=200, blank=True, default="")
    account_number = models.CharField(max_length=100, blank=True, default="")
    sort_code = models.CharField(max_length=100, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.payment_request.memo.reference} - {self.beneficiary_name} - {self.amount}"

class AccountsSupplier(models.Model):
    name = models.CharField(max_length=255, unique=True)
    bank_name = models.CharField(max_length=150, blank=True, default="")
    account_name = models.CharField(max_length=200, blank=True, default="")
    account_number = models.CharField(max_length=100, blank=True, default="")
    sort_code = models.CharField(max_length=100, blank=True, default="")
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

class AccountsPreparedPaymentLine(models.Model):
    SOURCE_TYPE_CHOICES = [
        ("TRAVEL_ALLOWANCE", "Travel Allowance"),
        ("HOTEL_PAYMENT", "Hotel Payment"),
        ("PAYMENT_REQUEST", "Payment Request"),
        ("LOAN_PAYMENT", "Loan Payment"),
        ("RESTOCK_PAYMENT", "Restock Payment"),
    ]

    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("READY", "Ready"),
        ("BATCHED", "Batched"),
    ]

    source_type = models.CharField(max_length=30, choices=SOURCE_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")

    batch = models.ForeignKey(
        "AccountsBatch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="prepared_payment_lines",
    )

    travel_batch_item = models.ForeignKey(
        "AccountsBatchItem",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="prepared_payment_lines",
    )

    payment_request = models.ForeignKey(
        "AccountsPaymentRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="prepared_payment_lines",
    )

    loan = models.ForeignKey(
        "loan.LoanApplication",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="prepared_payment_lines",
    )

    restock_request = models.ForeignKey(
        "stores.StoreRestockRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="prepared_payment_lines",
    )

    beneficiary_name = models.CharField(max_length=255)
    description = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    bank_name = models.CharField(max_length=150, blank=True, default="")
    account_name = models.CharField(max_length=200, blank=True, default="")
    account_number = models.CharField(max_length=100, blank=True, default="")
    sort_code = models.CharField(max_length=100, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.source_type} - {self.beneficiary_name} - {self.amount}"

class AccountsAttendanceReview(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("REVIEWED", "Reviewed"),
    ]

    attendance_register = models.OneToOneField(
        "admin_assist.AttendanceRegister",
        on_delete=models.CASCADE,
        related_name="accounts_review",
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="attendance_reviews",
    )

    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.attendance_register} - {self.status}"
