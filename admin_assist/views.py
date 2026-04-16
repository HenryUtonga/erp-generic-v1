from decimal import Decimal, InvalidOperation
from loan.hr_import import get_hr_profile_by_name

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404, redirect, render
from travel.models import TravelRequest
from .models import Hotel, EmployeeHotelPreference, AdminHotelBooking
from .models import District, Hotel, HotelGrade
from .models import ExternalAttendeeProfile

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.http import JsonResponse

from .models import AttendanceRegister, AttendanceRegisterLine
from travel.models import TravelRequest
from django.contrib.auth import authenticate

def in_hr_admin_assist_group(user):
    return user.is_authenticated and user.groups.filter(name="HR_ADMIN_ASSIST").exists()


@login_required
@user_passes_test(in_hr_admin_assist_group)
def index(request):
    pending_travels = TravelRequest.objects.filter(
        status="APPROVED",
    ).exclude(
        admin_hotel_bookings__status="BOOKED",
    ).distinct().order_by("-updated_at")

    actioned_travels = TravelRequest.objects.filter(
        status="APPROVED",
        admin_hotel_bookings__status="BOOKED",
    ).distinct().order_by("-updated_at")

    context = {
        "pending_travels": pending_travels,
        "actioned_travels": actioned_travels,
        "pending_count": pending_travels.count(),
        "actioned_count": actioned_travels.count(),
        "hotel_count": Hotel.objects.count(),
        "active_hotel_count": Hotel.objects.filter(is_active=True).count(),
        "preference_count": EmployeeHotelPreference.objects.count(),
        "booking_count": AdminHotelBooking.objects.count(),
    }
    return render(request, "admin_assist/index.html", context)

def _all_grades():
    return [f"M{i}" for i in range(1, 11)]

def hotel_list(request):
    hotels = (
        Hotel.objects.select_related("district")
        .prefetch_related("grade_rules")
        .all()
        .order_by("district__name", "name")
    )
    districts = District.objects.filter(is_active=True).order_by("name")
    grades = _all_grades()

    return render(request, "admin_assist/hotel_list.html", {
        "hotels": hotels,
        "districts": districts,
        "grades": grades,
    })

def hotel_create(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        district_id = request.POST.get("district", "").strip()
        price_raw = request.POST.get("price_per_night", "").strip()
        selected_grades = request.POST.getlist("grades")

        # 🔽 NEW BANK FIELDS
        bank_name = request.POST.get("bank_name", "").strip()
        bank_account_name = request.POST.get("bank_account_name", "").strip()
        bank_account_number = request.POST.get("bank_account_number", "").strip()
        bank_sort_code = request.POST.get("bank_sort_code", "").strip()

        if not name:
            messages.error(request, "Hotel name is required.")
            return redirect("admin_assist:hotel_list")

        if not district_id:
            messages.error(request, "District is required.")
            return redirect("admin_assist:hotel_list")

        try:
            district = District.objects.get(id=district_id, is_active=True)
        except District.DoesNotExist:
            messages.error(request, "Select a valid district.")
            return redirect("admin_assist:hotel_list")

        try:
            price_per_night = Decimal(price_raw.replace(",", ""))
        except (InvalidOperation, AttributeError):
            messages.error(request, "Enter a valid hotel price.")
            return redirect("admin_assist:hotel_list")

        hotel, created = Hotel.objects.get_or_create(
            name=name,
            location=district.name,
            defaults={
                "district": district,
                "price_per_night": price_per_night,
                "is_active": True,

                # 🔽 NEW
                "bank_name": bank_name,
                "bank_account_name": bank_account_name,
                "bank_account_number": bank_account_number,
                "bank_sort_code": bank_sort_code,
            },
        )

        if not created:
            hotel.district = district
            hotel.location = district.name
            hotel.price_per_night = price_per_night
            hotel.is_active = True

            # 🔽 NEW
            hotel.bank_name = bank_name
            hotel.bank_account_name = bank_account_name
            hotel.bank_account_number = bank_account_number
            hotel.bank_sort_code = bank_sort_code

            hotel.save()

        HotelGrade.objects.filter(hotel=hotel).delete()
        for grade in selected_grades:
            if grade.strip():
                HotelGrade.objects.create(
                    hotel=hotel,
                    grade=grade.strip(),
                    authorized_level="",
                )

        if created:
            messages.success(request, f"{hotel.name} added successfully.")
        else:
            messages.success(request, f"{hotel.name} already existed and was updated.")

    return redirect("admin_assist:hotel_list")

def hotel_update(request, hotel_id):
    hotel = get_object_or_404(Hotel, id=hotel_id)

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        district_id = request.POST.get("district", "").strip()
        price_raw = request.POST.get("price_per_night", "").strip()
        selected_grades = request.POST.getlist("grades")

        # 🔽 NEW BANK FIELDS
        bank_name = request.POST.get("bank_name", "").strip()
        bank_account_name = request.POST.get("bank_account_name", "").strip()
        bank_account_number = request.POST.get("bank_account_number", "").strip()
        bank_sort_code = request.POST.get("bank_sort_code", "").strip()

        if not name:
            messages.error(request, "Hotel name is required.")
            return redirect("admin_assist:hotel_list")

        if not district_id:
            messages.error(request, "District is required.")
            return redirect("admin_assist:hotel_list")

        try:
            district = District.objects.get(id=district_id, is_active=True)
        except District.DoesNotExist:
            messages.error(request, "Select a valid district.")
            return redirect("admin_assist:hotel_list")

        try:
            price_per_night = Decimal(price_raw.replace(",", ""))
        except (InvalidOperation, AttributeError):
            messages.error(request, "Enter a valid hotel price.")
            return redirect("admin_assist:hotel_list")

        hotel.name = name
        hotel.district = district
        hotel.location = district.name
        hotel.price_per_night = price_per_night

        # 🔽 NEW
        hotel.bank_name = bank_name
        hotel.bank_account_name = bank_account_name
        hotel.bank_account_number = bank_account_number
        hotel.bank_sort_code = bank_sort_code

        hotel.save()

        HotelGrade.objects.filter(hotel=hotel).delete()
        for grade in selected_grades:
            if grade.strip():
                HotelGrade.objects.create(
                    hotel=hotel,
                    grade=grade.strip(),
                    authorized_level="",
                )

        messages.success(request, f"{hotel.name} updated successfully.")

    return redirect("admin_assist:hotel_list")

def hotel_toggle_active(request, hotel_id):
    hotel = get_object_or_404(Hotel, id=hotel_id)

    if request.method == "POST":
        hotel.is_active = not hotel.is_active
        hotel.save(update_fields=["is_active"])
        status = "activated" if hotel.is_active else "deactivated"
        messages.success(request, f"{hotel.name} {status} successfully.")

    return redirect("admin_assist:hotel_list")

from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect
from django.contrib import messages

User = get_user_model()

def employee_preferences(request):
    users = (
        User.objects
        .select_related("transport_profile__grade")
        .all()
        .order_by("first_name", "last_name", "username")
    )

    city_config = [
        {"key": "BLANTYRE", "label": "Blantyre", "location": "Blantyre"},
        {"key": "LILONGWE", "label": "Lilongwe", "location": "Lilongwe"},
        {"key": "MZUZU", "label": "Mzuzu", "location": "Mzuzu"},
    ]

    sections = []

    for city in city_config:
        rows = []

        city_hotels = (
            Hotel.objects.filter(
                is_active=True,
                location__iexact=city["location"],
            )
            .prefetch_related("grade_rules")
            .order_by("name")
        )

        for user in users:
            pref, _ = EmployeeHotelPreference.objects.get_or_create(
                user=user,
                city=city["key"],
            )

            grade_name = ""
            transport_profile = getattr(user, "transport_profile", None)
            if transport_profile and transport_profile.grade:
                grade_name = (transport_profile.grade.name or "").strip()

            if grade_name:
                allowed_hotels = city_hotels.filter(grade_rules__grade=grade_name).distinct()
            else:
                allowed_hotels = city_hotels.none()

            pref.employee_grade = grade_name
            pref.allowed_hotels = allowed_hotels
            rows.append(pref)

        sections.append({
            "key": city["key"],
            "label": city["label"],
            "rows": rows,
            "hotels": city_hotels,
        })

    context = {
        "sections": sections,
    }
    return render(request, "admin_assist/employee_preferences.html", context)

def employee_preferences_update(request, preference_id):
    if request.method == "POST":
        pref = EmployeeHotelPreference.objects.get(id=preference_id)

        h1 = request.POST.get("hotel_1")
        h2 = request.POST.get("hotel_2")
        h3 = request.POST.get("hotel_3")

        pref.preferred_hotel_1 = Hotel.objects.filter(id=h1).first() if h1 else None
        pref.preferred_hotel_2 = Hotel.objects.filter(id=h2).first() if h2 else None
        pref.preferred_hotel_3 = Hotel.objects.filter(id=h3).first() if h3 else None
        pref.save()

        messages.success(request, f"{pref.user.get_full_name() or pref.user.username} preferences for {pref.get_city_display()} updated successfully.")

    return redirect("admin_assist:employee_preferences")

@login_required
def attendance_register_list(request):
    if not request.user.groups.filter(name="HR_ADMIN_ASSIST").exists():
        return redirect("core:dashboard")

    draft_registers = AttendanceRegister.objects.select_related(
        "travel_request",
        "created_by",
    ).filter(
        status="DRAFT",
    ).order_by("-created_at")

    open_registers = AttendanceRegister.objects.select_related(
        "travel_request",
        "created_by",
    ).filter(
        status="OPEN",
    ).order_by("-opened_at", "-created_at")

    completed_registers = AttendanceRegister.objects.select_related(
        "travel_request",
        "created_by",
    ).filter(
        status="COMPLETED",
    ).order_by("-completed_at", "-created_at")

    available_travels = TravelRequest.objects.select_related(
        "memo",
        "creator",
    ).filter(
        status="APPROVED",
    ).order_by("-updated_at", "-created_at")

    if request.method == "POST":
        travel_request_id = (request.POST.get("travel_request") or "").strip()
        title = (request.POST.get("title") or "").strip()
        meeting_date = (request.POST.get("meeting_date") or "").strip()
        venue = (request.POST.get("venue") or "").strip()

        errors = []

        if not title:
            errors.append("Meeting title is required.")
        if not meeting_date:
            errors.append("Meeting date is required.")

        travel_request = None
        if travel_request_id:
            travel_request = TravelRequest.objects.filter(
                pk=travel_request_id,
                status="APPROVED",
            ).first()
            if travel_request is None:
                errors.append("Selected travel request is invalid.")

        if errors:
            return render(
                request,
                "admin_assist/attendance_register_list.html",
                {
                    "draft_registers": draft_registers,
                    "open_registers": open_registers,
                    "completed_registers": completed_registers,
                    "available_travels": available_travels,
                    "form_errors": errors,
                    "form_values": {
                        "travel_request": travel_request_id,
                        "title": title,
                        "meeting_date": meeting_date,
                        "venue": venue,
                    },
                },
            )

        register = AttendanceRegister.objects.create(
            travel_request=travel_request,
            title=title,
            meeting_date=meeting_date,
            venue=venue,
            status="DRAFT",
            created_by=request.user,
        )

        if travel_request:
            lines = []
            for traveller in travel_request.travellers.all().order_by("id"):
                lines.append(
                    AttendanceRegisterLine(
                        register=register,
                        travel_traveller=traveller,
                        internal_user=traveller.internal_user,
                        full_name=traveller.full_name,
                        organisation="MERA" if traveller.internal_user else "",
                        position=traveller.grade or "",
                        email=getattr(traveller.internal_user, "email", "") if traveller.internal_user else "",
                        grade=traveller.grade or "",
                        is_external=traveller.is_external,
                        attendance_date=register.meeting_date,
                        attended=False,
                        password_confirmed=False,
                    )
                )
            if lines:
                AttendanceRegisterLine.objects.bulk_create(lines)

        return redirect("admin_assist:attendance_register_detail", register_id=register.id)

    return render(
        request,
        "admin_assist/attendance_register_list.html",
        {
            "draft_registers": draft_registers,
            "open_registers": open_registers,
            "completed_registers": completed_registers,
            "available_travels": available_travels,
            "form_errors": [],
            "form_values": {
                "travel_request": "",
                "title": "",
                "meeting_date": timezone.localdate().isoformat(),
                "venue": "",
            },
        },
    )

@login_required
def attendance_register_detail(request, register_id):
    if not request.user.groups.filter(name="HR_ADMIN_ASSIST").exists():
        return redirect("core:dashboard")

    User = get_user_model()

    register = get_object_or_404(
        AttendanceRegister.objects.select_related(
            "travel_request",
            "created_by",
        ),
        pk=register_id,
    )

    active_users = User.objects.filter(
        is_active=True,
    ).order_by("first_name", "last_name", "username")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "open_register" and register.status == "DRAFT":
            register.status = "OPEN"
            register.opened_at = timezone.now()
            register.save(update_fields=["status", "opened_at"])

        elif action == "complete_register" and register.status == "OPEN":
            if not register.lines.exists():
                messages.error(request, "You cannot complete a register with no attendees.")
                return redirect("admin_assist:attendance_register_detail", register_id=register.id)

            register.status = "COMPLETED"
            register.completed_at = timezone.now()
            register.save(update_fields=["status", "completed_at"])

            from accounts.models import AccountsAttendanceReview

            AccountsAttendanceReview.objects.get_or_create(
                attendance_register=register,
                defaults={"status": "PENDING"},
            )
            from accounts.models import AccountsAttendanceReview

            AccountsAttendanceReview.objects.get_or_create(
                attendance_register=register,
                defaults={"status": "PENDING"},
            )
        elif action == "add_internal_attendee":
            internal_user_id = (request.POST.get("internal_user") or "").strip()
            attendance_date = (request.POST.get("attendance_date") or "").strip()

            internal_user = None
            if internal_user_id:
                internal_user = User.objects.filter(pk=internal_user_id, is_active=True).first()

            if internal_user:
                full_name = internal_user.get_full_name() or internal_user.username

                parts = full_name.strip().split()
                first_name = parts[0] if parts else ""
                last_name = parts[-1] if len(parts) > 1 else ""

                hr_data = get_hr_profile_by_name(first_name, last_name)

                position = hr_data["position"] if hr_data else ""

                AttendanceRegisterLine.objects.create(
                    register=register,
                    internal_user=internal_user,
                    full_name=full_name,
                    organisation="MERA",
                    position=position,
                    email=getattr(internal_user, "email", "") or "",
                    grade="",
                    is_external=False,
                    attendance_date=attendance_date or register.meeting_date,
                    attended=False,
                    password_confirmed=False,
                )

        elif action == "add_external_attendee":
            full_name = (request.POST.get("external_full_name") or "").strip()
            organisation = (request.POST.get("external_organisation") or "").strip()
            email = (request.POST.get("external_email") or "").strip()
            position = (request.POST.get("external_position") or "").strip()
            attendance_date = (request.POST.get("external_attendance_date") or "").strip()

            matched_profile = None

            if full_name and email:
                matched_profile = ExternalAttendeeProfile.objects.filter(
                    full_name__iexact=full_name,
                    email__iexact=email,
                    is_active=True,
                ).first()

            elif full_name:
                matched_profile = ExternalAttendeeProfile.objects.filter(
                    full_name__iexact=full_name,
                    is_active=True,
                ).first()

            elif email:
                matched_profile = ExternalAttendeeProfile.objects.filter(
                    email__iexact=email,
                    is_active=True,
                ).first()

            if matched_profile:
                if not organisation:
                    organisation = matched_profile.organisation or ""
                if not position:
                    position = matched_profile.position or ""
                if not email:
                    email = matched_profile.email or ""

                matched_profile.full_name = full_name or matched_profile.full_name
                matched_profile.email = email or matched_profile.email
                matched_profile.organisation = organisation or matched_profile.organisation
                matched_profile.position = position or matched_profile.position
                matched_profile.last_seen_at = timezone.now()
                matched_profile.save(
                    update_fields=[
                        "full_name",
                        "email",
                        "organisation",
                        "position",
                        "last_seen_at",
                        "updated_at",
                    ]
                )
            elif full_name:
                ExternalAttendeeProfile.objects.create(
                    full_name=full_name,
                    email=email,
                    organisation=organisation,
                    position=position,
                    is_active=True,
                    last_seen_at=timezone.now(),
                )

            existing_line = None

            if full_name and email:
                existing_line = register.lines.filter(
                    is_external=True,
                    full_name__iexact=full_name,
                    email__iexact=email,
                ).first()
            elif full_name:
                existing_line = register.lines.filter(
                    is_external=True,
                    full_name__iexact=full_name,
                ).first()

            if existing_line:
                return redirect("admin_assist:attendance_register_detail", register_id=register.id)

            if full_name:
                AttendanceRegisterLine.objects.create(
                    register=register,
                    full_name=full_name,
                    organisation=organisation,
                    position=position,
                    email=email,
                    grade="",
                    is_external=True,
                    attendance_date=attendance_date or register.meeting_date,
                    attended=False,
                    password_confirmed=False,
                )
        elif action == "confirm_internal_attendance":
            line_id = (request.POST.get("line_id") or "").strip()
            domain_password = (request.POST.get("domain_password") or "").strip()

            line = register.lines.filter(
                pk=line_id,
                is_external=False,
                internal_user__isnull=False,
            ).select_related("internal_user").first()

            if line and domain_password:
                auth_user = authenticate(
                    request,
                    username=line.internal_user.username,
                    password=domain_password,
                )

                if auth_user is not None:
                    line.attended = True
                    line.password_confirmed = True
                    line.password_confirmed_at = timezone.now()
                    line.marked_at = timezone.now()
                    if not line.attendance_date:
                        line.attendance_date = register.meeting_date
                    line.save(
                        update_fields=[
                            "attended",
                            "password_confirmed",
                            "password_confirmed_at",
                            "marked_at",
                            "attendance_date",
                        ]
                    )

        elif action == "save_external_signature":
            line_id = (request.POST.get("line_id") or "").strip()
            signature_data = (request.POST.get("signature_data") or "").strip()

            line = register.lines.filter(
                pk=line_id,
                is_external=True,
            ).first()

            if line and signature_data:
                import base64
                from django.core.files.base import ContentFile

                try:
                    format, imgstr = signature_data.split(";base64,")
                    ext = format.split("/")[-1]

                    file_name = f"signature_{line.id}.{ext}"
                    file = ContentFile(base64.b64decode(imgstr), name=file_name)

                    line.external_signature = file
                    line.attended = True
                    line.marked_at = timezone.now()
                    if not line.attendance_date:
                        line.attendance_date = register.meeting_date

                    line.save(
                        update_fields=[
                            "external_signature",
                            "attended",
                            "marked_at",
                            "attendance_date",
                        ]
                    )
                except Exception:
                    pass

        elif action == "upload_external_id":
            line_id = (request.POST.get("line_id") or "").strip()
            id_file = request.FILES.get("external_id_image")

            line = register.lines.filter(
                pk=line_id,
                is_external=True,
            ).first()

            if line and id_file:
                line.external_id_image = id_file
                line.save(update_fields=["external_id_image"])

        elif action == "update_amount_paid":
            line_id = (request.POST.get("line_id") or "").strip()
            amount_raw = (request.POST.get("amount_paid") or "0").strip()

            line = register.lines.filter(
                pk=line_id,
                is_external=True,
            ).first()

            if line:
                from decimal import Decimal, InvalidOperation

                try:
                    amount_paid = Decimal(amount_raw.replace(",", ""))
                except (InvalidOperation, AttributeError):
                    amount_paid = Decimal("0.00")

                if amount_paid < 0:
                    amount_paid = Decimal("0.00")

                line.amount_paid = amount_paid
                line.save(update_fields=["amount_paid"])

        return redirect("admin_assist:attendance_register_detail", register_id=register.id)

    lines = register.lines.select_related(
        "internal_user",
        "travel_traveller",
    ).order_by("id")

    return render(
        request,
        "admin_assist/attendance_register_detail.html",
        {
            "register": register,
            "lines": lines,
            "active_users": active_users,
        },
    )

@login_required
def external_attendee_lookup(request):
    if not request.user.groups.filter(name="HR_ADMIN_ASSIST").exists():
        return JsonResponse({"results": []})

    q = (request.GET.get("q") or "").strip()

    if len(q) < 2:
        return JsonResponse({"results": []})

    profiles = (
        ExternalAttendeeProfile.objects.filter(is_active=True, full_name__icontains=q)
        .order_by("full_name", "email")[:10]
    )

    results = [
        {
            "id": p.id,
            "full_name": p.full_name,
            "email": p.email or "",
            "organisation": p.organisation or "",
            "position": p.position or "",
        }
        for p in profiles
    ]

    return JsonResponse({"results": results})
