from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.forms import modelformset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from core.services.ad_department import get_user_department_code
from django.db import models
from sage_integration.services import SageBudgetService
from core.services.email_builder import build_workflow_email

from core.models import EmailQueue
from memo.models import Memo

from .forms import TravelRequestForm, TravelTravellerForm, TravelTransportAssignmentForm
from .models import TravelAction, TravelGradeAllowance, TravelRequest, TravelVehicleAssignment, TravelTravellerVehicleAssignment
from admin_assist.models import AdminConferenceCost, AdminHotelBooking, Hotel
from .services.travel_numbering import build_travel_reference


def _grade_rates(grade: str) -> dict:
    if not grade:
        return {
            "commutation_rate": Decimal("0.00"),
            "subsistence_rate": Decimal("0.00"),
            "out_of_pocket_rate": Decimal("0.00"),
        }

    row = TravelGradeAllowance.objects.filter(grade=grade, is_active=True).first()
    if not row:
        return {
            "commutation_rate": Decimal("0.00"),
            "subsistence_rate": Decimal("0.00"),
            "out_of_pocket_rate": Decimal("0.00"),
        }

    return {
        "commutation_rate": row.commutation_rate or Decimal("0.00"),
        "subsistence_rate": row.subsistence_rate or Decimal("0.00"),
        "out_of_pocket_rate": row.out_of_pocket_rate or Decimal("0.00"),
    }


TravelTravellerFormSet = modelformset_factory(
    TravelRequest._meta.get_field("travellers").related_model,
    form=TravelTravellerForm,
    extra=5,
    can_delete=False,
)


TravelTransportAssignmentFormSet = modelformset_factory(
    TravelVehicleAssignment,
    form=TravelTransportAssignmentForm,
    extra=0,
    can_delete=False,
)


def _travel_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _group_emails(group_name: str) -> list[str]:
    User = get_user_model()
    emails = []
    for user in User.objects.filter(groups__name=group_name, is_active=True).distinct():
        email = (getattr(user, "email", "") or "").strip()
        if email:
            emails.append(email)
    return sorted(set(emails))


def _queue_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([(r or "").strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    EmailQueue.objects.create(
        subject=subject,
        body=body,
        recipients=",".join(recipients),
        status="PENDING",
    )


def _queue_emails_batch(items: list[dict]) -> None:
    for item in items:
        _queue_email(item["subject"], item["body"], item.get("recipients", []))


def _travel_detail_link(request, travel):
    return request.build_absolute_uri(reverse("travel:detail", args=[travel.id]))


def _notify_transport_allocation(request, travel):
    items = []
    link = _travel_detail_link(request, travel)

    assignments = travel.vehicle_assignments.select_related("assigned_driver_user").prefetch_related(
        "traveller_links__traveller__internal_user"
    ).order_by("id")

    for assignment in assignments:
        vehicle_label = (assignment.vehicle_identifier or "Allocated vehicle").strip()
        driver_name = (
            assignment.assigned_driver_user.get_full_name()
            if assignment.assigned_driver_user and assignment.assigned_driver_user.get_full_name()
            else assignment.assigned_driver_name or "Assigned driver"
        )

        if assignment.assigned_driver_user:
            items.append(
                {
                    "subject": f"Travel Transport Allocation: {travel.reference}",
                    "body": (
                        f"You have been assigned as driver for travel {travel.reference}.\n\n"
                        f"Vehicle: {vehicle_label}\n"
                        f"Purpose: {travel.purpose_of_travel}\n"
                        f"Open travel: {link}\n"
                    ),
                    "recipients": [_travel_user_email(assignment.assigned_driver_user)],
                }
            )

        linked_travellers = [link_row.traveller for link_row in assignment.traveller_links.all()]
        for traveller in linked_travellers:
            if not traveller.internal_user:
                continue
            items.append(
                {
                    "subject": f"Travel Vehicle Allocation: {travel.reference}",
                    "body": (
                        f"You have been allocated transport for travel {travel.reference}.\n\n"
                        f"Vehicle: {vehicle_label}\n"
                        f"Driver: {driver_name}\n"
                        f"Purpose: {travel.purpose_of_travel}\n"
                        f"Open travel: {link}\n"
                    ),
                    "recipients": [_travel_user_email(traveller.internal_user)],
                }
            )

    _queue_emails_batch(items)


def _notify_hotel_bookings(request, travel):
    link = _travel_detail_link(request, travel)
    items = []

    booked_rows = travel.admin_hotel_bookings.select_related(
        "traveller__internal_user",
        "booked_hotel",
    ).filter(
        status__in=["BOOKED", "REPLACED"],
        booked_hotel__isnull=False,
    ).order_by("traveller__id", "id")

    for booking in booked_rows:
        traveller_user = getattr(booking.traveller, "internal_user", None)
        if not traveller_user:
            continue

        hotel_name = booking.booked_hotel.name
        destination_name = booking.traveller.destination.name if booking.traveller.destination else "Destination not set"

        items.append(
            {
                "subject": f"Travel Hotel Booking: {travel.reference}",
                "body": (
                    f"Your hotel has been booked for travel {travel.reference}.\n\n"
                    f"Hotel: {hotel_name}\n"
                    f"Destination: {destination_name}\n"
                    f"Nights: {booking.number_of_nights}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Open travel: {link}\n"
                ),
                "recipients": [_travel_user_email(traveller_user)],
            }
        )

    _queue_emails_batch(items)

def _notify_procurement_and_accounts_after_hotel_booking(request, travel):
    link = _travel_detail_link(request, travel)

    booked_rows = travel.admin_hotel_bookings.select_related(
        "traveller",
        "booked_hotel",
    ).filter(
        status__in=["BOOKED", "REPLACED"],
        booked_hotel__isnull=False,
    ).order_by("traveller__id", "id")

    if not booked_rows.exists():
        return

    hotel_lines = []
    for row in booked_rows:
        hotel_name = row.booked_hotel.name if row.booked_hotel else "No hotel"
        hotel_lines.append(
            f"- {row.traveller.full_name}: {hotel_name}, nights={row.number_of_nights}, total={row.total_cost}"
        )

    hotel_lines_text = "\n".join(hotel_lines)

    body_common = (
        f"Travel reference: {travel.reference}\n"
        f"Purpose: {travel.purpose_of_travel}\n"
        f"Grand Total: {travel.grand_total}\n"
        f"Open travel: {link}\n\n"
        f"Hotel lines:\n{hotel_lines_text}"
    )

    _queue_emails_batch(
        [
            {
                "subject": f"Procurement Action Needed: Hotel LPO for {travel.reference}",
                "body": (
                    "Please prepare hotel LPO arrangements for this travel.\n\n"
                    f"{body_common}"
                ),
                "recipients": _group_emails("PROCUREMENT"),
            },
            {
                "subject": f"Accounts Action Needed: Travel figures for {travel.reference}",
                "body": (
                    "Please note the hotel-booked travel figures for financial processing.\n\n"
                    f"{body_common}"
                ),
                "recipients": _group_emails("ACCOUNTS"),
            },
        ]
    )

from transport.models import (
    TransportDriver,
    TransportEmployeeProfile,
    TransportFuelSetting,
    TransportRouteDistance,
    TransportSetting,
    TransportVehicle,
)

from admin_assist.models import EmployeeHotelPreference, Hotel

def _setting_decimal(key: str, default: str = "0.00") -> Decimal:
    row = TransportSetting.objects.filter(key=key, is_active=True).first()
    if not row or row.value is None:
        return Decimal(default)
    return Decimal(str(row.value))


def _user_grade(user) -> str:
    if not user:
        return ""
    profile = getattr(user, "transport_profile", None)
    if profile and profile.grade:
        return (profile.grade.name or "").strip()
    return ""


def _user_base_destination(user):
    if not user:
        return None
    profile = getattr(user, "transport_profile", None)
    if profile and profile.base_destination:
        return profile.base_destination
    return None


def _nights_for_traveller(traveller) -> int:
    if traveller.departure_date and traveller.return_date:
        days = (traveller.return_date - traveller.departure_date).days
        return max(days, 0)
    return 0


def _fuel_rate_for_vehicle(vehicle_identifier: str) -> Decimal:
    vehicle = TransportVehicle.objects.filter(
        registration_number=vehicle_identifier,
        is_active=True,
    ).first()
    if not vehicle:
        return Decimal("0.00")

    fuel_setting = TransportFuelSetting.objects.filter(
        fuel_type=vehicle.fuel_type,
        is_active=True,
    ).first()
    if not fuel_setting or fuel_setting.litres_per_km is None:
        return Decimal("0.00")

    return Decimal(str(fuel_setting.litres_per_km))


def _fuel_price_for_vehicle(vehicle_identifier: str) -> Decimal:
    vehicle = TransportVehicle.objects.filter(
        registration_number=vehicle_identifier,
        is_active=True,
    ).first()
    if not vehicle:
        return Decimal("0.00")

    if vehicle.fuel_type == "PETROL":
        return _setting_decimal("PETROL_PRICE")
    if vehicle.fuel_type == "DIESEL":
        return _setting_decimal("DIESEL_PRICE")
    return Decimal("0.00")


def _route_distance_km(from_destination, to_name: str) -> Decimal:
    if not from_destination or not to_name:
        return Decimal("0.00")

    route = TransportRouteDistance.objects.select_related(
        "from_destination",
        "to_destination",
    ).filter(
        from_destination=from_destination,
        to_destination__name__iexact=(to_name or "").strip(),
        is_active=True,
    ).first()

    if not route or route.distance_km is None:
        return Decimal("0.00")

    return Decimal(str(route.distance_km))

def _traveller_distance_km(traveller, from_destination) -> Decimal:
    """
    Distance resolver:
    - if traveller uses custom trip, use custom distance
    - otherwise use master route distance table
    """
    if getattr(traveller, "use_custom_trip", False):
        custom_distance = getattr(traveller, "custom_distance_km", None)
        if custom_distance is None:
            return Decimal("0.00")
        return Decimal(str(custom_distance))

    return _route_distance_km(
        from_destination,
        traveller.destination.name if traveller.destination else "",
    )

def _traveller_placeholder_hotel(traveller):
    if traveller.placeholder_hotel_id:
        return traveller.placeholder_hotel

    if not traveller.internal_user:
        return None

    city = ((traveller.destination.name if traveller.destination else "") or "").strip().upper()
    if city not in {"BLANTYRE", "LILONGWE", "MZUZU"}:
        return None

    grade = _user_grade(traveller.internal_user)
    allowed_hotels = Hotel.objects.filter(
        is_active=True,
        location__iexact=city.title(),
    ).order_by("name")

    if grade:
        allowed_hotels = allowed_hotels.filter(grade_rules__grade=grade).distinct()

    pref = EmployeeHotelPreference.objects.filter(
        user=traveller.internal_user,
        city=city,
    ).first()

    if pref:
        for hotel in [pref.preferred_hotel_1, pref.preferred_hotel_2, pref.preferred_hotel_3]:
            if hotel and allowed_hotels.filter(id=hotel.id).exists():
                return hotel

    return allowed_hotels.first()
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

def _selected_hotel_for_traveller(traveller):
    booking = AdminHotelBooking.objects.select_related("booked_hotel").filter(
        traveller=traveller,
        travel_request=traveller.travel_request,
        status__in=["BOOKED", "REPLACED"],
        booked_hotel__isnull=False,
    ).first()

    if booking and booking.booked_hotel:
        return booking.booked_hotel

    return _traveller_placeholder_hotel(traveller)


def _travel_fuel_summary(travel: TravelRequest) -> dict:
    """
    Real fuel calculation rules (MERA):

    Pool car:
        litres = (distance * litres_per_km * 2) + (daily fuel allocation * nights)

    Company car:
        litres = (distance * litres_per_km * 2)

    Fuel money:
        cost = litres * fuel price

    Notes:
    - distance comes from base -> destination
    - base comes from assigned driver, or assigned officer who will drive later
    - daily fuel allocation applies to pool cars only
    """
    daily_fuel_allocation = _setting_decimal("DAILY_FUEL_ALLOCATION")
    max_passengers = _setting_decimal("MAX_PASSENGERS_PER_VEHICLE", "4")

    assignments = list(
        travel.vehicle_assignments.all().select_related("assigned_driver_user").order_by("id")
    )
    travellers = list(travel.travellers.all().order_by("id"))

    trip_fuel_pool = Decimal("0.00")
    local_fuel_pool = Decimal("0.00")
    trip_fuel_company = Decimal("0.00")
    total_fuel = Decimal("0.00")
    total_fuel_cost = Decimal("0.00")

    # -------- company car users: calculate per traveller line --------
    for traveller in travellers:
        mode = (getattr(traveller, "travel_mode", "") or "").strip().upper()
        if mode != "COMPANY_CAR":
            continue

        if not traveller.internal_user:
            continue

        from_destination = _user_base_destination(traveller.internal_user)
        distance_km = _traveller_distance_km(traveller, from_destination)
        rate_per_km = Decimal("0.00")
        fuel_price = Decimal("0.00")

        profile = getattr(traveller.internal_user, "transport_profile", None)
        if profile and profile.assigned_vehicle:
            rate_per_km = _fuel_rate_for_vehicle(profile.assigned_vehicle.registration_number)
            fuel_price = _fuel_price_for_vehicle(profile.assigned_vehicle.registration_number)

        litres = ((distance_km * Decimal("2")) / rate_per_km).quantize(Decimal("0.01")) if rate_per_km > 0 else Decimal("0.00")
        cost = (litres * fuel_price).quantize(Decimal("0.01"))

        trip_fuel_company += litres
        total_fuel += litres
        total_fuel_cost += cost

    # -------- draft-stage fallback for pool vehicles with no assignments yet --------
    if not assignments:
        from_destination = None

        if travel.team_leader:
            from_destination = _user_base_destination(travel.team_leader)

        if not from_destination and travel.creator:
            from_destination = _user_base_destination(travel.creator)

        fallback_vehicle = TransportVehicle.objects.filter(
            is_active=True,
            assignment_type="POOL_CAR",
        ).order_by("id").first()

        if fallback_vehicle and from_destination:
            km_per_litre = _fuel_rate_for_vehicle(fallback_vehicle.registration_number)
            fuel_price = _fuel_price_for_vehicle(fallback_vehicle.registration_number)

            fallback_travellers = [
                t for t in travellers
                if (t.travel_mode or "").strip().upper() == "PRIVATE_CAR"
            ]

            if km_per_litre and km_per_litre > 0 and fallback_travellers:
                vehicle_data = _travel_vehicle_summary(travel)
                vehicles_required = vehicle_data["vehicles_required"] or 0

                destination_groups = {}
                for traveller in fallback_travellers:
                    dest_name = traveller.destination.name if traveller.destination else ""
                    if not dest_name:
                        continue
                    key = dest_name.strip().upper()
                    destination_groups.setdefault(key, []).append(traveller)

                fallback_trip_litres = Decimal("0.00")
                fallback_local_litres = Decimal("0.00")

                for _, grouped_travellers in destination_groups.items():
                    sample = grouped_travellers[0]
                    distance_km = _traveller_distance_km(sample, from_destination)
                    group_vehicle_count = (len(grouped_travellers) + 2) // 3
                    if group_vehicle_count <= 0:
                        continue

                    trip_litres_per_vehicle = ((distance_km * Decimal("2")) / km_per_litre).quantize(Decimal("0.01")) if km_per_litre > 0 else Decimal("0.00")
                    fallback_trip_litres += (trip_litres_per_vehicle * group_vehicle_count).quantize(Decimal("0.01"))

                    max_nights = max(_nights_for_traveller(t) for t in grouped_travellers)
                    local_litres_per_vehicle = (daily_fuel_allocation * Decimal(str(max_nights))).quantize(Decimal("0.01"))
                    fallback_local_litres += (local_litres_per_vehicle * group_vehicle_count).quantize(Decimal("0.01"))

                fallback_total_litres = (fallback_trip_litres + fallback_local_litres).quantize(Decimal("0.01"))
                fallback_total_cost = (fallback_total_litres * fuel_price).quantize(Decimal("0.01"))

                trip_fuel_pool += fallback_trip_litres
                local_fuel_pool += fallback_local_litres
                total_fuel += fallback_total_litres
                total_fuel_cost += fallback_total_cost

    # -------- pool vehicles: calculate from assignments --------
    for assignment in assignments:
        vehicle_identifier = (assignment.vehicle_identifier or "").strip()
        if not vehicle_identifier:
            continue

        rate_per_km = _fuel_rate_for_vehicle(vehicle_identifier)
        fuel_price = _fuel_price_for_vehicle(vehicle_identifier)

        driver_user = assignment.assigned_driver_user
        from_destination = _user_base_destination(driver_user) if driver_user else None

        if not from_destination and travel.team_leader:
            from_destination = _user_base_destination(travel.team_leader)

        if not from_destination and travel.creator:
            from_destination = _user_base_destination(travel.creator)

        linked_travellers = [link.traveller for link in assignment.traveller_links.select_related("traveller").all()]
        if not linked_travellers:
            linked_travellers = [t for t in travellers if (t.travel_mode or "").strip().upper() != "COMPANY_CAR"]

        assignment_trip_litres = Decimal("0.00")
        assignment_local_litres = Decimal("0.00")

        for traveller in linked_travellers:
            distance_km = _traveller_distance_km(traveller, from_destination)
            nights = Decimal(str(_nights_for_traveller(traveller)))

            trip_litres = ((distance_km * Decimal("2")) / rate_per_km).quantize(Decimal("0.01")) if rate_per_km > 0 else Decimal("0.00")
            local_litres = (daily_fuel_allocation * nights).quantize(Decimal("0.01"))

            assignment_trip_litres += trip_litres
            assignment_local_litres += local_litres

        assignment_total_litres = (assignment_trip_litres + assignment_local_litres).quantize(Decimal("0.01"))
        assignment_total_cost = (assignment_total_litres * fuel_price).quantize(Decimal("0.01"))

        assignment.trip_fuel_litres = assignment_trip_litres
        assignment.local_running_litres = assignment_local_litres
        assignment.total_fuel_litres = assignment_total_litres
        assignment.save(update_fields=["trip_fuel_litres", "local_running_litres", "total_fuel_litres", "updated_at"])

        trip_fuel_pool += assignment_trip_litres
        local_fuel_pool += assignment_local_litres
        total_fuel += assignment_total_litres
        total_fuel_cost += assignment_total_cost

    return {
        "trip_fuel_pool": trip_fuel_pool.quantize(Decimal("0.01")),
        "local_fuel_pool": local_fuel_pool.quantize(Decimal("0.01")),
        "trip_fuel_company": trip_fuel_company.quantize(Decimal("0.01")),
        "total_fuel": total_fuel.quantize(Decimal("0.01")),
        "total_fuel_cost": total_fuel_cost.quantize(Decimal("0.01")),
        "max_passengers_per_vehicle": max_passengers,
    }

def _travel_cost_summary(travel: TravelRequest) -> dict:
    """
    Full travel costing summary:

    - allowance totals by type
    - hotel placeholder totals
    - fuel totals
    - grand total
    """
    total_commutation = Decimal("0.00")
    total_subsistence = Decimal("0.00")
    total_out_of_pocket = Decimal("0.00")
    total_bnb = Decimal("0.00")
    total_hotel_cost = Decimal("0.00")
    conference_cost = Decimal("0.00")

    for traveller in travel.travellers.all().select_related("internal_user", "placeholder_hotel").order_by("id"):
        nights = Decimal(str(_nights_for_traveller(traveller)))
        allowance_type = (getattr(traveller, "allowance_type", "") or "").strip().upper()

        grade = ""
        if traveller.internal_user:
            grade = _user_grade(traveller.internal_user)
        elif traveller.grade:
            grade = (traveller.grade or "").strip()

        rates = _grade_rates(grade)

        if allowance_type == "COMMUTATION":
            line_amount = (rates["commutation_rate"] * nights).quantize(Decimal("0.01"))
            total_commutation += line_amount
            traveller.commutation_rate = rates["commutation_rate"]
            traveller.subsistence_rate = Decimal("0.00")
            traveller.out_of_pocket_rate = Decimal("0.00")
            traveller.total_commutation = line_amount
            traveller.total_subsistence = Decimal("0.00")
            traveller.total_out_of_pocket = Decimal("0.00")
            traveller.line_total = line_amount

        elif allowance_type == "SUBSISTENCE":
            line_amount = (rates["subsistence_rate"] * nights).quantize(Decimal("0.01"))
            total_subsistence += line_amount
            traveller.commutation_rate = Decimal("0.00")
            traveller.subsistence_rate = rates["subsistence_rate"]
            traveller.out_of_pocket_rate = Decimal("0.00")
            traveller.total_commutation = Decimal("0.00")
            traveller.total_subsistence = line_amount
            traveller.total_out_of_pocket = Decimal("0.00")
            traveller.line_total = line_amount
            traveller.placeholder_hotel = None

        elif allowance_type == "OUT_OF_POCKET":
            line_amount = (rates["out_of_pocket_rate"] * nights).quantize(Decimal("0.01"))
            total_out_of_pocket += line_amount
            traveller.commutation_rate = Decimal("0.00")
            traveller.subsistence_rate = Decimal("0.00")
            traveller.out_of_pocket_rate = rates["out_of_pocket_rate"]
            traveller.total_commutation = Decimal("0.00")
            traveller.total_subsistence = Decimal("0.00")
            traveller.total_out_of_pocket = line_amount
            traveller.line_total = line_amount

            hotel = _selected_hotel_for_traveller(traveller)
            if hotel and hotel.price_per_night is not None:
                if not traveller.placeholder_hotel_id:
                    traveller.placeholder_hotel = _traveller_placeholder_hotel(traveller)
                total_hotel_cost += (Decimal(str(hotel.price_per_night)) * nights).quantize(Decimal("0.01"))

        elif allowance_type == "BNB":
            bnb_row = TravelGradeAllowance.objects.filter(grade=grade, is_active=True).first()
            bnb_rate = Decimal(str(bnb_row.bnb_rate)) if bnb_row and bnb_row.bnb_rate is not None else Decimal("0.00")
            line_amount = (bnb_rate * nights).quantize(Decimal("0.01"))
            total_bnb += line_amount
            traveller.commutation_rate = Decimal("0.00")
            traveller.subsistence_rate = Decimal("0.00")
            traveller.out_of_pocket_rate = Decimal("0.00")
            traveller.total_commutation = Decimal("0.00")
            traveller.total_subsistence = Decimal("0.00")
            traveller.total_out_of_pocket = Decimal("0.00")
            traveller.line_total = line_amount

            hotel = _selected_hotel_for_traveller(traveller)
            if hotel and hotel.price_per_night is not None:
                if not traveller.placeholder_hotel_id:
                    traveller.placeholder_hotel = _traveller_placeholder_hotel(traveller)
                total_hotel_cost += (Decimal(str(hotel.price_per_night)) * nights).quantize(Decimal("0.01"))

        traveller.save(
            update_fields=[
                "placeholder_hotel",
                "commutation_rate",
                "subsistence_rate",
                "out_of_pocket_rate",
                "total_commutation",
                "total_subsistence",
                "total_out_of_pocket",
                "line_total",
            ]
        )

    conference_obj = getattr(travel, "admin_conference_cost", None)
    if conference_obj:
        if conference_obj.status == "FINALIZED" and conference_obj.actual_cost:
            conference_cost = Decimal(str(conference_obj.actual_cost)).quantize(Decimal("0.01"))
        elif conference_obj.estimated_cost:
            conference_cost = Decimal(str(conference_obj.estimated_cost)).quantize(Decimal("0.01"))

    fuel_data = _travel_fuel_summary(travel)
    total_allowances = (
        total_commutation + total_subsistence + total_out_of_pocket + total_bnb
    ).quantize(Decimal("0.01"))
    grand_total = (total_allowances + total_hotel_cost + conference_cost + fuel_data["total_fuel_cost"]).quantize(Decimal("0.01"))

    return {
        "total_commutation": total_commutation.quantize(Decimal("0.01")),
        "total_subsistence": total_subsistence.quantize(Decimal("0.01")),
        "total_out_of_pocket": total_out_of_pocket.quantize(Decimal("0.01")),
        "total_bnb": total_bnb.quantize(Decimal("0.01")),
        "total_allowances": total_allowances,
        "total_hotel_cost": total_hotel_cost.quantize(Decimal("0.01")),
        "conference_cost": conference_cost.quantize(Decimal("0.01")),
        "fuel_total_litres": fuel_data["total_fuel"],
        "fuel_total_cost": fuel_data["total_fuel_cost"],
        "grand_total": grand_total,
    }

def _auto_allocate_transport(travel):
    """
    Create transport execution assignments after approval.

    Rules:
    - COMPANY_CAR travellers get their assigned vehicle auto-populated
    - those rows are not pool vehicles
    - pool passengers get placeholder pool vehicle rows
    - travellers are linked to their assigned vehicle rows
    """
    from .models import TravelVehicleAssignment, TravelTravellerVehicleAssignment

    if travel.vehicle_assignments.exists():
        return

    travellers = list(travel.travellers.select_related("internal_user__transport_profile__assigned_vehicle").all().order_by("id"))
    vehicle_data = _travel_vehicle_summary(travel)
    vehicles_required = vehicle_data["vehicles_required"]

    created_assignments = []

    # 1. Create actual company-car assignments per traveller
    for traveller in travellers:
        mode = (getattr(traveller, "travel_mode", "") or "").strip().upper()
        if mode != "COMPANY_CAR":
            continue

        assigned_vehicle = None
        if traveller.internal_user:
            profile = getattr(traveller.internal_user, "transport_profile", None)
            if profile:
                assigned_vehicle = profile.assigned_vehicle

        if assigned_vehicle:
            assignment = TravelVehicleAssignment.objects.create(
                travel_request=travel,
                vehicle_identifier=assigned_vehicle.registration_number,
                vehicle_type=assigned_vehicle.assignment_type,
                is_pool_vehicle=False,
                assigned_driver_name="",
                trip_fuel_litres=Decimal("0.00"),
                local_running_litres=Decimal("0.00"),
                total_fuel_litres=Decimal("0.00"),
            )
            TravelTravellerVehicleAssignment.objects.create(
                travel_vehicle_assignment=assignment,
                traveller=traveller,
            )
            created_assignments.append(assignment)

    # 2. Create pool placeholder rows for remaining pool passengers
    pool_assignments = []
    for i in range(1, vehicles_required + 1):
        assignment = TravelVehicleAssignment.objects.create(
            travel_request=travel,
            vehicle_identifier=f"POOL-{i}",
            vehicle_type="POOL",
            is_pool_vehicle=True,
            assigned_driver_name=f"Driver {i}",
            trip_fuel_litres=Decimal("0.00"),
            local_running_litres=Decimal("0.00"),
            total_fuel_litres=Decimal("0.00"),
        )
        pool_assignments.append(assignment)
        created_assignments.append(assignment)

    # 3. Link pool passengers to pool assignments (up to 3 passengers per pool vehicle)
    pool_travellers = [
        t for t in travellers
        if ((getattr(t, "travel_mode", "") or "").strip().upper() != "COMPANY_CAR")
    ]

    for idx, traveller in enumerate(pool_travellers):
        if not pool_assignments:
            break
        assignment = pool_assignments[idx // 3]
        TravelTravellerVehicleAssignment.objects.create(
            travel_vehicle_assignment=assignment,
            traveller=traveller,
        )

def _auto_create_admin_hotel_bookings(travel):
    eligible_allowances = {"OUT_OF_POCKET", "BNB"}

    for traveller in travel.travellers.select_related("placeholder_hotel").all().order_by("id"):
        allowance_type = ((traveller.allowance_type or "")).strip().upper()
        nights = _nights_for_traveller(traveller)

        if allowance_type not in eligible_allowances or nights <= 0:
            AdminHotelBooking.objects.filter(
                travel_request=travel,
                traveller=traveller,
            ).delete()
            continue

        placeholder_hotel = traveller.placeholder_hotel or _traveller_placeholder_hotel(traveller)
        price_per_night = Decimal("0.00")
        if placeholder_hotel and placeholder_hotel.price_per_night is not None:
            price_per_night = Decimal(str(placeholder_hotel.price_per_night)).quantize(Decimal("0.01"))

        total_cost = (price_per_night * Decimal(str(nights))).quantize(Decimal("0.01"))

        booking, created = AdminHotelBooking.objects.get_or_create(
            travel_request=travel,
            traveller=traveller,
            defaults={
                "placeholder_hotel": placeholder_hotel,
                "booked_hotel": None,
                "price_per_night": price_per_night,
                "number_of_nights": nights,
                "total_cost": total_cost,
                "status": "PENDING",
                "booking_comment": "",
            },
        )

        if not created:
            update_fields = []
            if booking.placeholder_hotel_id != (placeholder_hotel.id if placeholder_hotel else None):
                booking.placeholder_hotel = placeholder_hotel
                update_fields.append("placeholder_hotel")
            if booking.number_of_nights != nights:
                booking.number_of_nights = nights
                update_fields.append("number_of_nights")
            if booking.status == "PENDING":
                if booking.price_per_night != price_per_night:
                    booking.price_per_night = price_per_night
                    update_fields.append("price_per_night")
                if booking.total_cost != total_cost:
                    booking.total_cost = total_cost
                    update_fields.append("total_cost")
            if update_fields:
                update_fields.append("updated_at")
                booking.save(update_fields=update_fields)


def _auto_create_attendance_register(travel):
    """
    Create attendance register after approval.

    - One register per travel
    - Copies all travellers into attendance lines
    - Safe: does nothing if already exists
    """
    from admin_assist.models import AttendanceRegister, AttendanceRegisterLine

    # Prevent duplicates
    if AttendanceRegister.objects.filter(travel_request=travel).exists():
        return

    # Create register
    register = AttendanceRegister.objects.create(
        travel_request=travel,
        status="PENDING",
    )

    lines = []

    for traveller in travel.travellers.all():
        lines.append(
            AttendanceRegisterLine(
                register=register,
                internal_user=traveller.internal_user,
                full_name=traveller.full_name,
                grade=traveller.grade,
                email=getattr(traveller.internal_user, "email", "") if traveller.internal_user else "",
                is_external=traveller.is_external,
                attended=False,
            )
        )

    if lines:
        AttendanceRegisterLine.objects.bulk_create(lines)

def _get_default_travel_endorser():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True, groups__name="TRAVEL_ENDORSER")
        .distinct()
        .order_by("first_name", "last_name", "username")
        .first()
    )


def _get_default_travel_approver():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True, groups__name="TRAVEL_APPROVER")
        .distinct()
        .order_by("first_name", "last_name", "username")
        .first()
    )

def _travel_endorser_group_name_for_user(user):
    department_code = get_user_department_code(user)
    return f"{department_code}_TRAVEL_ENDORSER"


def _users_in_group(group_name: str):
    User = get_user_model()
    return User.objects.filter(
        is_active=True,
        groups__name=group_name,
    ).distinct().order_by("first_name", "last_name", "username")

def _get_travel_endorser_for_request(travel):
    """
    NEW LOGIC:
    - Determine department from creator
    - Build group name: ICT_TRAVEL_ENDORSER, HR_TRAVEL_ENDORSER, etc.
    - Save it on travel
    - Return ONE fallback user (first in group) for compatibility
    """

    # 1. Determine department group
    group_name = _travel_endorser_group_name_for_user(travel.creator)
    travel.endorser_group = group_name

    # 2. Get users in that group
    users = _users_in_group(group_name)

    if users.exists():
        return users.first()  # fallback for current_holder

    # fallback if no department group exists
    from django.contrib.auth.models import Group
    try:
        group = Group.objects.get(name="TRAVEL_ENDORSER")
        users = users.model.objects.filter(groups=group, is_active=True)
        if users.exists():
            return users.first()
    except Group.DoesNotExist:
        pass

    return None

def _recalculate_travel_totals(travel: TravelRequest) -> None:
    vehicle_data = _travel_vehicle_summary(travel)
    cost_data = _travel_cost_summary(travel)
    fuel_data = _travel_fuel_summary(travel)

    travel.total_commutation = cost_data["total_commutation"]
    travel.total_subsistence = cost_data["total_subsistence"]
    travel.total_out_of_pocket = cost_data["total_out_of_pocket"]
    travel.total_bnb = cost_data["total_bnb"]

    travel.company_car_users = vehicle_data["company_car_users"]
    travel.pool_passengers = vehicle_data["pool_passengers"]
    travel.vehicles_required = vehicle_data["vehicles_required"]
    travel.drivers_required = vehicle_data["drivers_required"]

    travel.estimated_trip_fuel_litres = (
        fuel_data["trip_fuel_pool"] + fuel_data["trip_fuel_company"]
    ).quantize(Decimal("0.01"))
    travel.estimated_local_running_litres = fuel_data["local_fuel_pool"].quantize(Decimal("0.01"))
    travel.estimated_total_fuel_litres = fuel_data["total_fuel"].quantize(Decimal("0.01"))

    travel.estimated_transport_cost = cost_data["fuel_total_cost"]
    travel.grand_total = cost_data["grand_total"]

def _save_travellers_from_formset(travel: TravelRequest, traveller_formset) -> None:
    TravelTraveller = TravelRequest._meta.get_field("travellers").related_model

    existing_ids = set(
        travel.travellers.values_list("id", flat=True)
    )
    kept_ids = set()

    for traveller_form in traveller_formset:
        if not hasattr(traveller_form, "cleaned_data"):
            continue
        if not traveller_form.cleaned_data:
            continue

        internal_user = traveller_form.cleaned_data.get("internal_user")
        full_name = (traveller_form.cleaned_data.get("full_name") or "").strip()

        # Skip completely empty rows (important fix)
        if not any([
            internal_user,
            full_name,
            traveller_form.cleaned_data.get("departure_date"),
            traveller_form.cleaned_data.get("return_date"),
            traveller_form.cleaned_data.get("destination"),
        ]):
            continue

        instance = traveller_form.save(commit=False)

        is_external = bool(traveller_form.cleaned_data.get("is_external"))

        if is_external:
            if not full_name:
                continue
            instance.internal_user = None
            instance.full_name = full_name
        else:
            if not internal_user:
                continue
            instance.internal_user = internal_user
            instance.full_name = internal_user.get_full_name() or internal_user.username

        instance.travel_request = travel
        instance.is_external = is_external

        if instance.internal_user:
            instance.grade = getattr(instance.internal_user, "grade", "") or ""
        else:
            instance.grade = ""

        if instance.departure_date and instance.return_date:
            nights = (instance.return_date - instance.departure_date).days
        else:
            nights = 0

        if instance.is_external:
            instance.allowance_type = ""
            instance.commutation_rate = Decimal("0.00")
            instance.subsistence_rate = Decimal("0.00")
            instance.out_of_pocket_rate = Decimal("0.00")
            instance.total_commutation = Decimal("0.00")
            instance.total_subsistence = Decimal("0.00")
            instance.total_out_of_pocket = Decimal("0.00")
            instance.line_total = Decimal("0.00")
        else:
            instance.external_allowance_type = ""
            instance.t_and_t_category = ""
            instance.total_commutation = instance.commutation_rate or Decimal("0.00")
            instance.total_subsistence = (instance.subsistence_rate or Decimal("0.00")) * nights
            instance.total_out_of_pocket = (instance.out_of_pocket_rate or Decimal("0.00")) * nights
            instance.line_total = (
                (instance.total_commutation or Decimal("0.00"))
                + (instance.total_subsistence or Decimal("0.00"))
                + (instance.total_out_of_pocket or Decimal("0.00"))
            )

        instance.save()
        kept_ids.add(instance.id)

    remove_ids = existing_ids - kept_ids
    if remove_ids:
        TravelTraveller.objects.filter(id__in=remove_ids).delete()

    _recalculate_travel_totals(travel)
    travel.save(
        update_fields=[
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
    )


@login_required
def travel_list(request):
    is_endorser = request.user.groups.filter(name__endswith="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()

    if is_endorser:
        user_group_names = list(request.user.groups.values_list("name", flat=True))
        needs_action = TravelRequest.objects.filter(
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        ).filter(
            models.Q(current_holder=request.user) |
            models.Q(endorser_group__in=user_group_names)
        )

    elif is_approver:
        needs_action = TravelRequest.objects.filter(
            current_holder=request.user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        )
    else:
        needs_action = TravelRequest.objects.none()

    actioned = TravelRequest.objects.filter(
        actions__action_by=request.user,
        status__in=["APPROVED", "REJECTED", "CANCELLED"],
    ).distinct()

    my_travels = TravelRequest.objects.filter(creator=request.user)

    my_in_progress = my_travels.exclude(
        status__in=["APPROVED", "REJECTED", "CANCELLED"]
    )

    my_completed = my_travels.filter(
        status__in=["APPROVED", "REJECTED", "CANCELLED"]
    )

    context = {
        "is_endorser": is_endorser,
        "is_approver": is_approver,
        "needs_action": needs_action.select_related(
            "memo",
            "creator",
            "current_holder",
            "team_leader",
        ).order_by("-created_at"),
        "actioned": actioned.select_related(
            "memo",
            "creator",
            "current_holder",
            "team_leader",
        ).order_by("-updated_at"),
        "my_in_progress": my_in_progress.select_related(
            "memo",
            "current_holder",
            "team_leader",
        ).order_by("-created_at"),
        "my_completed": my_completed.select_related(
            "memo",
            "current_holder",
            "team_leader",
        ).order_by("-updated_at"),
    }

    return render(request, "travel/list.html", context)


@login_required
def travel_create(request):
    memo_id = request.GET.get("memo_id") or request.POST.get("memo_id")
    memo = None

    if memo_id:
        memo = get_object_or_404(
            Memo.objects.select_related("creator", "memo_type", "through_user"),
            pk=memo_id,
        )

        memo_type_code = getattr(memo.memo_type, "code", "") if memo.memo_type else ""
        if memo.status != "APPROVED" or memo_type_code != "TRAVEL_REQUEST":
            messages.error(request, "This memo is not an approved travel memo.")
            return redirect("memo:detail", memo_id=memo.id)

        existing = TravelRequest.objects.filter(memo=memo).first()
        if existing:
            if existing.status == "DRAFT" and existing.creator_id == request.user.id:
                messages.info(request, f"Travel request {existing.reference} already exists as draft.")
                return redirect("travel:edit", travel_id=existing.id)
            if existing.status == "AMENDMENTS_REQUESTED" and existing.current_holder_id == request.user.id:
                messages.info(request, f"Travel request {existing.reference} is awaiting your amendments.")
                return redirect("travel:edit", travel_id=existing.id)
            messages.info(request, f"Travel request {existing.reference} already exists for this memo.")
            return redirect("travel:detail", travel_id=existing.id)

    if request.method == "POST":
        form = TravelRequestForm(request.POST)
        traveller_formset = TravelTravellerFormSet(
            request.POST,
            queryset=TravelRequest._meta.get_field("travellers").related_model.objects.none(),
            prefix="travellers",
        )
        external_traveller_formset = TravelTravellerFormSet(
            request.POST,
            queryset=TravelRequest._meta.get_field("travellers").related_model.objects.none(),
            prefix="external_travellers",
        )
        print("DEBUG POST travellers-4:", request.POST.get("travellers-4-departure_date"), request.POST.get("travellers-4-return_date"), request.POST.get("travellers-4-internal_user"), request.POST.get("travellers-4-destination"))

        form_ok = form.is_valid()
        traveller_ok = traveller_formset.is_valid()
        external_ok = external_traveller_formset.is_valid()

        if not (form_ok and traveller_ok and external_ok):
            print("DEBUG travel_create form.errors =", form.errors)
            print("DEBUG travel_create traveller_formset.non_form_errors =", traveller_formset.non_form_errors())
            print("DEBUG travel_create traveller_formset.errors =", traveller_formset.errors)
            print("DEBUG travel_create external_traveller_formset.non_form_errors =", external_traveller_formset.non_form_errors())
            print("DEBUG travel_create external_traveller_formset.errors =", external_traveller_formset.errors)

        if form_ok and traveller_ok and external_ok:
            travel = form.save(commit=False)
            if memo:
                travel.memo = memo

            if memo and memo.filing_index_id:
                reference, travel_number = build_travel_reference(memo.filing_index)
                travel.reference = reference
                travel.travel_number = travel_number
            else:
                travel.reference = f"Travel/UNFILED/{TravelRequest.objects.count() + 1}"
                travel.travel_number = TravelRequest.objects.count() + 1

            travel.creator = request.user
            travel.current_holder = request.user

            if travel.team_leader:
                travel.team_leader_name = travel.team_leader.get_full_name() or travel.team_leader.username

            if not travel.signature_name:
                travel.signature_name = (memo.signature_name if memo else "") or request.user.get_full_name() or request.user.username

            action_type = (request.POST.get("action_type") or "draft").strip().lower()

            if action_type == "submit":
                selected_endorser = _get_travel_endorser_for_request(travel)
                if selected_endorser is None:
                    form.add_error(None, "No travel endorser is configured in TRAVEL_ENDORSER.")
                else:
                    travel.status = "SUBMITTED"
                    travel.current_holder = selected_endorser
            elif action_type == "cancel":
                travel.status = "CANCELLED"
                travel.current_holder = None
            else:
                travel.status = "DRAFT"

            if not form.errors:
                travel.save()
                _save_travellers_from_formset(travel, list(traveller_formset.forms) + list(external_traveller_formset.forms))

                estimated_conference_raw = (request.POST.get("estimated_conference_cost") or "").strip()
                conference_estimate_comment = (request.POST.get("conference_estimate_comment") or "").strip()

                conference_obj, _ = AdminConferenceCost.objects.get_or_create(
                    travel_request=travel,
                    defaults={
                        "estimated_cost": Decimal("0.00"),
                        "actual_cost": Decimal("0.00"),
                        "status": "PENDING_ESTIMATE",
                    },
                )

                if estimated_conference_raw:
                    conference_obj.estimated_cost = Decimal(estimated_conference_raw.replace(",", "").strip())
                    conference_obj.estimate_comment = conference_estimate_comment
                    conference_obj.estimated_by = request.user
                    conference_obj.estimated_at = timezone.now()

                    if conference_obj.status == "PENDING_ESTIMATE":
                        conference_obj.status = "AWAITING_ACTUAL"

                    conference_obj.save(
                        update_fields=[
                            "estimated_cost",
                            "estimate_comment",
                            "estimated_by",
                            "estimated_at",
                            "status",
                            "updated_at",
                        ]
                    )

                TravelAction.objects.create(
                    travel_request=travel,
                    action="SUBMIT" if action_type == "submit" else ("REJECT" if action_type == "cancel" else "DRAFT_SAVE"),
                    action_by=request.user,
                    from_user=request.user,
                    to_user=travel.current_holder if action_type == "submit" else None,
                    comment=(
                        "Travel submitted to endorser"
                        if action_type == "submit"
                        else ("Travel cancelled by creator" if action_type == "cancel" else "Draft saved")
                    ),
                )
                if action_type == "submit":
                    subject, body = build_workflow_email(
                        workflow_type="Travel",
                        reference=travel.reference,
                        action_label="Submitted",
                        recipient_name=travel.current_holder.get_full_name() or travel.current_holder.username,
                        subject_text=travel.purpose_of_travel,
                        status_text=travel.status,
                        required_action="Review and endorse the travel request.",
                        link=_travel_detail_link(request, travel),
                        extra_lines=[
                            f"Memo Reference: {travel.memo.reference if travel.memo else '—'}",
                            f"Submitted By: {travel.creator.get_full_name() or travel.creator.username}",
                        ],
                    )

                    _queue_email(
                        subject=subject,
                        body=body,
                        recipients=[_travel_user_email(travel.current_holder)],
                    )

                    messages.success(request, f"Travel request {travel.reference} submitted successfully.")
                    return redirect("travel:list")

                if action_type == "cancel":
                    messages.warning(request, f"Travel request {travel.reference} cancelled.")
                    return redirect("travel:list")

                messages.success(request, f"Travel request {travel.reference} saved successfully.")
                return redirect("travel:edit", travel_id=travel.id)
    else:
        initial = {
            "purpose_of_travel": memo.subject if memo else "",
            "signature_name": (memo.signature_name if memo else "") or request.user.get_full_name() or request.user.username,
        }
        form = TravelRequestForm(initial=initial)
        traveller_formset = TravelTravellerFormSet(
            queryset=TravelRequest._meta.get_field("travellers").related_model.objects.none(),
            prefix="travellers",
        )
        external_initial = [{"is_external": True} for _ in range(5)]
        external_traveller_formset = TravelTravellerFormSet(
            queryset=TravelRequest._meta.get_field("travellers").related_model.objects.none(),
            prefix="external_travellers",
            initial=external_initial,
        )

    preview_reference = None
    if memo and memo.filing_index_id:
        preview_reference, _ = build_travel_reference(memo.filing_index)

    conference_cost_obj = None

    return render(
        request,
        "travel/create.html",
        {
            "form": form,
            "memo": memo,
            "traveller_formset": traveller_formset,
            "external_traveller_formset": external_traveller_formset,
            "preview_reference": preview_reference,
            "conference_cost_obj": conference_cost_obj,
        },
    )


@login_required
def travel_detail(request, travel_id):
    travel = get_object_or_404(
        TravelRequest.objects.select_related("memo", "creator", "team_leader", "current_holder"),
        pk=travel_id,
    )

    if travel.status == "DRAFT" and travel.creator_id == request.user.id:
        return redirect("travel:edit", travel_id=travel.id)

    if travel.status == "AMENDMENTS_REQUESTED":
        allowed_editor_id = travel.creator_id
        if travel.current_holder_id and travel.current_holder_id != travel.creator_id:
            allowed_editor_id = travel.current_holder_id
        if request.user.id == allowed_editor_id:
            return redirect("travel:edit", travel_id=travel.id)

    actions = travel.actions.exclude(action="DRAFT_SAVE").select_related(
        "action_by",
        "from_user",
        "to_user",
    ).order_by("created_at")

    is_endorser = request.user.groups.filter(name__endswith="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()
    is_transport_officer = request.user.groups.filter(name="HR_TRANSPORT").exists()
    is_admin_assist = request.user.groups.filter(name="HR_ADMIN_ASSIST").exists()
    is_current_holder = travel.current_holder_id == request.user.id if travel.current_holder_id else False

    assignment_queryset = travel.vehicle_assignments.select_related(
        "assigned_driver_user"
    ).order_by("id")

    can_endorse = is_current_holder and is_endorser and travel.status == "SUBMITTED"
    can_request_changes = is_current_holder and (
        (is_endorser and travel.status == "SUBMITTED")
        or (is_approver and travel.status == "ENDORSED")
    )
    can_reject = can_request_changes
    can_approve = is_current_holder and is_approver and travel.status == "ENDORSED"

    if travel.status == "SUBMITTED":
        next_step_label = "Awaiting endorser action"
    elif travel.status == "ENDORSED":
        next_step_label = "Awaiting approver action"
    elif travel.status == "AMENDMENTS_REQUESTED":
        if travel.current_holder_id == travel.creator_id:
            next_step_label = "Awaiting creator amendments"
        else:
            next_step_label = "Awaiting endorser amendments"
    elif travel.status == "APPROVED":
        next_step_label = "Workflow complete"
    elif travel.status == "REJECTED":
        next_step_label = "Workflow ended - request rejected"
    elif travel.status == "CANCELLED":
        next_step_label = "Workflow ended - request cancelled"
    else:
        next_step_label = travel.get_status_display()

    if request.method == "POST" and request.POST.get("form_name") == "transport_assignment":
        if not (is_transport_officer and travel.status == "APPROVED"):
            messages.error(request, "You are not allowed to update transport assignments for this travel request.")
            return redirect("travel:detail", travel_id=travel.id)

        assignment_formset = TravelTransportAssignmentFormSet(
            request.POST,
            queryset=assignment_queryset,
            prefix="assignments",
        )
        vehicle_summary = _travel_vehicle_summary(travel)

        if vehicle_summary["pool_passengers"] == 0:
            messages.error(
                request,
                "This travel has no pool passengers. Pool vehicle assignment is not allowed.",
            )
            return redirect("travel:detail", travel_id=travel.id)

        if assignment_formset.is_valid():
            saved_rows = 0
            TravelTravellerVehicleAssignment.objects.filter(
                travel_vehicle_assignment__travel_request=travel,
                travel_vehicle_assignment__is_pool_vehicle=True,
            ).delete()

            pool_travellers = list(
                travel.travellers.exclude(travel_mode="COMPANY_CAR").order_by("id")
            )

            for form in assignment_formset:
                if not hasattr(form, "cleaned_data") or not form.cleaned_data:
                    continue

                instance = form.save(commit=False)
                instance.travel_request = travel
                vehicle_identifier = (form.cleaned_data.get("vehicle_identifier") or "").strip()
                vehicle_type = form.cleaned_data.get("vehicle_type") or ""
                assigned_driver_user = form.cleaned_data.get("assigned_driver_user")
                assigned_driver_name = form.cleaned_data.get("assigned_driver_name") or ""

                instance.vehicle_identifier = vehicle_identifier
                instance.vehicle_type = vehicle_type
                instance.assigned_driver_user = assigned_driver_user
                instance.assigned_driver_name = assigned_driver_name
                instance.save()

                if instance.is_pool_vehicle and assigned_driver_user and vehicle_identifier:
                    for traveller in pool_travellers:
                        TravelTravellerVehicleAssignment.objects.create(
                            travel_vehicle_assignment=instance,
                            traveller=traveller,
                        )

                saved_rows += 1

            messages.success(request, f"Transport assignments updated successfully for {saved_rows} vehicle slot(s).")

            # Notify drivers and travellers about transport allocation
            _notify_transport_allocation(request, travel)

            return redirect("travel:detail", travel_id=travel.id)
        else:
            messages.error(request, "Please correct the transport assignment errors below.")

    elif request.method == "POST" and request.POST.get("form_name") == "admin_hotel_booking":
        if not (is_admin_assist and travel.status == "APPROVED"):
            messages.error(request, "You are not allowed to update hotel bookings for this travel request.")
            return redirect("travel:detail", travel_id=travel.id)

        updated_rows = 0
        bookings = travel.admin_hotel_bookings.select_related("traveller", "placeholder_hotel", "booked_hotel").order_by("traveller__id", "id")

        estimated_conference_raw = (request.POST.get("estimated_conference_cost") or "").strip()
        actual_conference_raw = (request.POST.get("actual_conference_cost") or "").strip()
        conference_estimate_comment = (request.POST.get("conference_estimate_comment") or "").strip()
        conference_actual_comment = (request.POST.get("conference_actual_comment") or "").strip()

        def _to_decimal(value: str) -> Decimal:
            if not value:
                return Decimal("0.00")
            return Decimal(value.replace(",", "").strip())

        estimated_conference_cost = _to_decimal(estimated_conference_raw)
        actual_conference_cost = _to_decimal(actual_conference_raw)

        conference_obj, _ = AdminConferenceCost.objects.get_or_create(
            travel_request=travel,
            defaults={
                "estimated_cost": Decimal("0.00"),
                "actual_cost": Decimal("0.00"),
                "status": "PENDING_ESTIMATE",
            },
        )

        if estimated_conference_cost > 0 and conference_obj.status == "PENDING_ESTIMATE":
            conference_obj.estimated_cost = estimated_conference_cost
            conference_obj.estimate_comment = conference_estimate_comment
            conference_obj.estimated_by = request.user
            conference_obj.estimated_at = timezone.now()
            conference_obj.status = "AWAITING_ACTUAL"

        if actual_conference_cost > 0:
            conference_obj.actual_cost = actual_conference_cost
            conference_obj.actual_comment = conference_actual_comment
            conference_obj.actualized_by = request.user
            conference_obj.actualized_at = timezone.now()
            conference_obj.status = "FINALIZED"

        conference_obj.save(
            update_fields=[
                "estimated_cost",
                "actual_cost",
                "estimate_comment",
                "actual_comment",
                "estimated_by",
                "estimated_at",
                "actualized_by",
                "actualized_at",
                "status",
                "updated_at",
            ]
        )

        for booking in bookings:
            booked_hotel_raw = (request.POST.get(f"booked_hotel_{booking.id}") or "").strip()
            status = (request.POST.get(f"status_{booking.id}") or "PENDING").strip().upper()
            comment = (request.POST.get(f"comment_{booking.id}") or "").strip()

            allowed_statuses = {"PENDING", "BOOKED", "UNAVAILABLE", "REPLACED", "CANCELLED"}
            if status not in allowed_statuses:
                status = "PENDING"

            booked_hotel = None
            if booked_hotel_raw:
                booked_hotel = Hotel.objects.filter(id=booked_hotel_raw, is_active=True).first()

            price_per_night = Decimal("0.00")
            if booked_hotel and booked_hotel.price_per_night is not None:
                price_per_night = Decimal(str(booked_hotel.price_per_night)).quantize(Decimal("0.01"))
            elif booking.placeholder_hotel and booking.placeholder_hotel.price_per_night is not None:
                price_per_night = Decimal(str(booking.placeholder_hotel.price_per_night)).quantize(Decimal("0.01"))

            nights = booking.number_of_nights or 0
            total_cost = (price_per_night * Decimal(str(nights))).quantize(Decimal("0.01"))

            booking.booked_hotel = booked_hotel
            booking.status = status
            booking.booking_comment = comment
            booking.price_per_night = price_per_night
            booking.total_cost = total_cost

            if status in {"BOOKED", "REPLACED"} and booked_hotel:
                booking.booked_by = request.user
                booking.booked_at = timezone.now()
            elif status == "PENDING":
                booking.booked_by = None
                booking.booked_at = None

            booking.save(
                update_fields=[
                    "booked_hotel",
                    "status",
                    "booking_comment",
                    "price_per_night",
                    "total_cost",
                    "booked_by",
                    "booked_at",
                    "updated_at",
                ]
            )
            if status in {"BOOKED", "REPLACED"} and booked_hotel and booking.traveller and booking.traveller.internal_user:
                departure_date = booking.traveller.departure_date.strftime("%d %b %Y") if booking.traveller.departure_date else "—"
                return_date = booking.traveller.return_date.strftime("%d %b %Y") if booking.traveller.return_date else "—"

                _queue_email(
                    subject=f"Travel Hotel Booking: {travel.reference}",
                    body=(
                        f"Your hotel booking has been confirmed.\n\n"
                        f"Travel Reference: {travel.reference}\n"
                        f"Hotel: {booked_hotel.name}\n"
                        f"Destination: {booking.traveller.destination.name if booking.traveller.destination else '—'}\n"
                        f"From: {departure_date}\n"
                        f"To: {return_date}\n"
                        f"Nights: {booking.number_of_nights}\n"
                        f"Purpose: {travel.purpose_of_travel}\n\n"
                        f"Open travel: {_travel_detail_link(request, travel)}\n"
                    ),
                    recipients=[_travel_user_email(booking.traveller.internal_user)],
                )
            updated_rows += 1

        messages.success(request, f"Hotel bookings updated successfully for {updated_rows} traveller line(s).")

        # Notify travellers about hotel bookings
        _notify_hotel_bookings(request, travel)

        # Notify procurement and accounts
        _notify_procurement_and_accounts_after_hotel_booking(request, travel)

        _recalculate_travel_totals(travel)
        travel.save(
            update_fields=[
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
        )
        return redirect("travel:detail", travel_id=travel.id)

    else:
        assignment_formset = TravelTransportAssignmentFormSet(
            queryset=assignment_queryset,
            prefix="assignments",
        )
    _recalculate_travel_totals(travel)
    travel.save(
        update_fields=[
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
    )
    budget_balance = None
    budget_status = "Budget unavailable"
    budget_variance = None

    memo_obj = travel.memo
    expense_group = (getattr(memo_obj, "expense_group", "") or "").strip()
    expense_item = (getattr(memo_obj, "expense_item", "") or "").strip()
    department_code = get_user_department_code(travel.creator)

    if expense_group and expense_item:
        result = SageBudgetService().check_budget(
            department_code=department_code,
            expense_group=expense_group,
            expense_item=expense_item,
            period_id=192,
            requested_amount=travel.grand_total or Decimal("0.00"),
        )

        available_amount = result.get("available_amount")
        if available_amount is not None:
            budget_balance = available_amount
            variance = (available_amount or Decimal("0.00")) - (travel.grand_total or Decimal("0.00"))
            budget_variance = variance

            if variance >= 0:
                budget_status = "Within Budget"
            else:
                budget_status = "Exceeds Budget"
        else:
            budget_status = result.get("message") or "Budget unavailable"
    else:
        budget_status = "Memo budget mapping is incomplete"
    return render(
        request,
        "travel/detail.html",
        {
            "travel": travel,
            "actions": actions,
            "is_endorser": is_endorser,
            "is_approver": is_approver,
            "is_transport_officer": is_transport_officer,
            "is_admin_assist": is_admin_assist,
            "is_current_holder": is_current_holder,
            "can_endorse": can_endorse,
            "can_request_changes": can_request_changes,
            "can_reject": can_reject,
            "can_approve": can_approve,
            "next_step_label": next_step_label,
            "vehicle_summary": _travel_vehicle_summary(travel),
            "cost_summary": _travel_cost_summary(travel),
            "admin_hotel_bookings": travel.admin_hotel_bookings.select_related(
                "traveller",
                "traveller__destination",
                "placeholder_hotel",
                "booked_hotel",
            ).order_by("traveller__id"),
            "admin_active_hotels": Hotel.objects.filter(is_active=True).select_related("district").order_by("district__name", "name"),
            "assignment_formset": assignment_formset,
            "endorser_group_users": _users_in_group(travel.endorser_group) if travel.endorser_group else [],
            "budget_balance": budget_balance,
            "budget_status": budget_status,
            "budget_variance": budget_variance,

        },
    )


@login_required
def travel_edit(request, travel_id):
    travel = get_object_or_404(
        TravelRequest.objects.select_related("memo", "creator", "current_holder"),
        pk=travel_id,
    )

    if travel.status == "AMENDMENTS_REQUESTED":
        if travel.current_holder != request.user:
            messages.error(request, "You are not allowed to edit this travel request.")
            return redirect("travel:list")
    else:
        if travel.creator != request.user:
            messages.error(request, "You are not allowed to edit this travel request.")
            return redirect("travel:list")

    if travel.status not in ["DRAFT", "AMENDMENTS_REQUESTED"]:
        messages.error(request, "Only draft or amendment travel requests can be edited.")
        return redirect("travel:detail", travel_id=travel.id)

    if request.method == "POST":
        form = TravelRequestForm(request.POST, instance=travel)
        traveller_formset = TravelTravellerFormSet(
            request.POST,
            queryset=travel.travellers.filter(is_external=False).order_by("id"),
            prefix="travellers",
        )
        external_traveller_formset = TravelTravellerFormSet(
            request.POST,
            queryset=travel.travellers.filter(is_external=True).order_by("id"),
            prefix="external_travellers",
        )

        form_ok = form.is_valid()
        traveller_ok = traveller_formset.is_valid()
        external_ok = external_traveller_formset.is_valid()

        if not (form_ok and traveller_ok and external_ok):
            print("DEBUG travel_edit form.errors =", form.errors)
            print("DEBUG travel_edit traveller_formset.non_form_errors =", traveller_formset.non_form_errors())
            print("DEBUG travel_edit traveller_formset.errors =", traveller_formset.errors)
            print("DEBUG travel_edit external_traveller_formset.non_form_errors =", external_traveller_formset.non_form_errors())
            print("DEBUG travel_edit external_traveller_formset.errors =", external_traveller_formset.errors)

        if form_ok and traveller_ok and external_ok:
            travel = form.save(commit=False)

            if travel.team_leader:
                travel.team_leader_name = travel.team_leader.get_full_name() or travel.team_leader.username

            action_type = (request.POST.get("action_type") or "draft").strip().lower()
            submit_comment = "Travel draft updated"

            if action_type == "submit":
                if travel.status == "AMENDMENTS_REQUESTED":
                    if request.user == travel.creator:
                        selected_endorser = _get_travel_endorser_for_request(travel)
                        if selected_endorser is None:
                            form.add_error(None, "No travel endorser is configured in TRAVEL_ENDORSER.")
                        else:
                            travel.status = "SUBMITTED"
                            travel.current_holder = selected_endorser
                            submit_comment = "Travel resubmitted by creator after amendments"
                    elif request.user == travel.current_holder:
                        approver = _get_default_travel_approver()
                        if approver is None:
                            form.add_error(None, "No travel approver is configured in TRAVEL_APPROVER.")
                        else:
                            travel.status = "ENDORSED"
                            travel.current_holder = approver
                            submit_comment = "Travel resubmitted by endorser after approver amendments"
                    else:
                        form.add_error(None, "You are not allowed to resubmit this travel request.")
                else:
                    selected_endorser = _get_travel_endorser_for_request(travel)
                    if selected_endorser is None:
                        form.add_error(None, "No travel endorser is configured in TRAVEL_ENDORSER.")
                    else:
                        travel.status = "SUBMITTED"
                        travel.current_holder = selected_endorser
                        submit_comment = "Travel submitted"
            elif action_type == "cancel":
                travel.status = "CANCELLED"
                travel.current_holder = None

            if not form.errors:
                travel.save()
                _save_travellers_from_formset(travel, list(traveller_formset.forms) + list(external_traveller_formset.forms))

                estimated_conference_raw = (request.POST.get("estimated_conference_cost") or "").strip()
                conference_estimate_comment = (request.POST.get("conference_estimate_comment") or "").strip()

                conference_obj, _ = AdminConferenceCost.objects.get_or_create(
                    travel_request=travel,
                    defaults={
                        "estimated_cost": Decimal("0.00"),
                        "actual_cost": Decimal("0.00"),
                        "status": "PENDING_ESTIMATE",
                    },
                )

                if estimated_conference_raw:
                    conference_obj.estimated_cost = Decimal(estimated_conference_raw.replace(",", "").strip())
                    conference_obj.estimate_comment = conference_estimate_comment
                    conference_obj.estimated_by = request.user
                    conference_obj.estimated_at = timezone.now()

                    if conference_obj.status == "PENDING_ESTIMATE":
                        conference_obj.status = "AWAITING_ACTUAL"

                    conference_obj.save(
                        update_fields=[
                            "estimated_cost",
                            "estimate_comment",
                            "estimated_by",
                            "estimated_at",
                            "status",
                            "updated_at",
                        ]
                    )

                TravelAction.objects.create(
                    travel_request=travel,
                    action="SUBMIT" if action_type == "submit" else ("REJECT" if action_type == "cancel" else "DRAFT_SAVE"),
                    action_by=request.user,
                    from_user=request.user,
                    to_user=travel.current_holder if action_type == "submit" else None,
                    comment=submit_comment if action_type == "submit" else ("Travel cancelled by creator" if action_type == "cancel" else "Draft updated"),
                )

                if action_type == "submit":
                    if travel.status == "SUBMITTED":
                        _queue_email(
                            subject=f"Travel Awaiting Endorsement: {travel.reference}",
                            body=(
                                f"A travel request is awaiting your endorsement.\n\n"
                                f"Travel Reference: {travel.reference}\n"
                                f"Memo Reference: {travel.memo.reference if travel.memo else '-'}\n"
                                f"Purpose: {travel.purpose_of_travel}\n"
                                f"Submitted by: {travel.creator.get_full_name() or travel.creator.username}\n"
                                f"Open travel: {_travel_detail_link(request, travel)}\n"
                            ),
                            recipients=[_travel_user_email(travel.current_holder)],
                        )
                    elif travel.status == "ENDORSED":
                        _queue_emails_batch([
                            {
                                "subject": f"Travel Endorsed: {travel.reference}",
                                "body": (
                                    f"Your travel request has been endorsed and forwarded for approval.\n\n"
                                    f"Travel Reference: {travel.reference}\n"
                                    f"Purpose: {travel.purpose_of_travel}\n"
                                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                                ),
                                "recipients": [_travel_user_email(travel.creator)],
                            },
                            {
                                "subject": f"Travel Awaiting Approval: {travel.reference}",
                                "body": (
                                    f"A travel request is awaiting your approval.\n\n"
                                    f"Travel Reference: {travel.reference}\n"
                                    f"Purpose: {travel.purpose_of_travel}\n"
                                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                                ),
                                "recipients": [_travel_user_email(travel.current_holder)],
                            },
                        ])
                    messages.success(request, f"Travel request {travel.reference} updated and submitted successfully.")
                    return redirect("travel:list")

                if action_type == "cancel":
                    messages.warning(request, f"Travel request {travel.reference} cancelled.")
                    return redirect("travel:list")

                messages.success(request, "Travel draft updated successfully.")
                return redirect("travel:edit", travel_id=travel.id)
    else:
        form = TravelRequestForm(instance=travel)
        traveller_formset = TravelTravellerFormSet(
            queryset=travel.travellers.filter(is_external=False).order_by("id"),
            prefix="travellers",
        )
        external_traveller_formset = TravelTravellerFormSet(
            queryset=travel.travellers.filter(is_external=True).order_by("id"),
            prefix="external_travellers",
        )

    preview_reference = travel.reference

    conference_cost_obj = getattr(travel, "admin_conference_cost", None)

    return render(
        request,
        "travel/create.html",
        {
            "form": form,
            "memo": travel.memo,
            "traveller_formset": traveller_formset,
            "external_traveller_formset": external_traveller_formset,
            "preview_reference": preview_reference,
            "editing": True,
            "travel": travel,
            "vehicle_summary": _travel_vehicle_summary(travel),
            "cost_summary": _travel_cost_summary(travel),
            "conference_cost_obj": conference_cost_obj,

        },
    )


@login_required
def travel_workflow_action(request, travel_id):
    if request.method != "POST":
        messages.error(request, "POST required.")
        return redirect("travel:detail", travel_id=travel_id)

    travel = get_object_or_404(
        TravelRequest.objects.select_related("memo", "creator", "current_holder"),
        pk=travel_id,
    )

    action_type = (request.POST.get("action_type") or "").strip().lower()
    comment = (request.POST.get("comment") or "").strip()

    domain_password = (request.POST.get("domain_password") or "").strip()

    if not domain_password:
        messages.error(request, "Please enter your domain password to complete this action.")
        return redirect("travel:detail", travel_id=travel.id)

    auth_user = authenticate(
        request,
        username=request.user.username,
        password=domain_password,
    )

    if auth_user is None:
        messages.error(request, "Domain password is incorrect.")
        return redirect("travel:detail", travel_id=travel.id)

    is_endorser = request.user.groups.filter(name__endswith="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()

    if travel.current_holder_id != request.user.id:
        messages.error(request, "This travel request is not currently assigned to you.")
        return redirect("travel:list")

    if action_type == "endorse":
        if not is_endorser or travel.status != "SUBMITTED":
            messages.error(request, "You are not allowed to endorse this travel request.")
            return redirect("travel:list")

        approver = _get_default_travel_approver()
        if approver is None:
            messages.error(request, "No travel approver is configured in TRAVEL_APPROVER.")
            return redirect("travel:list")

        previous_holder = travel.current_holder
        travel.status = "ENDORSED"
        travel.current_holder = approver
        travel.save(update_fields=["status", "current_holder", "updated_at"])

        TravelAction.objects.create(
            travel_request=travel,
            action="ENDORSE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=approver,
            comment=comment or "Travel endorsed and sent to approver.",
        )

        creator_subject, creator_body = build_workflow_email(
            workflow_type="Travel",
            reference=travel.reference,
            action_label="Endorsed",
            recipient_name=travel.creator.get_full_name() or travel.creator.username,
            subject_text=travel.purpose_of_travel,
            status_text=travel.status,
            required_action="No action is required from you at this stage. The travel request has been forwarded for approval.",
            link=_travel_detail_link(request, travel),
            extra_lines=[
                f"Forwarded To: {approver.get_full_name() or approver.username}",
            ],
        )

        approver_subject, approver_body = build_workflow_email(
            workflow_type="Travel",
            reference=travel.reference,
            action_label="Awaiting Approval",
            recipient_name=approver.get_full_name() or approver.username,
            subject_text=travel.purpose_of_travel,
            status_text=travel.status,
            required_action="Review and approve the travel request.",
            link=_travel_detail_link(request, travel),
            extra_lines=[
                f"Submitted By: {travel.creator.get_full_name() or travel.creator.username}",
            ],
        )

        _queue_emails_batch([
            {
                "subject": creator_subject,
                "body": creator_body,
                "recipients": [_travel_user_email(travel.creator)],
            },
            {
                "subject": approver_subject,
                "body": approver_body,
                "recipients": [_travel_user_email(approver)],
            },
        ])

        messages.success(request, f"Travel request {travel.reference} endorsed successfully.")

    elif action_type == "redirect":
        if not is_endorser or travel.status != "SUBMITTED":
            messages.error(request, "You are not allowed to redirect this travel request.")
            return redirect("travel:list")

        redirect_user_id = request.POST.get("redirect_user")
        User = get_user_model()

        redirect_user = User.objects.filter(
            pk=redirect_user_id,
            is_active=True,
            groups__name=travel.endorser_group,
        ).distinct().first()

        if redirect_user is None:
            messages.error(request, "Please select a valid endorser to redirect this travel request to.")
            return redirect("travel:detail", travel_id=travel.id)

        if redirect_user.id == request.user.id:
            messages.error(request, "You cannot redirect the travel request to yourself.")
            return redirect("travel:detail", travel_id=travel.id)

        previous_holder = travel.current_holder
        travel.status = "SUBMITTED"
        travel.current_holder = redirect_user
        travel.save(update_fields=["status", "current_holder", "updated_at"])

        TravelAction.objects.create(
            travel_request=travel,
            action="REDIRECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=redirect_user,
            comment=comment or "Travel redirected to another endorser.",
        )

        _queue_emails_batch([
            {
                "subject": f"Travel Redirected: {travel.reference}",
                "body": (
                    f"A travel request has been redirected to you for action.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Submitted by: {travel.creator.get_full_name() or travel.creator.username}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": [_travel_user_email(redirect_user)],
            },
            {
                "subject": f"Travel Redirected: {travel.reference}",
                "body": (
                    f"Your travel request has been redirected to another endorser.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": [_travel_user_email(travel.creator)],
            },
        ])

        messages.info(request, f"Travel request {travel.reference} redirected successfully.")

    elif action_type == "request_changes":
        if not ((is_endorser and travel.status == "SUBMITTED") or (is_approver and travel.status == "ENDORSED")):
            messages.error(request, "You are not allowed to request amendments for this travel request.")
            return redirect("travel:list")

        previous_holder = travel.current_holder

        if is_approver:
            travel.status = "AMENDMENTS_REQUESTED"
            travel.current_holder = previous_holder  # temporary
            endorser = travel.actions.filter(action="ENDORSE").order_by("-created_at").first()
            travel.current_holder = endorser.action_by if endorser else _get_travel_endorser_for_request(travel)
            travel.save(update_fields=["status", "current_holder", "updated_at"])

            TravelAction.objects.create(
                travel_request=travel,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=travel.current_holder,
                comment=comment or "Amendments requested by approver. Travel returned to endorser.",
            )

            _queue_email(
                subject=f"Travel Amendments Requested: {travel.reference}",
                body=(
                    f"Amendments have been requested on a travel request assigned to you.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                recipients=[_travel_user_email(travel.current_holder)],
            )
            messages.warning(request, f"Amendments requested for {travel.reference}. Returned to endorser.")

        else:
            travel.status = "AMENDMENTS_REQUESTED"
            travel.current_holder = travel.creator
            travel.save(update_fields=["status", "current_holder", "updated_at"])

            TravelAction.objects.create(
                travel_request=travel,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=travel.creator,
                comment=comment or "Amendments requested by endorser. Travel returned to creator.",
            )

            _queue_email(
                subject=f"Travel Amendments Requested: {travel.reference}",
                body=(
                    f"Amendments have been requested on your travel request.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                recipients=[_travel_user_email(travel.creator)],
            )
            messages.warning(request, f"Amendments requested for {travel.reference}. Returned to creator.")

    elif action_type == "reject":
        if not ((is_endorser and travel.status == "SUBMITTED") or (is_approver and travel.status == "ENDORSED")):
            messages.error(request, "You are not allowed to reject this travel request.")
            return redirect("travel:list")

        previous_holder = travel.current_holder
        travel.status = "REJECTED"
        travel.current_holder = None
        travel.save(update_fields=["status", "current_holder", "updated_at"])

        TravelAction.objects.create(
            travel_request=travel,
            action="REJECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=travel.creator,
            comment=comment or "Travel request rejected.",
        )

        reject_recipients = [_travel_user_email(travel.creator)]
        if is_approver:
            endorser = travel.actions.filter(action="ENDORSE").order_by("-created_at").first()
            if endorser and endorser.action_by:
                reject_recipients.append(_travel_user_email(endorser.action_by))

        _queue_email(
            subject=f"Travel Rejected: {travel.reference}",
            body=(
                f"A travel request has been rejected.\n\n"
                f"Travel Reference: {travel.reference}\n"
                f"Purpose: {travel.purpose_of_travel}\n"
                f"Status: {travel.status}\n"
                f"Open travel: {_travel_detail_link(request, travel)}\n"
            ),
            recipients=reject_recipients,
        )
        messages.error(request, f"Travel request {travel.reference} rejected.")

    elif action_type == "approve":
        if not is_approver or travel.status != "ENDORSED":
            messages.error(request, "You are not allowed to approve this travel request.")
            return redirect("travel:list")

        previous_holder = travel.current_holder
        travel.status = "APPROVED"
        _auto_allocate_transport(travel)
        _auto_create_admin_hotel_bookings(travel)
        travel.current_holder = None
        travel.save(update_fields=["status", "current_holder", "updated_at"])

        TravelAction.objects.create(
            travel_request=travel,
            action="APPROVE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=None,
            comment=comment or "Travel request approved.",
        )

        traveller_lines = []
        for traveller in travel.travellers.all().order_by("id"):
            nights = _nights_for_traveller(traveller)
            traveller_lines.append(
                f"- {traveller.full_name}: nights={nights}, "
                f"commutation={traveller.total_commutation}, "
                f"subsistence={traveller.total_subsistence}, "
                f"out_of_pocket={traveller.total_out_of_pocket}, "
                f"line_total={traveller.line_total}"
            )

        traveller_summary = "\n".join(traveller_lines) if traveller_lines else "- No traveller lines recorded"
        vehicle_summary = _travel_vehicle_summary(travel)

        _queue_emails_batch([
            {
                "subject": build_workflow_email(
                    workflow_type="Travel",
                    reference=travel.reference,
                    action_label="Approved",
                    recipient_name=travel.creator.get_full_name() or travel.creator.username,
                    subject_text=travel.purpose_of_travel,
                    status_text=travel.status,
                    required_action="Review the approved travel request and proceed with the next step if required.",
                    link=_travel_detail_link(request, travel),
                    extra_lines=[
                        f"Grand Total: {travel.grand_total}",
                    ],
                    approved=True,
                )[0],
                "body": build_workflow_email(
                    workflow_type="Travel",
                    reference=travel.reference,
                    action_label="Approved",
                    recipient_name=travel.creator.get_full_name() or travel.creator.username,
                    subject_text=travel.purpose_of_travel,
                    status_text=travel.status,
                    required_action="Review the approved travel request and proceed with the next step if required.",
                    link=_travel_detail_link(request, travel),
                    extra_lines=[
                        f"Grand Total: {travel.grand_total}",
                    ],
                    approved=True,
                )[1],
                "recipients": [_travel_user_email(travel.creator)],
            },
            {
                "subject": f"Travel Approved: {travel.reference}",
                "body": (
                    f"A travel request you endorsed has now been approved.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Grand Total: {travel.grand_total}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": [
                    _travel_user_email(
                        travel.actions.filter(action="ENDORSE").order_by("-created_at").first().action_by
                    )
                ] if travel.actions.filter(action="ENDORSE").order_by("-created_at").first() else [],
            },

            {
                "subject": f"Accounts Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires accounts processing.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Estimated transport cost: {travel.estimated_transport_cost}\n"
                    f"Total commutation: {travel.total_commutation}\n"
                    f"Total subsistence: {travel.total_subsistence}\n"
                    f"Total out of pocket: {travel.total_out_of_pocket}\n"
                    f"Grand total: {travel.grand_total}\n"
                    f"Travellers count: {vehicle_summary['total_travellers']}\n"
                    f"Pool passengers: {vehicle_summary['pool_passengers']}\n"
                    f"Vehicles required: {vehicle_summary['vehicles_required']}\n"
                    f"Drivers required: {vehicle_summary['drivers_required']}\n"
                    f"Accommodation required count: {vehicle_summary['accommodation_required_count']}\n\n"
                    f"Travellers:\n{traveller_summary}\n\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": _group_emails("ACCOUNTS"),
            },
            {
                "subject": f"Transport Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and requires vehicle assignment.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Total travellers: {vehicle_summary['total_travellers']}\n"
                    f"Company car users: {vehicle_summary['company_car_users']}\n"
                    f"Pool passengers: {vehicle_summary['pool_passengers']}\n"
                    f"Vehicles required: {vehicle_summary['vehicles_required']}\n"
                    f"Drivers required: {vehicle_summary['drivers_required']}\n\n"
                    f"Travellers:\n{traveller_summary}\n\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),

                "recipients": _group_emails("HR_TRANSPORT"),
            },
            {
                "subject": f"Administrative Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and hotel arrangements may be required.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Accommodation required count: {vehicle_summary['accommodation_required_count']}\n\n"
                    f"Travellers:\n{traveller_summary}\n\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": _group_emails("ADMINISTRATIVE_ASSISTANTS"),
            },
        ])
        messages.success(request, f"Travel request {travel.reference} approved successfully.")

    else:
        messages.error(request, "Unknown workflow action.")

    return redirect("travel:list")
