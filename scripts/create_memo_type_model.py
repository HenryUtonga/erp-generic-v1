from pathlib import Path

target = Path("/opt/workflow/django/memo/models.py")
text = target.read_text()

if "class MemoType(models.Model):" in text:
    print("MemoType model already exists. No changes made.")
    raise SystemExit(0)

insert_block = '''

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
'''

old = '''class Memo(models.Model):
    MEMO_TYPE_CHOICES = [
        ("GENERAL", "General"),
        ("TRAVEL", "Travel"),
        ("PROCUREMENT", "Procurement"),
        ("INTERNAL", "Internal"),
    ]

    STATUS_CHOICES = [
'''

new = '''class Memo(models.Model):
    STATUS_CHOICES = [
'''

if old not in text:
    print("Expected Memo MEMO_TYPE_CHOICES block not found. No changes made.")
    raise SystemExit(1)

text = text.replace(old, new, 1)
text = text.replace("class Memo(models.Model):", insert_block + "\n\nclass Memo(models.Model):", 1)

old_field = '    memo_type = models.CharField(max_length=20, choices=MEMO_TYPE_CHOICES, default="GENERAL")'
new_field = '''    memo_type = models.ForeignKey(
        "MemoType",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memos",
    )'''

if old_field not in text:
    print("Expected memo_type field not found. No changes made.")
    raise SystemExit(1)

text = text.replace(old_field, new_field, 1)

target.write_text(text)
print(f"Patched: {target}")
