from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

insert_code = '''

def _auto_allocate_transport(travel: TravelRequest):
    """
    Auto-create vehicle + driver placeholders after approval
    """

    from .models import TravelVehicleAssignment

    # avoid duplicate allocation
    if travel.vehicle_assignments.exists():
        return

    vehicle_data = _travel_vehicle_summary(travel)

    vehicles = vehicle_data["vehicles_required"]

    assignments = []

    for i in range(1, vehicles + 1):
        assignments.append(
            TravelVehicleAssignment(
                travel_request=travel,
                vehicle_identifier=f"POOL-{i}",
                vehicle_type="POOL",
                is_pool_vehicle=True,
                assigned_driver_name=f"Driver {i}",
            )
        )

    TravelVehicleAssignment.objects.bulk_create(assignments)
'''

# insert before approve logic
text = text.replace(
    "def travel_action(request, travel_id):",
    insert_code + "\n\ndef travel_action(request, travel_id):"
)

# now hook into approve block
old = "travel.status = \"APPROVED\""
new = '''travel.status = "APPROVED"
        _auto_allocate_transport(travel)'''

if old not in text:
    raise SystemExit("APPROVE block not found")

text = text.replace(old, new, 1)

path.write_text(text)
print("Auto allocation engine added")
