from django.db import models
from django.conf import settings


class ProcurementBatch(models.Model):
    STATUS_CHOICES = [
        ("OPEN", "Open"),
        ("PROCESSED", "Processed"),
    ]

    reference = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN")

    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="procurement_batches_created"
    )

    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="procurement_batches_processed"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.reference


class ProcurementBatchItem(models.Model):
    batch = models.ForeignKey(
        ProcurementBatch,
        on_delete=models.CASCADE,
        related_name="items"
    )

    hotel_name = models.CharField(max_length=255)
    number_of_people = models.IntegerField(default=0)
    total_nights = models.IntegerField(default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    travel_references = models.TextField(blank=True)
    source_booking_ids = models.TextField(blank=True)

    def __str__(self):
        return f"{self.hotel_name} - {self.total_amount}"
