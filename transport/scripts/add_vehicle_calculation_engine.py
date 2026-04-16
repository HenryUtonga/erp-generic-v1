from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

if "def _travel_vehicle_summary(" in text:
    raise SystemExit("Vehicle summary helper already exists.")

insert_after = '''def _travel_detail_link(request, travel):
    return request.build_absolute_uri(reverse("travel:detail", args=[travel.id]))
'''

addition = '''

def _travel_vehicle_summary(travel: TravelRequest) -> dict:
    """
    MERA rule:
    - 1 car carries up to 4 people total
    - that means 3 passengers + 1 driver
    - travellers using their own allocated/company cars are not counted in pool car allocation
    """
    travellers = list(travel.travellers.all().order_by("id"))

    company_car_users = 0
    pool_passengers = 0
    accommodation_required = 0

    for traveller in travellers:
        mode = (getattr(traveller, "travel_mode", "") or "").strip().upper()
        allowance = (getattr(traveller, "allowance_type", "") or "").strip().upper()

        if allowance in {"SUBSISTENCE", "OUT_OF_POCKET"}:
            accommodation_required += 1

        if mode == "COMPANY_CAR":
            company_car_users += 1
        else:
            pool_passengers += 1

    # 3 passengers per pool vehicle; each pool vehicle also needs 1 driver
    vehicles_required = (pool_passengers + 2) // 3 if pool_passengers > 0 else 0
    drivers_required = vehicles_required

    return {
        "total_travellers": len(travellers),
        "company_car_users": company_car_users,
        "pool_passengers": pool_passengers,
        "vehicles_required": vehicles_required,
        "drivers_required": drivers_required,
        "accommodation_required_count": accommodation_required,
    }
'''

if insert_after not in text:
    raise SystemExit("Could not find insertion point for vehicle summary helper.")

text = text.replace(insert_after, insert_after + addition, 1)

old_accounts_block = '''            {
                "subject": f"Accounts Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires accounts processing.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Estimated transport cost: {travel.estimated_transport_cost}\\n"
                    f"Total commutation: {travel.total_commutation}\\n"
                    f"Total subsistence: {travel.total_subsistence}\\n"
                    f"Total out of pocket: {travel.total_out_of_pocket}\\n"
                    f"Grand total: {travel.grand_total}\\n\\n"
                    f"Travellers:\\n{traveller_summary}\\n\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("ACCOUNTS"),
            },
            {
                "subject": f"Transport Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires vehicle assignment.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Destination: {travel.destination}\\n"
                    f"Departure date: {travel.departure_date}\\n"
                    f"Return date: {travel.return_date}\\n"
                    f"Travel mode: {travel.get_travel_mode_display()}\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("TRANSPORT_OFFICER"),
            },
            {
                "subject": f"Administrative Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and hotel arrangements are required.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Accommodation type: {travel.get_accommodation_type_display()}\\n"
                    f"Destination: {travel.destination}\\n"
                    f"Departure date: {travel.departure_date}\\n"
                    f"Return date: {travel.return_date}\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("ADMINISTRATIVE_ASSISTANTS"),
            },
'''

new_accounts_block = '''            {
                "subject": f"Accounts Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires accounts processing.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Estimated transport cost: {travel.estimated_transport_cost}\\n"
                    f"Total commutation: {travel.total_commutation}\\n"
                    f"Total subsistence: {travel.total_subsistence}\\n"
                    f"Total out of pocket: {travel.total_out_of_pocket}\\n"
                    f"Grand total: {travel.grand_total}\\n"
                    f"Travellers count: {vehicle_summary['total_travellers']}\\n"
                    f"Pool passengers: {vehicle_summary['pool_passengers']}\\n"
                    f"Vehicles required: {vehicle_summary['vehicles_required']}\\n"
                    f"Drivers required: {vehicle_summary['drivers_required']}\\n"
                    f"Accommodation required count: {vehicle_summary['accommodation_required_count']}\\n\\n"
                    f"Travellers:\\n{traveller_summary}\\n\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("ACCOUNTS"),
            },
            {
                "subject": f"Transport Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires vehicle assignment.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Total travellers: {vehicle_summary['total_travellers']}\\n"
                    f"Company car users: {vehicle_summary['company_car_users']}\\n"
                    f"Pool passengers: {vehicle_summary['pool_passengers']}\\n"
                    f"Vehicles required: {vehicle_summary['vehicles_required']}\\n"
                    f"Drivers required: {vehicle_summary['drivers_required']}\\n\\n"
                    f"Travellers:\\n{traveller_summary}\\n\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("TRANSPORT_OFFICER"),
            },
            {
                "subject": f"Administrative Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and hotel arrangements may be required.\\n\\n"
                    f"Travel Reference: {travel.reference}\\n"
                    f"Purpose: {travel.purpose_of_travel}\\n"
                    f"Accommodation required count: {vehicle_summary['accommodation_required_count']}\\n\\n"
                    f"Travellers:\\n{traveller_summary}\\n\\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\\n"
                ),
                "recipients": _group_emails("ADMINISTRATIVE_ASSISTANTS"),
            },
'''

if old_accounts_block not in text:
    raise SystemExit("Could not find approval email notification block to replace.")

text = text.replace(old_accounts_block, new_accounts_block, 1)

old_anchor = '''        traveller_summary = "\\n".join(traveller_lines) if traveller_lines else "- No traveller lines recorded"

        _queue_emails_batch([
'''

new_anchor = '''        traveller_summary = "\\n".join(traveller_lines) if traveller_lines else "- No traveller lines recorded"
        vehicle_summary = _travel_vehicle_summary(travel)

        _queue_emails_batch([
'''

if old_anchor not in text:
    raise SystemExit("Could not find traveller summary anchor for vehicle summary insertion.")

text = text.replace(old_anchor, new_anchor, 1)

path.write_text(text)
print(f"Patched: {path}")
