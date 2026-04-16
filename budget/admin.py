from django.contrib import admin
from .models import (
    StrategicGoal,
    StrategicObjective,
    OrgUnit,
    BudgetYear,
    BudgetCategory,
)


@admin.register(StrategicGoal)
class StrategicGoalAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("code", "title")
    ordering = ("code", "title")


@admin.register(StrategicObjective)
class StrategicObjectiveAdmin(admin.ModelAdmin):
    list_display = ("title", "strategic_goal", "code", "is_active")
    list_filter = ("strategic_goal", "is_active")
    search_fields = ("title", "code", "strategic_goal__title")
    ordering = ("strategic_goal", "title")


@admin.register(OrgUnit)
class OrgUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "unit_type", "parent", "strategic_goal", "is_budget_holder", "is_active")
    list_filter = ("unit_type", "is_active", "is_budget_holder", "strategic_goal")
    search_fields = ("name", "code")
    ordering = ("name",)


@admin.register(BudgetYear)
class BudgetYearAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date", "is_active", "is_locked")
    list_filter = ("is_active", "is_locked")
    search_fields = ("name",)
    ordering = ("-start_date", "-id")


@admin.register(BudgetCategory)
class BudgetCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category_type", "is_active")
    list_filter = ("category_type", "is_active")
    search_fields = ("name", "code")
    ordering = ("name",)
