import csv
from pathlib import Path

from transport.models import TransportDestination, TransportVehicle


def normalize_fuel(value: str) -> str:
    value = (value or "").strip().upper()
    if value == "DIESEL":
        return "DIESEL"
    return "PETROL"


def normalize_assignment_type(user_value: str) -> str:
    value = (user_value or "").strip().upper()
    if value in {"POOL", "VAN - FUELS", "VAN-FUELS"}:
        return "POOL_CAR"
    return "COMPANY_CAR"


def normalize_active(status_value: str) -> bool:
    return (status_value or "").strip().upper() == "ACTIVE"


def get_base_destination(office_value: str):
    office = (office_value or "").strip().upper()
    mapping = {
        "LILONGWE": "Lilongwe",
        "BLANTYRE": "Blantyre",
        "MZUZU": "Mzuzu",
    }
    name = mapping.get(office)
    if not name:
        return None
    return TransportDestination.objects.filter(name=name).first()


def run():
    csv_path = Path("/app/mera_fleet.csv")

    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        return

    created = 0
    updated = 0
    skipped = 0

    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        raw_reader = csv.reader(f)
        next(raw_reader, None)  # skip junk row 1
        headers = next(raw_reader, None)  # real header row 2

        if not headers:
            print("No header row found.")
            return

        reader = csv.DictReader(f, fieldnames=headers)

        for row in reader:
            reg = (row.get("REGISTRATION NUMBER") or "").strip()
            make = (row.get("MAKE_FIRST") or "").strip()
            model = (row.get("MODEL_COLOUR") or "").strip()
            office = (row.get("OFFICE") or "").strip()
            user_value = (row.get("User") or "").strip()
            fuel = (row.get("Fuel") or "").strip()
            status = (row.get("Status") or "").strip()

            if not reg:
                skipped += 1
                continue

            base_destination = get_base_destination(office)
            assignment_type = normalize_assignment_type(user_value)
            fuel_type = normalize_fuel(fuel)
            is_active = normalize_active(status)

            obj, was_created = TransportVehicle.objects.update_or_create(
                registration_number=reg,
                defaults={
                    "make": make or "UNKNOWN",
                    "model": model,
                    "fuel_type": fuel_type,
                    "assignment_type": assignment_type,
                    "base_destination": base_destination,
                    "is_active": is_active,
                    "assigned_to": None,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

    print(f"Vehicles created: {created}")
    print(f"Vehicles updated: {updated}")
    print(f"Vehicles skipped: {skipped}")


run()
