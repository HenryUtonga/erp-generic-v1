from django.conf import settings
from django.db import models


class FilingIndex(models.Model):
    organization_code = models.CharField(max_length=20, default="MERA")
    department_code = models.CharField(max_length=20)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    code_part = models.CharField(max_length=50)
    title = models.CharField(max_length=255)
    full_path = models.CharField(max_length=255, unique=True)
    level = models.PositiveIntegerField(default=1)
    is_confidential = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["full_path"]

    def __str__(self):
        return f"{self.full_path} - {self.title}"




class MemoType(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    target_module = models.CharField(max_length=50, blank=True, default="")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Memo(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("REDIRECTED", "Redirected"),
        ("AMENDMENTS_REQUESTED", "Amendments Requested"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("ARCHIVED", "Archived"),
    ]

    filing_index = models.ForeignKey(
        FilingIndex,
        on_delete=models.PROTECT,
        related_name="memos",
    )
    reference = models.CharField(max_length=255, unique=True)
    memo_number = models.PositiveIntegerField()
    memo_type = models.ForeignKey(
        "MemoType",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memos",
    )
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="DRAFT")

    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_memos",
    )
    current_holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_memos",
    )
    subject = models.CharField(max_length=255)
    requested_payment_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
    )

    estimated_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Used for procurement memos"
    )

    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memos_to_me",
    )
    through_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memos_through_me",
    )

    body = models.TextField()

    budget_code = models.CharField(max_length=255, blank=True)
    expense_group = models.CharField(max_length=100, blank=True, default="")
    expense_item = models.CharField(max_length=150, blank=True, default="")
    supporting_document_url = models.URLField(blank=True)

    signature_name = models.CharField(max_length=255, blank=True)

    is_confidential = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["reference"]),
            models.Index(fields=["memo_type"]),
        ]
        unique_together = [("filing_index", "memo_number")]

    def __str__(self):
        return self.reference


class MemoAction(models.Model):
    ACTION_CHOICES = [
        ("DRAFT_SAVE", "Draft Save"),
        ("SUBMIT", "Submit"),
        ("ENDORSE", "Endorse"),
        ("REDIRECT", "Redirect"),
        ("REQUEST_AMENDMENTS", "Request Amendments"),
        ("APPROVE", "Approve"),
        ("REJECT", "Reject"),
        ("ACKNOWLEDGE", "Acknowledge"),
    ]

    memo = models.ForeignKey(Memo, on_delete=models.CASCADE, related_name="actions")
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    action_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="memo_actions_done",
    )
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memo_actions_from",
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memo_actions_to",
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.memo.reference} - {self.action}"

class MemoBudgetAllocation(models.Model):
    memo = models.ForeignKey(
        "Memo",
        on_delete=models.CASCADE,
        related_name="budget_allocations",
    )
    budget_code = models.CharField(max_length=100)
    budget_name = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    sage_balance_checked = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.memo} - {self.budget_code} - {self.amount}"

class MemoBudgetRequest(models.Model):
    REQUEST_STATUS = [
        ("NONE", "None"),
        ("REQUESTED", "Requested"),
        ("ENDORSED", "Endorsed"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    memo = models.OneToOneField(
        "Memo",
        on_delete=models.CASCADE,
        related_name="budget_request_record",
    )
    status = models.CharField(max_length=20, choices=REQUEST_STATUS, default="NONE")
    request_title = models.CharField(max_length=255, blank=True, default="")
    request_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.memo} - {self.status}"

class MemoSupportingDocument(models.Model):
    memo = models.ForeignKey(
        "Memo",
        on_delete=models.CASCADE,
        related_name="documents"
    )

    title = models.CharField(max_length=500, blank=True)
    url = models.URLField()
    handle = models.CharField(max_length=255, blank=True)

    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.memo.reference} - {self.title or self.url}"
