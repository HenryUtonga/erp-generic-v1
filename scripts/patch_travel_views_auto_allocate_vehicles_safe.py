from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

helper_anchor = '''def _get_default_travel_endorser():
'''

helper_code = '''
def _auto_allocate_transport(travel: TravelRequest) -> None:
    """
    Create placeholder pool vehicle assignments after approval.

    This does NOT own transport master data.
    It only creates execution slots that the future Transport module
    can later replace/update with real vehicles and drivers.
    """
    from .models import TravelVehicleAssignment

    if travel.vehicle_assignments.exists():
        return

    vehicle_data = _travel_vehicle_summary(travel)
    vehicles_required = vehicle_data["vehicles_required"]

    assignments = []
    for i in range(1, vehicles_required + 1):
        assignments.append(
            TravelVehicleAssignment(
                travel_request=travel,
                vehicle_identifier=f"POOL-{i}",
                vehicle_type="POOL",
                is_pool_vehicle=True,
                assigned_driver_name=f"Driver {i}",
                trip_fuel_litres=Decimal("0.00"),
                local_running_litres=Decimal("0.00"),
                total_fuel_litres=Decimal("0.00"),
            )
        )

    if assignments:
        TravelVehicleAssignment.objects.bulk_create(assignments)


'''

if "_auto_allocate_transport(" not in text:
    if helper_anchor not in text:
        raise SystemExit("Could not find helper insertion anchor.")
    text = text.replace(helper_anchor, helper_code + helper_anchor, 1)

old_line = '        travel.status = "APPROVED"\n'
new_line = '        travel.status = "APPROVED"\n        _auto_allocate_transport(travel)\n'

if old_line not in text:
    raise SystemExit('Could not find APPROVED status line.')

text = text.replace(old_line, new_line, 1)

path.write_text(text)
print(f"Patched: {path}")
