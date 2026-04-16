from django.contrib import admin
from .models import LoanType, LoanApplication, LoanAction


@admin.register(LoanType)
class LoanTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "interest_rate",
        "max_salary_multiplier",
        "max_months",
        "is_interest_free",
        "requires_committee",
        "requires_ceo_approval",
        "allow_multiple",
    )
    search_fields = ("name", "code")


@admin.register(LoanApplication)
class LoanApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "applicant",
        "loan_type",
        "requested_amount",
        "approved_amount",
        "repayment_months",
        "status",
        "current_holder",
        "created_at",
    )
    list_filter = ("status", "loan_type")
    search_fields = ("applicant__username", "applicant__first_name", "applicant__last_name")


@admin.register(LoanAction)
class LoanActionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "loan_application",
        "action",
        "action_by",
        "created_at",
    )
    list_filter = ("action",)
    search_fields = ("loan_application__id", "action_by__username")
