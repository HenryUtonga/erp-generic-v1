from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class StrategicGoal(TimeStampedModel):
    code = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code", "title"]

    def __str__(self):
        return f"{self.code} - {self.title}"


class StrategicObjective(TimeStampedModel):
    strategic_goal = models.ForeignKey(
        StrategicGoal,
        on_delete=models.PROTECT,
        related_name="objectives",
    )
    code = models.CharField(max_length=30, blank=True, default="")
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["strategic_goal__code", "title"]
        unique_together = [("strategic_goal", "title")]

    def __str__(self):
        return f"{self.strategic_goal.code} - {self.title}"


class OrgUnit(TimeStampedModel):
    UNIT_TYPES = [
        ("BOARD", "Board"),
        ("DIRECTORATE", "Directorate"),
        ("DIVISION", "Division"),
        ("SECTION", "Section"),
        ("REGIONAL_OFFICE", "Regional Office"),
        ("COMMITTEE", "Committee"),
        ("FORUM", "Forum"),
        ("OFFICE", "Office"),
        ("OTHER", "Other"),
    ]

    name = models.CharField(max_length=255, unique=True)
    code = models.CharField(max_length=50, blank=True, default="")
    unit_type = models.CharField(max_length=30, choices=UNIT_TYPES, default="DIVISION")
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )
    strategic_goal = models.ForeignKey(
        StrategicGoal,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="org_units",
    )
    is_budget_holder = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class BudgetYear(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date", "-id"]

    def __str__(self):
        return self.name


class BudgetCategory(TimeStampedModel):
    CATEGORY_TYPES = [
        ("TRAVEL", "Travel"),
        ("ALLOWANCE", "Allowance"),
        ("ACCOMMODATION", "Accommodation"),
        ("MEETING", "Meeting / Conference"),
        ("TRAINING", "Training"),
        ("CONSULTANCY", "Consultancy / Professional"),
        ("SUBSCRIPTION", "Subscription / Membership"),
        ("ICT", "ICT"),
        ("UTILITY", "Utilities"),
        ("MAINTENANCE", "Maintenance"),
        ("FUEL", "Fuel / Transport"),
        ("MEDIA", "Media / Publicity"),
        ("PRINTING", "Printing / IEC"),
        ("WELFARE", "Welfare"),
        ("INSURANCE", "Insurance"),
        ("CAPEX", "Capital Expenditure"),
        ("GOVERNANCE", "Governance"),
        ("OTHER", "Other"),
    ]

    name = models.CharField(max_length=255, unique=True)
    code = models.CharField(max_length=50, blank=True, default="")
    category_type = models.CharField(max_length=30, choices=CATEGORY_TYPES, default="OTHER")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Budget category"
        verbose_name_plural = "Budget categories"

    def __str__(self):
        return self.name


