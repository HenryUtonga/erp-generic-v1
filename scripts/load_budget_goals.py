import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from budget.models import StrategicGoal


GOALS = [
    {
        "code": "GOAL1",
        "title": "Positive Contribution to an Energy Secure Nation",
        "description": "",
    },
    {
        "code": "GOAL2",
        "title": "Financial Sustainability",
        "description": "",
    },
    {
        "code": "GOAL3",
        "title": "Efficient and Effective Service Delivery",
        "description": "",
    },
    {
        "code": "GOAL4",
        "title": "Public Trust",
        "description": "",
    },
]

created = 0
updated = 0

for item in GOALS:
    obj, was_created = StrategicGoal.objects.update_or_create(
        code=item["code"],
        defaults={
            "title": item["title"],
            "description": item["description"],
        },
    )

    if was_created:
        created += 1
        print(f"CREATED: {obj.code} - {obj.title}")
    else:
        updated += 1
        print(f"UPDATED: {obj.code} - {obj.title}")

print()
print(f"Done. Created={created}, Updated={updated}, Total={len(GOALS)}")
