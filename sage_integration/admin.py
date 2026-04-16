from django.contrib import admin

from .models import SageExpenseMap


@admin.register(SageExpenseMap)
class SageExpenseMapAdmin(admin.ModelAdmin):
    list_display = (
        "department_code",
        "expense_group",
        "expense_item",
        "sage_budget_code",
        "sage_budget_name",
        "sage_account_link",
        "is_active",
        "sort_order",
    )
    list_filter = (
        "department_code",
        "expense_group",
        "is_active",
    )
    search_fields = (
        "department_code",
        "expense_group",
        "expense_item",
        "sage_budget_code",
        "sage_budget_name",
    )
    ordering = (
        "department_code",
        "expense_group",
        "sort_order",
        "expense_item",
    )
