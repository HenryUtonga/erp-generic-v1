from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render
from django.db.models import Prefetch
from travel.models import TravelRequest
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from .forms import TransportEmployeeProfileForm
from .forms import TransportDriverForm, TransportVehicleForm, TransportEmployeeProfileForm, TransportRouteDistanceForm
from django.contrib.auth import get_user_model
User = get_user_model()
from .models import (
    TransportDestination,
    TransportEmployeeProfile,
    TransportFuelSetting,
    TransportGrade,
    TransportRouteDistance,
    TransportSetting,
    TransportVehicle,
    TransportDriver,
)
from travel.models import TravelVehicleAssignment

def in_hr_transport_group(user):
    return user.is_authenticated and user.groups.filter(name="HR_TRANSPORT").exists()


@login_required
@user_passes_test(in_hr_transport_group)
def home(request):
    approved_travels = TravelRequest.objects.filter(
        status="APPROVED",
    ).prefetch_related(
        Prefetch(
            "travellers",
            queryset=TravelRequest.travellers.rel.related_model.objects.all(),
        ),
        Prefetch(
            "vehicle_assignments",
            queryset=TravelVehicleAssignment.objects.prefetch_related("traveller_links__traveller"),
        ),
    ).order_by("-updated_at")

    processed_ids = []
    pending_ids = []

    for travel in approved_travels:
        travellers = list(travel.travellers.all())
        pool_travellers = [
            traveller for traveller in travellers
            if traveller.travel_mode != "COMPANY_CAR"
        ]

        if not pool_travellers:
            processed_ids.append(travel.id)
            continue

        covered_pool_traveller_ids = set()
        valid_pool_assignment_found = False

        for assignment in travel.vehicle_assignments.all():
            if not assignment.is_pool_vehicle:
                continue
            if not assignment.assigned_driver_user:
                continue

            linked_pool_ids = []
            for link in assignment.traveller_links.all():
                traveller = getattr(link, "traveller", None)
                if traveller and traveller.travel_mode != "COMPANY_CAR":
                    linked_pool_ids.append(traveller.id)

            if linked_pool_ids:
                valid_pool_assignment_found = True
                covered_pool_traveller_ids.update(linked_pool_ids)

        required_pool_ids = {traveller.id for traveller in pool_travellers}

        if valid_pool_assignment_found and covered_pool_traveller_ids >= required_pool_ids:
            processed_ids.append(travel.id)
        else:
            pending_ids.append(travel.id)

    transport_actions = TravelRequest.objects.filter(
        id__in=pending_ids
    ).order_by("-updated_at")

    transport_actioned = TravelRequest.objects.filter(
        id__in=processed_ids
    ).order_by("-updated_at")

    context = {
        "transport_actions": transport_actions,
        "transport_actioned": transport_actioned,
        "total_profiles": TransportEmployeeProfile.objects.count(),
        "total_vehicles": TransportVehicle.objects.count(),
        "active_vehicles": TransportVehicle.objects.filter(is_active=True).count(),
        "pool_vehicles": TransportVehicle.objects.filter(
            assignment_type="POOL_CAR",
            is_active=True,
        ).count(),
        "company_cars": TransportVehicle.objects.filter(
            assignment_type="COMPANY_CAR",
            is_active=True,
        ).count(),
        "total_destinations": TransportDestination.objects.count(),
        "total_route_distances": TransportRouteDistance.objects.count(),
        "total_grades": TransportGrade.objects.count(),
        "fuel_settings": TransportFuelSetting.objects.filter(is_active=True).order_by("fuel_type"),
        "transport_settings": TransportSetting.objects.filter(is_active=True).order_by("key"),
    }
    return render(request, "transport/home.html", context)

@login_required
@user_passes_test(in_hr_transport_group)
def vehicles(request):
    vehicles_qs = TransportVehicle.objects.select_related(
        "base_destination",
        "assigned_to",
    ).order_by(
        "base_destination__name",
        "registration_number",
    )

    context = {
        "vehicles": vehicles_qs,
    }
    return render(request, "transport/vehicles.html", context)

@login_required
@user_passes_test(in_hr_transport_group)

@login_required
@user_passes_test(in_hr_transport_group)
def profiles(request):
    profiles_qs = TransportEmployeeProfile.objects.select_related(
        "user",
        "grade",
        "base_destination",
        "assigned_vehicle",
    ).filter(
        assigned_vehicle__isnull=False,
    ).order_by("user__first_name", "user__last_name")

    context = {
        "profiles": profiles_qs,
    }
    return render(request, "transport/profiles.html", context)

@login_required
@user_passes_test(in_hr_transport_group)
def employee_profiles(request):
    users = User.objects.all().order_by("first_name", "last_name", "username")

    rows = []
    for user in users:
        profile = getattr(user, "transport_profile", None)

        rows.append({
            "user": user,
            "profile": profile,
            "grade": profile.grade if profile and profile.grade else None,
            "base_destination": profile.base_destination if profile and profile.base_destination else None,
            "assigned_vehicle": profile.assigned_vehicle if profile and profile.assigned_vehicle else None,
            "bank_name": profile.bank_name if profile else "",
            "bank_account_name": profile.bank_account_name if profile else "",
            "bank_account_number": profile.bank_account_number if profile else "",
            "bank_sort_code": profile.bank_sort_code if profile else "",
            "is_active_profile": profile.is_active if profile else False,

        })

    context = {
        "rows": rows,
    }
    return render(request, "transport/employee_profiles.html", context)

@login_required
@user_passes_test(in_hr_transport_group)
def profile_edit(request, profile_id):
    profile = TransportEmployeeProfile.objects.select_related(
        "user",
        "grade",
        "base_destination",
        "assigned_vehicle",
    ).filter(pk=profile_id).first()

    if profile:
        target_user = profile.user
    else:
        target_user = get_object_or_404(
            User,
            pk=profile_id,
        )
        profile, _ = TransportEmployeeProfile.objects.get_or_create(
            user=target_user,
            defaults={
                "is_active": True,
            },
        )

    if request.method == "POST":
        form = TransportEmployeeProfileForm(request.POST, instance=profile)
        if form.is_valid():
            profile = form.save(commit=False)

            assigned_vehicle = profile.assigned_vehicle
            if assigned_vehicle:
                assigned_vehicle.assigned_to = profile.user
                assigned_vehicle.save(update_fields=["assigned_to"])

            qs = TransportVehicle.objects.filter(assigned_to=profile.user)
            if assigned_vehicle:
                qs = qs.exclude(pk=assigned_vehicle.pk)
            qs.update(assigned_to=None)

            profile.save()
            messages.success(
                request,
                f"Transport profile updated for {profile.user.get_full_name() or profile.user.username}."
            )
            return redirect("transport:employee_profiles")
    else:
        form = TransportEmployeeProfileForm(instance=profile)

    return render(
        request,
        "transport/profile_form.html",
        {
            "profile": profile,
            "form": form,
        },
    )

@login_required
@user_passes_test(in_hr_transport_group)
def employee_profile_edit(request, user_id):
    target_user = get_object_or_404(User, pk=user_id)

    profile, _ = TransportEmployeeProfile.objects.get_or_create(
        user=target_user,
        defaults={
            "is_active": True,
        },
    )

    if request.method == "POST":
        form = TransportEmployeeProfileForm(request.POST, instance=profile)
        if form.is_valid():
            profile = form.save(commit=False)

            assigned_vehicle = profile.assigned_vehicle
            if assigned_vehicle:
                assigned_vehicle.assigned_to = profile.user
                assigned_vehicle.save(update_fields=["assigned_to"])

            qs = TransportVehicle.objects.filter(assigned_to=profile.user)
            if assigned_vehicle:
                qs = qs.exclude(pk=assigned_vehicle.pk)
            qs.update(assigned_to=None)

            profile.save()
            messages.success(
                request,
                f"Employee profile updated for {profile.user.get_full_name() or profile.user.username}."
            )
            return redirect("transport:employee_profiles")
    else:
        form = TransportEmployeeProfileForm(instance=profile)

    return render(
        request,
        "transport/profile_form.html",
        {
            "profile": profile,
            "form": form,
        },
    )

@login_required
@user_passes_test(in_hr_transport_group)
def drivers(request):
    drivers_qs = TransportDriver.objects.select_related("user", "base_destination").order_by("full_name")

    context = {
        "drivers": drivers_qs,
    }
    return render(request, "transport/drivers.html", context)

@login_required
@user_passes_test(in_hr_transport_group)
def driver_create(request):
    if request.method == "POST":
        form = TransportDriverForm(request.POST)
        if form.is_valid():
            driver = form.save(commit=False)

            if driver.user:
                driver.full_name = driver.user.get_full_name() or driver.user.username

            if not driver.base_destination and driver.user:
                profile = getattr(driver.user, "transport_profile", None)
                if profile and profile.base_destination:
                    driver.base_destination = profile.base_destination

            driver.save()
            messages.success(request, f"Driver {driver.full_name} created successfully.")
            return redirect("transport:drivers")

    else:
        form = TransportDriverForm()

    return render(
        request,
        "transport/driver_form.html",
        {
            "form": form,
            "page_title": "Create Driver",
        },
    )

@login_required
def driver_edit(request, driver_id):
    driver = get_object_or_404(TransportDriver, pk=driver_id)

    if request.method == "POST":
        form = TransportDriverForm(request.POST, instance=driver)
        if form.is_valid():
            driver = form.save(commit=False)

            if driver.user:
                driver.full_name = driver.user.get_full_name() or driver.user.username

            if not driver.base_destination and driver.user:
                profile = getattr(driver.user, "transport_profile", None)
                if profile and profile.base_destination:
                    driver.base_destination = profile.base_destination

            driver.save()
            messages.success(request, f"Driver {driver.full_name} updated successfully.")
            return redirect("transport:drivers")
    else:
        form = TransportDriverForm(instance=driver)

    return render(
        request,
        "transport/driver_form.html",
        {
            "form": form,
            "page_title": "Edit Driver",
        },
    )

@login_required
def vehicle_edit(request, vehicle_id):
    vehicle = get_object_or_404(TransportVehicle, pk=vehicle_id)

    if request.method == "POST":
        form = TransportVehicleForm(request.POST, instance=vehicle)
        if form.is_valid():
            form.save()
            messages.success(request, f"Vehicle {vehicle.registration_number} updated successfully.")
            return redirect("transport:vehicles")
    else:
        form = TransportVehicleForm(instance=vehicle)

    return render(
        request,
        "transport/vehicle_form.html",
        {
            "form": form,
            "page_title": "Edit Vehicle",
        },
    )

def vehicle_toggle_active(request, vehicle_id):
    if request.method != "POST":
        messages.error(request, "POST required.")
        return redirect("transport:vehicles")

    vehicle = get_object_or_404(TransportVehicle, pk=vehicle_id)

    vehicle.is_active = not vehicle.is_active
    vehicle.save(update_fields=["is_active"])

    if vehicle.is_active:
        messages.success(request, f"Vehicle {vehicle.registration_number} activated successfully.")
    else:
        messages.warning(request, f"Vehicle {vehicle.registration_number} deactivated successfully.")

    return redirect("transport:vehicles")

@login_required
@user_passes_test(in_hr_transport_group)
def destinations(request):
    if request.method == "POST":
        route_id = request.POST.get("route_id")

        if route_id:
            route = get_object_or_404(TransportRouteDistance, pk=route_id)

            if request.POST.get("toggle_active"):
                route.is_active = not route.is_active
                route.save(update_fields=["is_active"])
                messages.success(request, "Route status updated successfully.")
                return redirect("transport:destinations")

            distance_value = (request.POST.get("distance_km") or "").strip()
            if distance_value:
                try:
                    route.distance_km = distance_value
                    route.save(update_fields=["distance_km"])
                    messages.success(request, "Route distance updated successfully.")
                except Exception:
                    messages.error(request, "Please enter a valid distance.")
                return redirect("transport:destinations")

    route_distances = TransportRouteDistance.objects.select_related(
        "from_destination",
        "to_destination",
    ).order_by(
        "from_destination__name",
        "to_destination__name",
    )

    context = {
        "destinations": destinations,
        "route_distances": route_distances,
    }

    return render(request, "transport/destinations.html", context)


@login_required
@user_passes_test(in_hr_transport_group)
def defaults(request):
    from travel.models import TravelGradeAllowance
    from .forms import (
        TransportFuelSettingForm,
        TransportSettingForm,
        TravelGradeAllowanceForm,
    )

    edit_type = request.GET.get("type")
    edit_id = request.GET.get("edit")

    fuel_instance = None
    setting_instance = None
    grade_instance = None

    if edit_type == "fuel" and edit_id:
        fuel_instance = get_object_or_404(TransportFuelSetting, pk=edit_id)

    if edit_type == "setting" and edit_id:
        setting_instance = get_object_or_404(TransportSetting, pk=edit_id)

    if edit_type == "grade" and edit_id:
        grade_instance = get_object_or_404(TravelGradeAllowance, pk=edit_id)

    if request.method == "POST":
        form_type = request.POST.get("form_type")

        if form_type == "fuel":
            instance = None
            if request.POST.get("id"):
                instance = get_object_or_404(TransportFuelSetting, pk=request.POST.get("id"))

            form = TransportFuelSettingForm(request.POST, instance=instance)

            if form.is_valid():
                form.save()
                messages.success(request, "Fuel setting saved.")
                return redirect("transport:defaults")

        elif form_type == "setting":
            instance = None
            if request.POST.get("id"):
                instance = get_object_or_404(TransportSetting, pk=request.POST.get("id"))

            form = TransportSettingForm(request.POST, instance=instance)

            if form.is_valid():
                form.save()
                messages.success(request, "Transport setting saved.")
                return redirect("transport:defaults")

        elif form_type == "grade":
            instance = None
            if request.POST.get("id"):
                instance = get_object_or_404(TravelGradeAllowance, pk=request.POST.get("id"))

            form = TravelGradeAllowanceForm(request.POST, instance=instance)

            if form.is_valid():
                form.save()
                messages.success(request, "Grade allowance saved.")
                return redirect("transport:defaults")
        # ===============================
        # INLINE UPDATE (Fuel + Settings)
        # ===============================
        if form_type == "inline_update":
            setting_id = request.POST.get("id")
            value = request.POST.get("value")
            inline_kind = (request.POST.get("inline_kind") or "").strip().lower()

            if inline_kind == "fuel":
                fuel = TransportFuelSetting.objects.filter(id=setting_id).first()
                if fuel:
                    try:
                        fuel.litres_per_km = float(value)
                        fuel.save(update_fields=["litres_per_km"])
                        messages.success(request, f"{fuel.get_fuel_type_display()} updated successfully.")
                    except Exception:
                        messages.error(request, "Invalid value for fuel consumption.")
                    return redirect("transport:defaults")

            elif inline_kind == "setting":
                setting = TransportSetting.objects.filter(id=setting_id).first()
                if setting:
                    setting.value = value
                    setting.save(update_fields=["value"])
                    messages.success(request, f"{setting.key} updated successfully.")
                    return redirect("transport:defaults")

            messages.error(request, "Invalid inline update request.")
            return redirect("transport:defaults")

    fuel_form = TransportFuelSettingForm(instance=fuel_instance)
    setting_form = TransportSettingForm(instance=setting_instance)
    grade_form = TravelGradeAllowanceForm(instance=grade_instance)

    fuel_settings = TransportFuelSetting.objects.filter(is_active=True).order_by("fuel_type")
    transport_settings = TransportSetting.objects.filter(is_active=True).order_by("key")
    from django.db.models.functions import Cast
    from django.db.models import IntegerField
    from django.db.models import Value
    from django.db.models.functions import Substr

    grade_allowances = (
        TravelGradeAllowance.objects
        .filter(is_active=True)
        .annotate(
            grade_number=Cast(Substr("grade", 2), IntegerField())
        )
        .order_by("grade_number")
    )

    context = {
        "fuel_settings": fuel_settings,
        "transport_settings": transport_settings,
        "grade_allowances": grade_allowances,
        "fuel_form": fuel_form,
        "setting_form": setting_form,
        "grade_form": grade_form,
        "edit_type": edit_type,
    }

    return render(request, "transport/defaults.html", context)
