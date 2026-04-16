from pathlib import Path

path = Path("/opt/workflow/django/travel/models.py")
text = path.read_text()

old = '''    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]
'''

new = '''    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SUBMITTED", "Submitted"),
        ("ENDORSED", "Endorsed"),
        ("AMENDMENTS_REQUESTED", "Amendments Requested"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("CANCELLED", "Cancelled"),
    ]
'''

if old not in text:
    raise SystemExit("Travel STATUS_CHOICES block not found.")

text = text.replace(old, new, 1)
path.write_text(text)

print(f"Patched: {path}")
