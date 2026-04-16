#!/usr/bin/env python3

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from sage_integration.models import SageExpenseMap


def upsert(group_name, item_name, account_link, budget_code, budget_name, sort_order=0):
    obj, created = SageExpenseMap.objects.update_or_create(
        department_code="ICT",
        expense_group=group_name,
        expense_item=item_name,
        defaults={
            "sage_account_link": account_link,
            "sage_budget_code": budget_code,
            "sage_budget_name": budget_name,
            "is_active": True,
            "sort_order": sort_order,
        },
    )
    print(("CREATED" if created else "UPDATED") + f": ICT | {group_name} | {item_name}")


def seed():
    # Map software/licence style items to the real ICT subscriptions/licences budget line
    upsert("Software", "Microsoft 365", 1456, ">020", "Membership & Subscription& Licenses-ICT", 10)
    upsert("Software", "Firewall Subscription", 1456, ">020", "Membership & Subscription& Licenses-ICT", 20)
    upsert("Software", "Domain & Hosting", 1456, ">020", "Membership & Subscription& Licenses-ICT", 30)
    upsert("Software", "Backup Software", 1456, ">020", "Membership & Subscription& Licenses-ICT", 40)
    upsert("Software", "Database Licence", 1456, ">020", "Membership & Subscription& Licenses-ICT", 50)
    upsert("Subscriptions", "Software Renewals", 1456, ">020", "Membership & Subscription& Licenses-ICT", 60)

    # Map broad ICT operational/support items to the real ICT compliance/operations line
    upsert("Hardware", "Laptops", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 70)
    upsert("Hardware", "Desktop Computers", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 80)
    upsert("Hardware", "Printers", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 90)
    upsert("Hardware", "Network Equipment", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 100)
    upsert("Hardware", "Server Equipment", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 110)
    upsert("Communication", "Internet Services", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 120)
    upsert("Communication", "Mobile Data", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 130)
    upsert("Professional Services", "System Support", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 140)
    upsert("Professional Services", "ICT Consultancy", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 150)
    upsert("Professional Services", "Website Maintenance", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 160)
    upsert("Training", "ICT Training", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT", 170)

    print("\n✔ ICT alias mappings seeded successfully.\n")


if __name__ == "__main__":
    seed()
