from django.db import models


class LoanType(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, unique=True)

    # Financial rules
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # e.g. 10.00 for 10%
    max_salary_multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=1)  # e.g. 12 = 12x salary
    max_months = models.IntegerField()

    # Behaviour flags
    is_interest_free = models.BooleanField(default=False)
    requires_committee = models.BooleanField(default=True)
    requires_ceo_approval = models.BooleanField(default=True)

    # Constraints
    allow_multiple = models.BooleanField(default=False)  # False = cannot have same loan twice
    min_salary_required = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    def __str__(self):
        return self.name
from django.conf import settings
from django.contrib.auth.models import Group
from memo.models import FilingIndex


class LoanApplication(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("UNDER_REVIEW", "Under Review"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("PROCESSED", "Processed"),
        ("CANCELLED", "Cancelled"),
    ]

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="loan_applications"
    )

    loan_type = models.ForeignKey(
        LoanType,
        on_delete=models.PROTECT
    )

    # =========================
    # Applicant snapshot fields (from MIS / Sage HR)
    # =========================

    applicant_full_name = models.CharField(max_length=255, blank=True)
    position = models.CharField(max_length=255, blank=True)
    first_appointment_date = models.DateField(null=True, blank=True)
    terms_of_appointment = models.CharField(max_length=100, blank=True)
    age = models.IntegerField(null=True, blank=True)

    # =========================
    # Financial fields (from Sage)
    # =========================

    present_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    # =========================
    # Loan details (user input)
    # =========================

    purpose = models.TextField(blank=True)

    # Financials
    requested_amount = models.DecimalField(max_digits=14, decimal_places=2)
    approved_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    repayment_months = models.IntegerField()

    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    monthly_repayment = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    # Snapshot from Sage (important for audit)
    gross_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    filing_index = models.ForeignKey(
        FilingIndex,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="loan_applications",
    )
    reference = models.CharField(max_length=255, unique=True, null=True, blank=True)
    loan_number = models.PositiveIntegerField(null=True, blank=True)

    # Workflow
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")

    current_holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="loan_current_holder"
    )

    current_group = models.ForeignKey(
        Group,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="loan_current_group"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Compliance
    consent_accepted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["reference"]),
        ]
        unique_together = [("filing_index", "loan_number")]

    def __str__(self):
        return self.reference or f"{self.applicant} - {self.loan_type} - {self.status}"
class LoanAction(models.Model):
    ACTION_CHOICES = [
        ("SUBMIT", "Submit"),
        ("ENDORSE", "Endorse"),
        ("CHAIR_APPROVE", "Chair Approve"),
        ("CEO_APPROVE", "CEO Approve"),
        ("ACCOUNTS_PROCESS", "Accounts Process"),
        ("REJECT", "Reject"),
        ("RETURN", "Return"),
        ("CANCEL", "Cancel"),
    ]

    loan_application = models.ForeignKey(
        LoanApplication,
        on_delete=models.CASCADE,
        related_name="actions"
    )

    action = models.CharField(max_length=30, choices=ACTION_CHOICES)

    action_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="loan_actions_done"
    )

    comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.loan_application_id} - {self.action}"
