from django.db import models
from django.conf import settings
from django.contrib.auth.models import Group

class StoreCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Store categories"

    def __str__(self):
        return self.name

# =========================
# INVENTORY MODEL
# =========================
class StoreItem(models.Model):
    name = models.CharField(max_length=255)
    category = models.ForeignKey(
        StoreCategory,
        on_delete=models.PROTECT,
        related_name="items",
        null=True,
        blank=True,
    )
    quantity_available = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.quantity_available})"


# =========================
# STORE REQUEST (WORKFLOW)
# =========================
class StoreRequest(models.Model):

    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("APPROVED", "Approved"),
        ("READY_FOR_PICKUP", "Ready for Pickup"),
        ("COLLECTED", "Collected"),
        ("REJECTED", "Rejected"),
        ("CANCELLED", "Cancelled"),
    ]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="store_requests"
    )

    item = models.ForeignKey(
        StoreItem,
        on_delete=models.PROTECT,
        related_name="requests"
    )

    quantity_requested = models.PositiveIntegerField()
    approved_quantity = models.PositiveIntegerField(default=0)

    purpose = models.TextField(blank=True)

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="DRAFT"
    )

    # =========================
    # WORKFLOW ENGINE FIELDS
    # =========================
    current_holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="store_current_holder"
    )

    current_group = models.ForeignKey(
        Group,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="store_current_group"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.requester} - {self.item} - {self.status}"


# =========================
# AUDIT TRAIL
# =========================
class StoreAction(models.Model):

    ACTION_CHOICES = [
        ("REQUESTED", "Requested"),
        ("ENDORSED", "Endorsed"),
        ("APPROVED", "Approved"),
        ("READY", "Ready for Pickup"),
        ("COLLECTED", "Collected"),
        ("REJECTED", "Rejected"),
        ("CANCELLED", "Cancelled"),
    ]

    store_request = models.ForeignKey(
        StoreRequest,
        on_delete=models.CASCADE,
        related_name="actions"
    )

    action = models.CharField(max_length=30, choices=ACTION_CHOICES)

    action_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="store_actions_done"
    )

    comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.store_request_id} - {self.action}"


class StoreRestockRequest(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("APPROVED_FINANCE", "Approved (Finance)"),
        ("FUNDED", "Funded"),
        ("COMPLETED", "Completed"),
        ("REJECTED", "Rejected"),
    ]

    reference = models.CharField(max_length=50, unique=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="restock_created"
    )

    current_holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="restock_current_holder"
    )

    current_group = models.ForeignKey(
        "auth.Group",
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="DRAFT")

    quotation = models.FileField(upload_to="restock_quotations/", null=True, blank=True)
    requested_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    quotation = models.FileField(upload_to="restock_quotations/", null=True, blank=True)
    requested_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    supplier = models.ForeignKey(
        "accounts.AccountsSupplier",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="store_restock_requests",
    )

    actual_comment = models.TextField(blank=True, default="")

    actual_comment = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.reference


class StoreRestockItem(models.Model):
    restock = models.ForeignKey(
        StoreRestockRequest,
        on_delete=models.CASCADE,
        related_name="items"
    )

    item = models.ForeignKey(StoreItem, on_delete=models.CASCADE)

    requested_quantity = models.IntegerField(default=0)
    approved_quantity = models.IntegerField(default=0)
    actual_quantity = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.item.name} - {self.restock.reference}"

class StoreRestockAttachment(models.Model):
    restock = models.ForeignKey(
        StoreRestockRequest,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(upload_to="restock_quotations/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.restock.reference} - attachment {self.id}"

class StoreRestockDocument(models.Model):
    restock = models.ForeignKey(
        "StoreRestockRequest",
        on_delete=models.CASCADE,
        related_name="documents",
    )

    title = models.CharField(max_length=500, blank=True)
    url = models.URLField()
    handle = models.CharField(max_length=255, blank=True)

    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.restock.reference} - {self.title or self.url}"
