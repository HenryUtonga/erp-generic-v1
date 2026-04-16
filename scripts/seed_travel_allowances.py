from decimal import Decimal
import os
import sys

PROJECT_ROOT = "/app"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from travel.models import TravelGradeAllowance


rows = [
    {
        "grade": "M1",
        "commutation_rate": Decimal("30000.00"),
        "subsistence_rate": Decimal("66000.00"),
        "out_of_pocket_rate": Decimal("120000.00"),
        "is_active": True,
    },
    {
        "grade": "M2",
        "commutation_rate": Decimal("24000.00"),
        "subsistence_rate": Decimal("60000.00"),
        "out_of_pocket_rate": Decimal("100000.00"),
        "is_active": True,
    },
    {
        "grade": "M3",
        "commutation_rate": Decimal("24000.00"),
        "subsistence_rate": Decimal("60000.00"),
        "out_of_pocket_rate": Decimal("100000.00"),
        "is_active": True,
    },
    {
        "grade": "M4",
        "commutation_rate": Decimal("22000.00"),
        "subsistence_rate": Decimal("54000.00"),
        "out_of_pocket_rate": Decimal("80000.00"),
        "is_active": True,
    },
    {
        "grade": "M5",
        "commutation_rate": Decimal("22000.00"),
        "subsistence_rate": Decimal("54000.00"),
        "out_of_pocket_rate": Decimal("80000.00"),
        "is_active": True,
    },
    {
        "grade": "M6",
        "commutation_rate": Decimal("18000.00"),
        "subsistence_rate": Decimal("48000.00"),
        "out_of_pocket_rate": Decimal("65000.00"),
        "is_active": True,
    },
    {
        "grade": "M7",
        "commutation_rate": Decimal("18000.00"),
        "subsistence_rate": Decimal("48000.00"),
        "out_of_pocket_rate": Decimal("65000.00"),
        "is_active": True,
    },
    {
        "grade": "M8",
        "commutation_rate": Decimal("0.00"),
        "subsistence_rate": Decimal("30000.00"),
        "out_of_pocket_rate": Decimal("50000.00"),
        "is_active": True,
    },
    {
        "grade": "M9",
        "commutation_rate": Decimal("0.00"),
        "subsistence_rate": Decimal("30000.00"),
        "out_of_pocket_rate": Decimal("50000.00"),
        "is_active": True,
    },
    {
        "grade": "M10",
        "commutation_rate": Decimal("0.00"),
        "subsistence_rate": Decimal("30000.00"),
        "out_of_pocket_rate": Decimal("50000.00"),
        "is_active": True,
    },
]

for row in rows:
    obj, created = TravelGradeAllowance.objects.update_or_create(
        grade=row["grade"],
        defaults={
            "commutation_rate": row["commutation_rate"],
            "subsistence_rate": row["subsistence_rate"],
            "out_of_pocket_rate": row["out_of_pocket_rate"],
            "is_active": row["is_active"],
        },
    )
    print(
        f'{"CREATED" if created else "UPDATED"} | '
        f'{obj.grade} | '
        f'commutation={obj.commutation_rate} | '
        f'subsistence={obj.subsistence_rate} | '
        f'out_of_pocket={obj.out_of_pocket_rate} | '
        f'active={obj.is_active}'
    )

print("Done.")
