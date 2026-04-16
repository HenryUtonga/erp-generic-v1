import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from budget.models import BudgetYear, OrgUnit, UnitBudget


budget_year = BudgetYear.objects.get(name="2026/2027")

created = 0
updated = 0

for org_unit in OrgUnit.objects.filter(is_active=True, is_budget_holder=True).order_by("name"):
    obj, was_created = UnitBudget.objects.update_or_create(
        budget_year=budget_year,
        org_unit=org_unit,
        defaults={
            "strategic_goal": org_unit.strategic_goal,
            "total_budget": 0,
            "notes": "",
        },
    )
    if was_created:
        created += 1
        print(f"CREATED: {org_unit.name}")
    else:
        updated += 1
        print(f"UPDATED: {org_unit.name}")

print()
print(f"Done. Created={created}, Updated={updated}")
