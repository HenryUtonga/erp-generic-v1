from pathlib import Path
import csv
import re
import sys
import os

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from stores.models import StoreCategory, StoreItem

BASE_DIR = PROJECT_ROOT / "data" / "stores_seed"

FILES = [
    ("Consumables", BASE_DIR / "consumables.csv"),
    ("Stationery", BASE_DIR / "stationery.csv"),
    ("Toiletries", BASE_DIR / "toiletries.csv"),
]


def clean_text(value):
    if value is None:
        return ""
    return str(value).strip()


def parse_qty(value):
    text = clean_text(value)
    if text == "":
        return 0

    text = text.replace(",", "").replace("(", "-").replace(")", "")
    text = text.replace("—", "").replace("-", "0") if text.strip() == "-" else text

    match = re.search(r"-?\d+(\.\d+)?", text)
    if not match:
        return 0

    try:
        return int(float(match.group(0)))
    except Exception:
        return 0


def load_rows(csv_path):
    rows = []
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(row)
    return rows


def import_file(category_name, csv_path):
    if not csv_path.exists():
        print(f"[SKIP] File not found: {csv_path}")
        return 0, 0

    category, _ = StoreCategory.objects.get_or_create(name=category_name)

    rows = load_rows(csv_path)
    created_count = 0
    updated_count = 0

    # Data starts after row 7; row 6 has the headers
    for idx, row in enumerate(rows[8:], start=8):
        if not row:
            continue

        item_name = clean_text(row[0] if len(row) > 0 else "")
        closing_qty = parse_qty(row[9] if len(row) > 9 else "")

        if item_name == "":
            continue

        # Skip obvious totals/notes/footer lines if any appear
        lowered = item_name.lower()
        if lowered in {"stock item", "total", "totals", "remarks"}:
            continue

        item, created = StoreItem.objects.get_or_create(
            name=item_name,
            category=category,
            defaults={
                "quantity_available": max(closing_qty, 0),
                "reorder_level": 0,
            },
        )

        if created:
            created_count += 1
        else:
            item.quantity_available = max(closing_qty, 0)
            item.category = category
            item.save(update_fields=["quantity_available", "category", "updated_at"])
            updated_count += 1

    print(f"[DONE] {category_name}: created={created_count}, updated={updated_count}")
    return created_count, updated_count


def main():
    total_created = 0
    total_updated = 0

    print(f"Using seed folder: {BASE_DIR}")
    print("Starting import...")

    for category_name, csv_path in FILES:
        created, updated = import_file(category_name, csv_path)
        total_created += created
        total_updated += updated

    print("--------------------------------------------------")
    print(f"Import complete. Total created={total_created}, total updated={total_updated}")


if __name__ == "__main__":
    main()
