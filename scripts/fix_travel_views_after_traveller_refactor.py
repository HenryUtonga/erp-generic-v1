from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

old_block = '''def _recalculate_travel_totals(travel: TravelRequest) -> None:
    rates = _grade_rates(travel.team_leader_grade)
    nights = travel.number_of_nights or 0

    travel.total_commutation = rates["commutation_rate"]
    travel.total_subsistence = rates["subsistence_rate"] * nights
    travel.total_out_of_pocket = rates["out_of_pocket_rate"] * nights

    traveller_total_commutation = Decimal("0.00")
    traveller_total_subsistence = Decimal("0.00")
    traveller_total_out_of_pocket = Decimal("0.00")

    for traveller in travel.travellers.all():
        traveller_total_commutation += traveller.total_commutation or Decimal("0.00")
        traveller_total_subsistence += traveller.total_subsistence or Decimal("0.00")
        traveller_total_out_of_pocket += traveller.total_out_of_pocket or Decimal("0.00")

    travel.total_commutation += traveller_total_commutation
    travel.total_subsistence += traveller_total_subsistence
    travel.total_out_of_pocket += traveller_total_out_of_pocket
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

old_nights_block = '''        nights = instance.number_of_nights or 0
        instance.total_commutation = instance.commutation_rate or Decimal("0.00")
        instance.total_subsistence = (instance.subsistence_rate or Decimal("0.00")) * nights
        instance.total_out_of_pocket = (instance.out_of_pocket_rate or Decimal("0.00")) * nights
'''

new_nights_block = '''        if instance.departure_date and instance.return_date:
            nights = (instance.return_date - instance.departure_date).days
        else:
            nights = 0

        instance.total_commutation = instance.commutation_rate or Decimal("0.00")
        instance.total_subsistence = (instance.subsistence_rate or Decimal("0.00")) * nights
        instance.total_out_of_pocket = (instance.out_of_pocket_rate or Decimal("0.00")) * nights
'''

if old_nights_block not in text:
    raise SystemExit("Traveller nights calculation block not found.")

text = text.replace(old_nights_block, new_nights_block, 1)

path.write_text(text)
print(f"Patched: {path}")
