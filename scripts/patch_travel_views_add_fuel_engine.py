from pathlib import Path

FILE = Path("/opt/workflow/django/travel/views.py")

content = FILE.read_text()

insert_block = """

def _travel_fuel_summary(travel: TravelRequest) -> dict:
    \"\"\"
    Fuel calculation rules (MERA):

    - Pool vehicles:
        fuel = trip_km * rate_per_km + local_km * rate_per_km

    - Company car users:
        fuel = trip_km * rate_per_km
        (NO local running fuel)

    NOTE:
    - Rates will later come from Transport module
    - For now we use safe defaults
    \"\"\"

    # ---- DEFAULT CONFIG (temporary) ----
    TRIP_KM = 300
    LOCAL_KM = 50

    RATE_POOL = 0.12
    RATE_COMPANY = 0.10

    # ---- VEHICLE SUMMARY ----
    vehicle_data = _travel_vehicle_summary(travel)

    vehicles = vehicle_data["vehicles_required"]
    company_users = vehicle_data["company_car_users"]

    # ---- CALCULATIONS ----
    trip_fuel_pool = vehicles * TRIP_KM * RATE_POOL
    local_fuel_pool = vehicles * LOCAL_KM * RATE_POOL

    trip_fuel_company = company_users * TRIP_KM * RATE_COMPANY

    total_fuel = trip_fuel_pool + local_fuel_pool + trip_fuel_company

    return {
        "trip_fuel_pool": round(trip_fuel_pool, 2),
        "local_fuel_pool": round(local_fuel_pool, 2),
        "trip_fuel_company": round(trip_fuel_company, 2),
        "total_fuel": round(total_fuel, 2),
    }
"""

# insert just after vehicle summary function
content = content.replace(
    "def _get_default_travel_endorser():",
    insert_block + "\n\ndef _get_default_travel_endorser():"
)

FILE.write_text(content)

print("Fuel engine inserted into views.py")
