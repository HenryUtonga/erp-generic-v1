from pathlib import Path

path = Path("/opt/workflow/django/travel/admin.py")

content = '''from django.contrib import admin

from .models import TravelAction, TravelGradeAllowance, TravelRequest, TravelTraveller


@admin.register(TravelGradeAllowance)
class TravelGradeAllowanceAdmin(admin.ModelAdmin):
    list_display = ("grade", "commutation_rate", "subsistence_rate", "out_of_pocket_rate", "is_active")
    list_filter = ("is_active",)
    search_fields = ("grade",)


@admin.register(TravelRequest)
class TravelRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "memo", "creator", "status", "current_holder", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("reference", "purpose_of_travel", "creator__username", "creator__first_name", "creator__last_name")
    autocomplete_fields = ("memo", "creator", "current_holder", "team_leader")


@admin.register(TravelTraveller)
class TravelTravellerAdmin(admin.ModelAdmin):
    list_display = (
        "travel_request",
        "full_name",
        "destination",
        "departure_date",
        "return_date",
        "travel_mode",
        "accommodation",
        "cost_code",
        "is_external",
    )
    list_filter = ("is_external", "travel_mode", "departure_date", "return_date")
    search_fields = ("full_name", "destination", "cost_code", "travel_request__reference")
    autocomplete_fields = ("travel_request", "internal_user")


@admin.register(TravelAction)
class TravelActionAdmin(admin.ModelAdmin):
    list_display = ("travel_request", "action", "action_by", "from_user", "to_user", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("travel_request__reference", "comment", "action_by__username")
    autocomplete_fields = ("travel_request", "action_by", "from_user", "to_user")
'''

path.write_text(content)
print(f"Patched: {path}")
