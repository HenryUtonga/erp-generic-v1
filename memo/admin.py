from django.contrib import admin

from .models import FilingIndex, Memo, MemoAction


@admin.register(FilingIndex)
class FilingIndexAdmin(admin.ModelAdmin):
    list_display = (
        "full_path",
        "title",
        "department_code",
        "level",
        "is_confidential",
        "is_active",
    )
    list_filter = ("department_code", "is_confidential", "is_active", "level")
    search_fields = ("full_path", "title", "department_code", "code_part")
    ordering = ("full_path",)


@admin.register(Memo)
class MemoAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "memo_type",
        "status",
        "creator",
        "current_holder",
        "is_confidential",
        "created_at",
    )
    list_filter = ("memo_type", "status", "is_confidential", "created_at")
    search_fields = ("reference", "subject", "body")
    ordering = ("-created_at",)


@admin.register(MemoAction)
class MemoActionAdmin(admin.ModelAdmin):
    list_display = ("memo", "action", "action_by", "from_user", "to_user", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("memo__reference", "comment")
    ordering = ("-created_at",)
