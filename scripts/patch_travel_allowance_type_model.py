from pathlib import Path

path = Path("/opt/workflow/django/travel/models.py")
text = path.read_text()

marker = '    t_and_t_category = models.CharField(max_length=100, blank=True, default="")\n'

addition = '''    allowance_type = models.CharField(
        max_length=30,
        choices=[
            ("COMMUTATION", "Commutation"),
            ("SUBSISTENCE", "Subsistence"),
            ("OUT_OF_POCKET", "Out of Pocket"),
        ],
        blank=True,
        default="",
    )
'''

if "allowance_type = models.CharField(" in text:
    raise SystemExit("allowance_type already exists.")

if marker not in text:
    raise SystemExit("Could not find t_and_t_category field marker.")

text = text.replace(marker, marker + addition, 1)
path.write_text(text)

print(f"Patched: {path}")
