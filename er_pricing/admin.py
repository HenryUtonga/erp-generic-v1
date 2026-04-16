from django.contrib import admin
from .models import ExcelFormula


@admin.register(ExcelFormula)
class ExcelFormulaAdmin(admin.ModelAdmin):
    list_display = (
        'sheet_name',
        'cell',
        'row_label',
        'excel_column',
        'created_at',
    )
    list_filter = ('sheet_name',)
    search_fields = ('cell', 'row_label', 'formula')
    ordering = ('sheet_name', 'cell')
