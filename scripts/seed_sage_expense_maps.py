#!/usr/bin/env python3

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from sage_integration.models import SageExpenseMap


def upsert(dept, group, item, account_link, code, name):
    obj, created = SageExpenseMap.objects.update_or_create(
        department_code=dept,
        expense_group=group,
        expense_item=item,
        defaults={
            "sage_account_link": account_link,
            "sage_budget_code": code,
            "sage_budget_name": name,
            "is_active": True,
        },
    )

    action = "CREATED" if created else "UPDATED"
    print(f"{action}: {dept} | {group} | {item} -> {code} {name}")


def seed():

    # ---- ICT examples ----
    upsert("ICT", "Software", "Antivirus", 456, "9502", "Cell Phone Allowance - Board")

    # ---- Finance operational ----
    upsert("FIN", "Office Operations", "Stationery", 390, ">008", "Computer Expenses & Stationary - Finance")
    upsert("FIN", "Office Operations", "Consumables", 293, ">008", "Consumbales - Finance")
    upsert("FIN", "Office Operations", "Postage", 338, ">008", "Postage & Postal Chages - Finance")
    upsert("FIN", "Office Operations", "Office Rental", 368, ">008", "Office Rental Services - Finance")
    upsert("FIN", "Subscriptions", "Publications", 541, ">008", "Newspapers & Publications - Finance")
    upsert("FIN", "Subscriptions", "Memberships", 347, ">008", "Membership & Subsciptions - Finance")
    upsert("FIN", "Engagement", "Public Engagement", 1371, ">008", "Public Engagements- Finance")

    # ---- Regulatory departments ----
    upsert("ER", "Professional Services", "Regulatory Framework Development", 1351, ">010", "Develop & Review of reg frameworks- Economic")
    upsert("ER", "Professional Services", "Compliance Monitoring", 1362, ">010", "Compliance, Monotoring & Enforcement- Economic")
    upsert("ER", "Engagement", "Knowledge Sharing", 1416, ">010", "Knowledge & Information Sharing- Economic")
    upsert("ER", "Engagement", "Public Engagement", 1373, ">010", "Public Engagements- Economic")

    # ---- Legal ----
    upsert("LA", "Professional Services", "Regulatory Framework Development", 1352, ">011", "Develop & Review of reg frameworks- Legal")
    upsert("LA", "Professional Services", "Compliance Monitoring", 1363, ">011", "Compliance, Monotoring & Enforcement- Legal")
    upsert("LA", "Engagement", "Knowledge Sharing", 1417, ">011", "Knowledge & Information Sharing- Legal")
    upsert("LA", "Engagement", "Public Engagement", 1374, ">011", "Public Engagements- Legal")

    # ---- Fuels & Gas ----
    upsert("LFG", "Professional Services", "Regulatory Framework Development", 1354, ">014", "Develop & Review of reg frameworks- Fuels & Gas")
    upsert("LFG", "Professional Services", "Compliance Monitoring", 1365, ">014", "Compliance, Monotoring & Enforcement- Fuels & Gas")
    upsert("LFG", "Engagement", "Public Engagement", 1376, ">014", "Public Engagements- Fuels & Gas")

    # ---- PR / Consumer ----
    upsert("CAPR", "Engagement", "Complaints Handling", 1407, ">015", "Complaints Handling & Dispute Resolution- Consumer & Public Relations")
    upsert("CAPR", "Engagement", "Corporate Social Responsibility", 1450, ">015", "Corp Social Responsibility - PR")

    print("\n✔ Starter Sage mappings seeded successfully.\n")


if __name__ == "__main__":
    seed()
