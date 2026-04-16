import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from budget.models import OrgUnit


ORG_UNITS = [
    # Directorates
    {"name": "Economic Regulation Directorate", "code": "ERD", "unit_type": "DIRECTORATE", "parent": None},
    {"name": "Electricity & Renewable Energy Directorate", "code": "ERED", "unit_type": "DIRECTORATE", "parent": None},
    {"name": "Fuels & Gas Directorate", "code": "FGD", "unit_type": "DIRECTORATE", "parent": None},
    {"name": "Legal Affairs Directorate", "code": "LAD", "unit_type": "DIRECTORATE", "parent": None},
    {"name": "Finance Directorate", "code": "FD", "unit_type": "DIRECTORATE", "parent": None},

    # Divisions under directorates
    {"name": "Electricity Division", "code": "ELEC", "unit_type": "DIVISION", "parent": "Electricity & Renewable Energy Directorate"},
    {"name": "Renewable Energy Division", "code": "RE", "unit_type": "DIVISION", "parent": "Electricity & Renewable Energy Directorate"},
    {"name": "Fuels Division", "code": "FUELS", "unit_type": "DIVISION", "parent": "Fuels & Gas Directorate"},
    {"name": "Gas Division", "code": "GAS", "unit_type": "DIVISION", "parent": "Fuels & Gas Directorate"},
    {"name": "Legal Services Division", "code": "LEGAL", "unit_type": "DIVISION", "parent": "Legal Affairs Directorate"},
    {"name": "Licensing Division", "code": "LIC", "unit_type": "DIVISION", "parent": "Legal Affairs Directorate"},
    {"name": "Finance Division", "code": "FIN", "unit_type": "DIVISION", "parent": "Finance Directorate"},
    {"name": "Management Accounting Division", "code": "MA", "unit_type": "DIVISION", "parent": "Finance Directorate"},
    {"name": "Electricity & Renewable Energy Economics Division", "code": "EREE", "unit_type": "DIVISION", "parent": "Economic Regulation Directorate"},
    {"name": "Fuels & Gas Economics Division", "code": "FGE", "unit_type": "DIVISION", "parent": "Economic Regulation Directorate"},

    # Stand-alone divisions / sections
    {"name": "HR & Administration Division", "code": "HRA", "unit_type": "DIVISION", "parent": None},
    {"name": "Consumer & PR Division", "code": "CPR", "unit_type": "DIVISION", "parent": None},
    {"name": "ICT Division", "code": "ICT", "unit_type": "DIVISION", "parent": None},
    {"name": "Planning, Monitoring & Evaluation Division", "code": "PME", "unit_type": "DIVISION", "parent": None},
    {"name": "Internal Audit Division", "code": "IAD", "unit_type": "DIVISION", "parent": None},
    {"name": "Procurement Section", "code": "PROC", "unit_type": "SECTION", "parent": None},
    {"name": "Regional Office South", "code": "ROS", "unit_type": "DIVISION", "parent": None},
    {"name": "Regional Office North", "code": "RON", "unit_type": "DIVISION", "parent": None},

]

created = 0
updated = 0

for item in ORG_UNITS:
    parent = None
    if item["parent"]:
        parent = OrgUnit.objects.get(name=item["parent"])

    obj, was_created = OrgUnit.objects.update_or_create(
        name=item["name"],
        defaults={
            "code": item["code"],
            "unit_type": item["unit_type"],
            "parent": parent,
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
print(f"Done. Created={created}, Updated={updated}, Total={len(ORG_UNITS)}")
