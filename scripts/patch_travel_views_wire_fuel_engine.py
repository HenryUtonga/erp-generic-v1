from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

old_block = '''def _recalculate_travel_totals(travel: TravelRequest) -> None:
    travel.total_commutation = Decimal("0.00")
    travel.total_subsistence = Decimal("0.00")
    travel.total_out_of_pocket = Decimal("0.00")

    for traveller in travel.travellers.all():
        travel.total_commutation += traveller.total_commutation or Decimal("0.00")
        travel.total_subsistence += traveller.total_subsistence or Decimal("0.00")
        travel.total_out_of_pocket += traveller.total_out_of_pocket or Decimal("0.00")

    travel.estimated_transport_cost = travel.estimated_transport_cost or Decimal("0.00")
    travel.grand_total = (
        (travel.total_commutation or Decimal("0.00"))
        + (travel.total_subsistence or Decimal("0.00"))
        + (travel.total_out_of_pocket or Decimal("0.00"))
        + (travel.estimated_transport_cost or Decimal("0.00"))
    )
'''

new_block = '''def _recalculate_travel_totals(travel: TravelRequest) -> None:
    travel.total_commutation = Decimal("0.00")
    travel.total_subsistence = Decimal("0.00")
    travel.total_out_of_pocket = Decimal("0.00")

    for traveller in travel.travellers.all():
        travel.total_commutation += traveller.total_commutation or Decimal("0.00")
        travel.total_subsistence += traveller.total_subsistence or Decimal("0.00")
        travel.total_out_of_pocket += traveller.total_out_of_pocket or Decimal("0.00")

    vehicle_data = _travel_vehicle_summary(travel)
    fuel_data = _travel_fuel_summary(travel)

    travel.company_car_users = vehicle_data["company_car_users"]
    travel.pool_passengers = vehicle_data["pool_passengers"]
    travel.vehicles_required = vehicle_data["vehicles_required"]
    travel.drivers_required = vehicle_data["drivers_required"]

    travel.estimated_trip_fuel_litres = Decimal(str(fuel_data["trip_fuel_pool"] + fuel_data["trip_fuel_company"]))
    travel.estimated_local_running_litres = Decimal(str(fuel_data["local_fuel_pool"]))
    travel.estimated_total_fuel_litres = Decimal(str(fuel_data["total_fuel"]))

    travel.estimated_transport_cost = travel.estimated_transport_cost or Decimal("0.00")
    travel.grand_total = (
        (travel.total_commutation or Decimal("0.00"))
        + (travel.total_subsistence or Decimal("0.00"))
        + (travel.total_out_of_pocket or Decimal("0.00"))
        + (travel.estimated_transport_cost or Decimal("0.00"))
    )
'''

if old_block not in text:
    raise SystemExit("Target _recalculate_travel_totals block not found.")

text = text.replace(old_block, new_block, 1)

old_update_fields = '''        update_fields=[
            "total_commutation",
            "total_subsistence",
            "total_out_of_pocket",
            "estimated_transport_cost",
            "grand_total",
            "updated_at",
        ]
'''

new_update_fields = '''        update_fields=[
            "total_commutation",
            "total_subsistence",
            "total_out_of_pocket",
            "company_car_users",
            "pool_passengers",
            "vehicles_required",
            "drivers_required",
            "estimated_trip_fuel_litres",
            "estimated_local_running_litres",
            "estimated_total_fuel_litres",
            "estimated_transport_cost",
            "grand_total",
            "updated_at",
        ]
'''

if old_update_fields not in text:
    raise SystemExit("update_fields block not found.")

text = text.replace(old_update_fields, new_update_fields, 1)

path.write_text(text)
print(f"Patched: {path}")
