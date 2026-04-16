#!/usr/bin/env python3

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from sage_integration.models import SageExpenseMap


def upsert(dept, group, item, account_link, code, name, sort_order=0):
    obj, created = SageExpenseMap.objects.update_or_create(
        department_code=dept,
        expense_group=group,
        expense_item=item,
        defaults={
            "sage_account_link": account_link,
            "sage_budget_code": code,
            "sage_budget_name": name,
            "is_active": True,
            "sort_order": sort_order,
        },
    )
    print(("CREATED" if created else "UPDATED") + f": {dept} | {group} | {item} -> {code} {name}")


def seed():
    # ICT
    upsert("ICT", "Professional Services", "Compliance Monitoring", 1471, ">020", "Compliance, Monitoring & Enforcement - ICT")
    upsert("ICT", "Subscriptions", "ICT Licences & Subscriptions", 1456, ">020", "Membership & Subscription& Licenses-ICT")
    upsert("ICT", "Software", "Antivirus", 456, "9502", "Cell Phone Allowance - Board")  # temporary placeholder until real ICT software line is identified

    # Finance
    upsert("FIN", "Office Operations", "City Rates", 520, ">008", "City Rates- Finance")
    upsert("FIN", "Professional Services", "Compliance Monitoring", 1360, ">008", "Compliance, Monotoring & Enforcement- Finance")
    upsert("FIN", "Office Operations", "Stationery", 390, ">008", "Computer Expenses & Stationary- Finance")
    upsert("FIN", "Office Operations", "Consumables", 293, ">008", "Consumbales - Finance")
    upsert("FIN", "Professional Services", "Regulatory Framework Development", 1349, ">008", "Develop & Review of reg frameworks- Finance")
    upsert("FIN", "Office Operations", "Loose Tools", 392, ">008", "Loose tools - Finance")
    upsert("FIN", "Subscriptions", "Memberships", 347, ">008", "Membership & Subsciptions - Finance")
    upsert("FIN", "Subscriptions", "Publications", 541, ">008", "Newspapers & Publications - Finance")
    upsert("FIN", "Office Operations", "Office Rental", 368, ">008", "Office Rental Services - Finance")
    upsert("FIN", "Office Operations", "Postage", 338, ">008", "Postage & Postal Chages - Finance")
    upsert("FIN", "Engagement", "Public Engagement", 1371, ">008", "Public Engagements- Finance")

    # Electricity & Renewable
    upsert("ERE", "Professional Services", "Compliance Monitoring", 1361, ">009", "Compliance, Monotoring & Enforcement- Electricity & Renewable")
    upsert("ERE", "Professional Services", "Regulatory Framework Development", 1350, ">009", "Develop & Review of reg frameworks- Electr & Renewable")
    upsert("ERE", "Subscriptions", "Memberships", 348, ">009", "Membership& Subscriptions - Electricity & Renewable")

    # Economic
    upsert("ER", "Professional Services", "Compliance Monitoring", 1362, ">010", "Compliance, Monotoring & Enforcement- Economic")
    upsert("ER", "Professional Services", "Regulatory Framework Development", 1351, ">010", "Develop & Review of reg frameworks- Economic")
    upsert("ER", "Engagement", "Knowledge Sharing", 1416, ">010", "Knowledge & Information Sharing- Economic")
    upsert("ER", "Subscriptions", "Memberships", 349, ">010", "Membership & Subscriptions - Economic")
    upsert("ER", "Engagement", "Public Engagement", 1373, ">010", "Public Engagements- Economic")

    # Legal
    upsert("LA", "Professional Services", "Compliance Monitoring", 1363, ">011", "Compliance, Monotoring & Enforcement- Legal")
    upsert("LA", "Professional Services", "Regulatory Framework Development", 1352, ">011", "Develop & Review of reg frameworks- Legal")
    upsert("LA", "Engagement", "Knowledge Sharing", 1417, ">011", "Knowledge & Information Sharing- Legal")
    upsert("LA", "Subscriptions", "Memberships", 350, ">011", "Membership & Subscriptions - Legal")
    upsert("LA", "Engagement", "Public Engagement", 1374, ">011", "Public Engagements- Legal")

    # Audit
    upsert("IA", "Professional Services", "Compliance Monitoring", 1364, ">012", "Compliance, Monotoring & Enforcement- Audit")
    upsert("IA", "Engagement", "Knowledge Sharing", 1418, ">012", "Knowledge & Information Sharing- Audit")
    upsert("IA", "Subscriptions", "Memberships", 351, ">012", "Membership & Subcriptions - Audit")

    # Fuels & Gas
    upsert("LFG", "Professional Services", "Compliance Monitoring", 1365, ">014", "Compliance, Monotoring & Enforcement- Fuels & Gas")
    upsert("LFG", "Professional Services", "Regulatory Framework Development", 1354, ">014", "Develop & Review of reg frameworks- Fuels & Gas")
    upsert("LFG", "Subscriptions", "Memberships", 1178, ">014", "Membership & Subscriptions - Fuels & Gas")
    upsert("LFG", "Engagement", "Public Engagement", 1376, ">014", "Public Engagements- Fuels & Gas")

    # Consumer Affairs & PR
    upsert("CAPR", "Engagement", "Complaints Handling", 1407, ">015", "Complaints Handling & Dispute Resolution- Consumer & Public Relations")
    upsert("CAPR", "Engagement", "Corporate Social Responsibility", 1450, ">015", "Corp Social Responsibility - PR")
    upsert("CAPR", "Professional Services", "Regulatory Framework Development", 1355, ">015", "Develop & Review of reg frameworks-Consumer & Public Relations")
    upsert("CAPR", "Subscriptions", "Memberships", 1179, ">015", "Membership & Subscriptions - Consumer & Public relations")
    upsert("CAPR", "Engagement", "Public Engagement", 1377, ">015", "Public Engagements- Consumer& Public Relations")

    # Regional Regulation South
    upsert("ADMIN", "Professional Services", "Regional South Compliance Monitoring", 1367, ">016", "Compliance, Monotoring & Enforcement- Reg Reg South")
    upsert("ADMIN", "Engagement", "Regional South Knowledge Sharing", 1421, ">016", "Knowledge & Information Sharing- Reg Reg South")
    upsert("ADMIN", "Subscriptions", "Regional South Memberships", 1180, ">016", "Membership&Subscriptions - Region Regulation South")

    # Regional Regulation North
    upsert("ADMIN", "Professional Services", "Regional North Compliance Monitoring", 1368, ">017", "Compliance, Monotoring & Enforcement- Reg Reg North")
    upsert("ADMIN", "Engagement", "Regional North Knowledge Sharing", 1422, ">017", "Knowledge & Information Sharing- Region Regulation North")
    upsert("ADMIN", "Subscriptions", "Regional North Memberships", 1181, ">017", "Membership & Subscriptions - Region Regulation North")

    # Procurement
    upsert("PROC", "Professional Services", "Compliance Monitoring", 1382, ">018", "Compliance, Monotoring & Enforcement- Procurement")
    upsert("PROC", "Engagement", "Knowledge Sharing", 1423, ">018", "Knowledge & Information Sharing- Procurement")
    upsert("PROC", "Subscriptions", "Memberships", 1182, ">018", "Membership & Subscriptions - Procurement")

    # Human Resources & Administration
    upsert("HR", "Professional Services", "Audit Fees", 1142, ">019", "Audit Fees Statutory- Human Resources & Admin")
    upsert("HR", "Training", "Capacity Building", 1163, ">019", "Capacity Building(Training) - Human Resources & Admin")
    upsert("ADMIN", "Office Operations", "Cleaning & Landscaping", 1081, ">019", "Cleaning and Land Scaping")
    upsert("HR", "Professional Services", "Regulatory Framework Development", 1385, ">019", "Develop & Review of reg frameworks- Human Resource & Admin")
    upsert("ADMIN", "Utilities", "Electricity Water City Rates", 1082, ">019", "Electricity,City rates and Water- Human Resource& Admini")
    upsert("HR", "Travel", "External Travel", 1070, ">019", "External Travel - Human Resources & Admin")
    upsert("ADMIN", "Fuel & Transport", "Fuel for Staff", 1010, ">019", "Fuel for Staff- Human Resources & Admin")
    upsert("ADMIN", "Professional Services", "Guarding Services", 1154, ">019", "Guarding Services - Human Resources & Admin")
    upsert("HR", "Engagement", "HIV/AIDS Activities", 1251, ">019", "HIV/Aids Policy Activities- Human Resource & Admin")
    upsert("ADMIN", "Insurance", "Motor Vehicle Insurance", 1091, ">019", "Insurance Motor Vehicles -Human Resources & Admin")
    upsert("ADMIN", "Insurance", "Other Insurance", 1101, ">019", "Insurance Others - Human Resources & Admin")
    upsert("HR", "Engagement", "Knowledge Sharing", 1424, ">019", "Knowledge & Information Sharing- Human Resource & Admin")
    upsert("HR", "Subscriptions", "Memberships", 1183, ">019", "Membership & Subscriptions - Human Resource & Admin")
    upsert("ADMIN", "Repairs & Maintenance", "Motor Vehicle Maintenance", 1127, ">019", "Motor Vehicle Maintenance - Human Resources & Admin")
    upsert("HR", "Professional Services", "Recruitment", 1040, ">019", "Recruitment Expenses- Human Resources and Admin")
    upsert("ADMIN", "Repairs & Maintenance", "Building Maintenance", 1455, ">019", "Repairs & MaintenanceBuiding-Human Resources & Administration")
    upsert("ADMIN", "Repairs & Maintenance", "Office Equipment Repairs", 1084, ">019", "Repairs-Office Equipment-Human Resources & Admin")
    upsert("ADMIN", "Communication", "Telephone & Cellphone", 998, ">019", "Telephone & Cellephone Allowance-Human Resources & Admin")
    upsert("ADMIN", "Office Operations", "Uniforms & Protective Clothing", 1453, ">019", "Uniforms & Protec.Clothing-Human Resources & Administration")

    # Monitoring & Evaluation
    upsert("M&E", "Professional Services", "Compliance Monitoring", 1550, ">021", "Compliance,Monitoring & Enforcement-Monitoring and Evaluation")
    upsert("M&E", "Professional Services", "Regulatory Framework Development", 4681, ">021", "Develop & Review of reg frameworks-Planning & monitoring")
    upsert("M&E", "Subscriptions", "Memberships", 1549, ">021", "Membership & Subscription-Monitoring and Evaluation")
    upsert("M&E", "Engagement", "Public Engagement", 4683, ">021", "Public Engagements-Planning & Monitoring")

    # Board
    upsert("ADMIN", "Board Expenses", "External Travel", 455, "9501", "External Trave Costsl - Board")
    upsert("ADMIN", "Board Expenses", "Cell Phone Allowance", 456, "9502", "Cell Phone Allowance - Board")
    upsert("ADMIN", "Board Expenses", "Honoraria", 457, "9503", "Honararia - Board")
    upsert("ADMIN", "Board Expenses", "Accommodation", 458, "9504", "Accommodation - Board")
    upsert("ADMIN", "Board Expenses", "Sitting Allowance", 459, "9505", "Sitting Allowance - Board")
    upsert("ADMIN", "Board Expenses", "Transport & Travel", 461, "9507", "Transport & Travel Costs - Board")

    print("\n✔ Sage mappings v2 seeded successfully.\n")


if __name__ == "__main__":
    seed()
