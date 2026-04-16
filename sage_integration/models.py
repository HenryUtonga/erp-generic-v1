from django.db import models


class SageExpenseMap(models.Model):
    """
    Friendly front-end mapping for users.

    Users should not choose raw Sage codes directly.
    They choose a department + simple category + simple item,
    and the system maps that selection to the correct Sage account.
    """

    department_code = models.CharField(max_length=20)
    expense_group = models.CharField(max_length=100)
    expense_item = models.CharField(max_length=150)

    sage_account_link = models.IntegerField()
    sage_budget_code = models.CharField(max_length=100)
    sage_budget_name = models.CharField(max_length=255)

    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [
            "department_code",
            "expense_group",
            "sort_order",
            "expense_item",
        ]
        unique_together = [
            ("department_code", "expense_group", "expense_item"),
        ]
        indexes = [
            models.Index(fields=["department_code", "expense_group"]),
            models.Index(fields=["department_code", "is_active"]),
            models.Index(fields=["sage_account_link"]),
        ]

    def __str__(self):
        return (
            f"{self.department_code} | "
            f"{self.expense_group} | "
            f"{self.expense_item} -> "
            f"{self.sage_budget_code} - {self.sage_budget_name}"
        )
