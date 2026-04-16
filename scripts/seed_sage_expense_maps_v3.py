#!/usr/bin/env python3

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from sage_integration.models import SageExpenseMap


def upsert(dept, group, item, account_link, code, name):
    obj, created = SageExpenseMap.objects.update_or_create(
        sage_account_link=account_link,
        defaults={
            "department_code": dept,
            "expense_group": group,
            "expense_item": item,
            "sage_budget_code": code,
            "sage_budget_name": name,
            "is_active": True,
        },
    )
    print(("CREATED" if created else "UPDATED") + f": {dept} | {group} | {item}")


def seed():

    # Management
    upsert("ADMIN", "Professional Services", "Compliance Monitoring (Management)", 1359, ">007", "Compliance, Monotoring & Enforcement- Mgt")
    upsert("ADMIN", "Engagement", "Knowledge Sharing (Management)", 1413, ">007", "Knowledge & Information Sharing- Mgt")
    upsert("ADMIN", "Subscriptions", "Memberships (Management)", 346, ">007", "Membership & Subcriptions - Mgt")
    upsert("ADMIN", "Engagement", "Parliamentary Activities", 1567, ">007", "Parlimentary activities")

    # Finance
    upsert("FIN", "Staff Welfare", "Staff Welfare Costs", 167, ">008", "Staff Welfare Costs - Finance")

    print("\n✔ Remaining Sage mappings seeded successfully.\n")


if __name__ == "__main__":
    seed()
