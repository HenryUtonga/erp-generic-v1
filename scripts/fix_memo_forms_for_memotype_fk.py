from pathlib import Path

target = Path("/opt/workflow/django/memo/forms.py")
text = target.read_text()

if 'from .models import FilingIndex, Memo, MemoType' not in text:
    text = text.replace(
        'from .models import FilingIndex, Memo',
        'from .models import FilingIndex, Memo, MemoType',
    )

old_init_marker = '        self.fields["expense_group"].widget.choices = group_choices\n\n'
new_init_marker = '''        self.fields["expense_group"].widget.choices = group_choices

        self.fields["memo_type"].queryset = MemoType.objects.filter(is_active=True).order_by("sort_order", "name")
        self.fields["memo_type"].empty_label = "Select memo type"

'''

if old_init_marker not in text:
    print("Expected init block not found. No changes made.")
    raise SystemExit(1)

text = text.replace(old_init_marker, new_init_marker, 1)

old_clean = '''    def clean(self):
        cleaned = super().clean()
        memo_type = cleaned.get("memo_type")
        budget_code = (cleaned.get("budget_code") or "").strip()

        if memo_type in ["TRAVEL", "PROCUREMENT"] and not budget_code:
            self.add_error(
                "budget_code",
                "Budget line is required for travel and procurement memos.",
            )

        return cleaned
'''

new_clean = '''    def clean(self):
        cleaned = super().clean()
        memo_type = cleaned.get("memo_type")
        budget_code = (cleaned.get("budget_code") or "").strip()

        memo_type_code = ""
        if memo_type:
            memo_type_code = getattr(memo_type, "code", "") or ""

        if memo_type_code in ["TRAVEL_REQUEST", "PROCUREMENT_REQUEST"] and not budget_code:
            self.add_error(
                "budget_code",
                "Budget line is required for travel and procurement memos.",
            )

        return cleaned
'''

if old_clean not in text:
    print("Expected clean() block not found. No changes made.")
    raise SystemExit(1)

text = text.replace(old_clean, new_clean, 1)

target.write_text(text)
print(f"Patched: {target}")
