import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from budget.models import BudgetCategory


CATEGORIES = [
    {"name": "Sitting Allowances", "code": "SIT_ALLOW", "category_type": "GOVERNANCE"},
    {"name": "Local Running", "code": "LOCAL_RUN", "category_type": "GOVERNANCE"},
    {"name": "Board Honoraria", "code": "HONORARIA", "category_type": "GOVERNANCE"},
    {"name": "Accommodation", "code": "ACCOM", "category_type": "ACCOMMODATION"},
    {"name": "Own Accommodation", "code": "OWN_ACCOM", "category_type": "ACCOMMODATION"},
    {"name": "Hotel Accommodation", "code": "HOTEL_ACCOM", "category_type": "ACCOMMODATION"},
    {"name": "Meal Allowances", "code": "MEAL_ALLOW", "category_type": "ALLOWANCE"},
    {"name": "Subsistence Allowances", "code": "SUBS_ALLOW", "category_type": "ALLOWANCE"},
    {"name": "Staff Allowances", "code": "STAFF_ALLOW", "category_type": "ALLOWANCE"},
    {"name": "Driver Allowances", "code": "DRIVER_ALLOW", "category_type": "ALLOWANCE"},
    {"name": "External Travel Allowances", "code": "EXT_TRAVEL_ALLOW", "category_type": "TRAVEL"},
    {"name": "Travel Expenses", "code": "TRAVEL_EXP", "category_type": "TRAVEL"},
    {"name": "Transport & Travel", "code": "TRANSPORT_TRAVEL", "category_type": "TRAVEL"},
    {"name": "Airtickets", "code": "AIRTICKETS", "category_type": "TRAVEL"},
    {"name": "Fuel & Lubricants", "code": "FUEL_LUBE", "category_type": "FUEL"},
    {"name": "Fuel Refunds", "code": "FUEL_REFUND", "category_type": "FUEL"},
    {"name": "Conference Package", "code": "CONF_PKG", "category_type": "MEETING"},
    {"name": "Conference Fees", "code": "CONF_FEES", "category_type": "MEETING"},
    {"name": "Conference Hiring", "code": "CONF_HIRING", "category_type": "MEETING"},
    {"name": "Conference Room Charges", "code": "CONF_ROOM", "category_type": "MEETING"},
    {"name": "Participation Fees", "code": "PARTICIPATION", "category_type": "MEETING"},
    {"name": "Training Fees", "code": "TRAINING_FEES", "category_type": "TRAINING"},
    {"name": "Course Fees", "code": "COURSE_FEES", "category_type": "TRAINING"},
    {"name": "User Training", "code": "USER_TRAINING", "category_type": "TRAINING"},
    {"name": "Consultancy Fees", "code": "CONSULTANCY", "category_type": "CONSULTANCY"},
    {"name": "Professional Fees", "code": "PROF_FEES", "category_type": "CONSULTANCY"},
    {"name": "Legal Charges", "code": "LEGAL_CHARGES", "category_type": "CONSULTANCY"},
    {"name": "Subscriptions & Memberships", "code": "SUBSCRIPTIONS", "category_type": "SUBSCRIPTION"},
    {"name": "Annual Licences", "code": "ANNUAL_LICENSE", "category_type": "ICT"},
    {"name": "Software & ERP", "code": "SOFTWARE_ERP", "category_type": "ICT"},
    {"name": "ICT Infrastructure", "code": "ICT_INFRA", "category_type": "ICT"},
    {"name": "Internet & Connectivity", "code": "CONNECTIVITY", "category_type": "ICT"},
    {"name": "ICT Maintenance", "code": "ICT_MAINT", "category_type": "MAINTENANCE"},
    {"name": "Repairs & Maintenance", "code": "REPAIRS_MAINT", "category_type": "MAINTENANCE"},
    {"name": "Utilities", "code": "UTILITIES", "category_type": "UTILITY"},
    {"name": "Printing & Publications", "code": "PRINTING", "category_type": "PRINTING"},
    {"name": "Media & Publicity", "code": "MEDIA", "category_type": "MEDIA"},
    {"name": "CSR & Public Engagement", "code": "CSR_ENGAGE", "category_type": "MEDIA"},
    {"name": "Insurance", "code": "INSURANCE", "category_type": "INSURANCE"},
    {"name": "Welfare & Staff Motivation", "code": "WELFARE", "category_type": "WELFARE"},
    {"name": "Office Consumables & Stationery", "code": "CONSUMABLES", "category_type": "OTHER"},
    {"name": "Courier & Postage", "code": "COURIER", "category_type": "OTHER"},
    {"name": "Regulatory Audits & Investigations", "code": "REG_AUDIT", "category_type": "GOVERNANCE"},
    {"name": "Capital Equipment", "code": "CAPITAL_EQUIP", "category_type": "CAPEX"},
    {"name": "Vehicles", "code": "VEHICLES", "category_type": "CAPEX"},
    {"name": "Laboratory & Inspection Equipment", "code": "LAB_EQUIP", "category_type": "CAPEX"},
    {"name": "Buildings, Workshop & Infrastructure", "code": "INFRASTRUCTURE", "category_type": "CAPEX"},
    {"name": "Board & Committee Governance", "code": "BOARD_GOV", "category_type": "GOVERNANCE"},
]

created = 0
updated = 0

for item in CATEGORIES:
    obj, was_created = BudgetCategory.objects.update_or_create(
        name=item["name"],
        defaults={
            "code": item["code"],
            "category_type": item["category_type"],
            "is_active": True,
        },
    )
    if was_created:
        created += 1
        print(f"CREATED: {obj.name}")
    else:
        updated += 1
        print(f"UPDATED: {obj.name}")

print()
print(f"Done. Created={created}, Updated={updated}, Total={len(CATEGORIES)}")
