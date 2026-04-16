from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render
from django.shortcuts import render, redirect
from django.contrib import messages
from django.db import models

from memo.models import Memo
from travel.models import TravelRequest
from loan.models import LoanApplication, LoanAction
from stores.models import StoreRequest, StoreAction, StoreRestockRequest
from accounts.models import AccountsPaymentRequest, AccountsPreparedPaymentLine, AccountsBatchItem
from transport.models import TransportVehicle
from admin_assist.models import AdminHotelBooking

def is_auditor(user):
    return user.is_authenticated and user.groups.filter(name="AUDITORS").exists()

@login_required
def enter_audit_mode(request):
    if not is_auditor(request.user):
        messages.error(request, "You are not allowed to enter audit mode.")
        return redirect("core:dashboard")

    request.session["audit_mode"] = True
    messages.success(request, "Audit mode enabled. You are now in read-only mode.")
    return redirect(request.META.get("HTTP_REFERER", "core:dashboard"))


@login_required
def exit_audit_mode(request):
    request.session["audit_mode"] = False
    messages.success(request, "Audit mode disabled. You are now back in normal mode.")
    return redirect(request.META.get("HTTP_REFERER", "core:dashboard"))

def in_er_price_group(user):
    return user.is_authenticated and (
        user.groups.filter(name="ER_Price_Build_Up").exists()
        or is_auditor(user)
    )

@login_required
def dashboard(request):
    user = request.user
    user_groups = user.groups.all()
    user_group_names = list(user.groups.values_list("name", flat=True))

    # MEMO
    memo_is_endorser = user.groups.filter(name="MEMO_ENDORSER").exists()
    memo_is_approver = user.groups.filter(name="CEO").exists()

    if memo_is_endorser:
        memo_needs_action = Memo.objects.filter(
            current_holder=user,
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        )
    elif memo_is_approver:
        memo_needs_action = Memo.objects.filter(
            current_holder=user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        )
    else:
        memo_needs_action = Memo.objects.none()

    memo_my_total = Memo.objects.filter(creator=user).count()

    # TRAVEL
    travel_is_endorser = user.groups.filter(name__endswith="TRAVEL_ENDORSER").exists()
    travel_is_approver = user.groups.filter(name="TRAVEL_APPROVER").exists()

    if travel_is_endorser:
        travel_needs_action = TravelRequest.objects.filter(
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        ).filter(
            models.Q(current_holder=user) |
            models.Q(endorser_group__in=user_group_names)
        )
    elif travel_is_approver:
        travel_needs_action = TravelRequest.objects.filter(
            current_holder=user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        )
    else:
        travel_needs_action = TravelRequest.objects.none()

    travel_my_total = TravelRequest.objects.filter(creator=user).count()

    # LOAN
    loan_action_group_names = [
        "HR_LOAN",
        "LOAN_COMMITTEE",
        "LOAN_COMMITTEE_CHAIR",
        "DIRECTOR_FINANCE",
        "CEO",
    ]

    can_action_loans = user.groups.filter(
        name__in=loan_action_group_names
    ).exists()

    loan_my_total = LoanApplication.objects.filter(applicant=user).count()

    if can_action_loans:
        loan_actioned_ids = LoanAction.objects.filter(
            action_by=user
        ).values_list("loan_application_id", flat=True)

        loan_needs_action = LoanApplication.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).exclude(
            applicant=user
        ).exclude(
            id__in=loan_actioned_ids
        ).distinct()
    else:
        loan_needs_action = LoanApplication.objects.none()

    # STORES REQUISITIONS
    stores_my_in_progress = StoreRequest.objects.filter(
        requester=user,
        status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"],
    )

    stores_my_completed = StoreRequest.objects.filter(
        requester=user
    ).exclude(
        status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"]
    )

    stores_my_total = stores_my_in_progress.count() + stores_my_completed.count()

    can_action_store_requests = user.groups.filter(
        name__in=["STORES_MANAGER", "STORES_REQUISITION_APPROVER"]
    ).exists()

    if can_action_store_requests:
        stores_needs_action = StoreRequest.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).exclude(
            requester=user
        ).distinct()
    else:
        stores_needs_action = StoreRequest.objects.none()

    can_action_restock = user.groups.filter(
        name__in=["STORES_MANAGER", "DIRECTOR_FINANCE", "ACCOUNTS"]
    ).exists()

    if can_action_restock:
        stores_restock_needs_action = StoreRestockRequest.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).distinct()
    else:
        stores_restock_needs_action = StoreRestockRequest.objects.none()

    # ACCOUNTS
    accounts_needs_action = 0
    if user.groups.filter(name="ACCOUNTS").exists():
        batched_travel_ids = AccountsBatchItem.objects.values_list("travel_request_id", flat=True)

        accounts_travel_actions = TravelRequest.objects.filter(
            status="APPROVED"
        ).exclude(
            id__in=batched_travel_ids
        )

        accounts_payment_requests = AccountsPaymentRequest.objects.filter(
            status="PENDING"
        )

        accounts_prepared_lines = AccountsPreparedPaymentLine.objects.filter(
            status__in=["DRAFT", "READY"]
        )

        accounts_needs_action = (
            accounts_travel_actions.count()
            + accounts_payment_requests.count()
            + accounts_prepared_lines.count()
        )

    # TRANSPORT
    transport_needs_action = 0
    if user.groups.filter(name="HR_TRANSPORT").exists():
        approved_travels = TravelRequest.objects.filter(status="APPROVED").prefetch_related(
            "travellers",
            "vehicle_assignments",
        )

        pending_ids = []

        for travel in approved_travels:
            travellers = list(travel.travellers.all())
            pool_travellers = [
                t for t in travellers if t.travel_mode != "COMPANY_CAR"
            ]

            if not pool_travellers:
                continue

            has_assignment = travel.vehicle_assignments.filter(
                is_pool_vehicle=True,
                assigned_driver_user__isnull=False
            ).exists()

            if not has_assignment:
                pending_ids.append(travel.id)

        transport_needs_action = len(pending_ids)

    # ADMIN ASSIST
    admin_assist_needs_action = 0
    if user.groups.filter(name="HR_ADMIN_ASSIST").exists():
        admin_assist_needs_action = TravelRequest.objects.filter(
            status="APPROVED"
        ).exclude(
            admin_hotel_bookings__status="BOOKED"
        ).distinct().count()

    total_pending_approvals = (
        memo_needs_action.count()
        + travel_needs_action.count()
        + loan_needs_action.count()
        + stores_needs_action.count()
        + stores_restock_needs_action.count()
        + accounts_needs_action
        + transport_needs_action
        + admin_assist_needs_action
    )

    total_open_requests = (
        Memo.objects.filter(creator=user).exclude(
            status__in=["APPROVED", "REJECTED", "ARCHIVED"]
        ).count()
        + TravelRequest.objects.filter(creator=user).exclude(
            status__in=["APPROVED", "REJECTED", "CANCELLED"]
        ).count()
        + LoanApplication.objects.filter(applicant=user).exclude(
            status__in=["APPROVED", "REJECTED", "PROCESSED", "CANCELLED"]
        ).count()
        + StoreRequest.objects.filter(
            requester=user,
            status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"]
        ).count()
    )

    context = {
        "is_admin": user.is_staff or user.is_superuser,
        "is_auditor": is_auditor(user),
        "audit_mode": bool(request.session.get("audit_mode", False)),
        "display_name": (user.get_full_name() or user.username),

        "memo_my_total": memo_my_total,
        "travel_my_total": travel_my_total,
        "loan_my_total": loan_my_total,
        "stores_my_total": stores_my_total,

        "memo_needs_action_count": memo_needs_action.count(),
        "travel_needs_action_count": travel_needs_action.count(),
        "loan_needs_action_count": loan_needs_action.count(),
        "stores_needs_action_count": stores_needs_action.count(),
        "stores_restock_needs_action_count": stores_restock_needs_action.count(),

        "accounts_needs_action": accounts_needs_action,
        "transport_needs_action": transport_needs_action,
        "admin_assist_needs_action": admin_assist_needs_action,

        "total_pending_approvals": total_pending_approvals,
        "total_open_requests": total_open_requests,
    }
    return render(request, "core/dashboard.html", context)

@login_required
def action_center(request):
    user = request.user
    user_groups = user.groups.all()
    user_group_names = list(user.groups.values_list("name", flat=True))

    # MEMO ACTIONS
    memo_is_endorser = user.groups.filter(name="MEMO_ENDORSER").exists()
    memo_is_approver = user.groups.filter(name="CEO").exists()

    if memo_is_endorser:
        memo_actions = Memo.objects.filter(
            current_holder=user,
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        ).select_related(
            "creator",
            "current_holder",
            "through_user",
            "memo_type",
        ).order_by("-created_at")
    elif memo_is_approver:
        memo_actions = Memo.objects.filter(
            current_holder=user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        ).select_related(
            "creator",
            "current_holder",
            "through_user",
            "memo_type",
        ).order_by("-created_at")
    else:
        memo_actions = Memo.objects.none()

    # TRAVEL ACTIONS
    travel_is_endorser = user.groups.filter(name__endswith="TRAVEL_ENDORSER").exists()
    travel_is_approver = user.groups.filter(name="TRAVEL_APPROVER").exists()

    if travel_is_endorser:
        travel_actions = TravelRequest.objects.filter(
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        ).filter(
            models.Q(current_holder=user) |
            models.Q(endorser_group__in=user_group_names)
        ).select_related(
            "memo",
            "creator",
            "current_holder",
            "team_leader",
        ).order_by("-created_at")
    elif travel_is_approver:
        travel_actions = TravelRequest.objects.filter(
            current_holder=user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        ).select_related(
            "memo",
            "creator",
            "current_holder",
            "team_leader",
        ).order_by("-created_at")
    else:
        travel_actions = TravelRequest.objects.none()

    # LOAN ACTIONS
    loan_action_group_names = [
        "HR_LOAN",
        "LOAN_COMMITTEE",
        "LOAN_COMMITTEE_CHAIR",
        "DIRECTOR_FINANCE",
        "CEO",
    ]

    can_action_loans = user.groups.filter(
        name__in=loan_action_group_names
    ).exists()

    if can_action_loans:
        loan_actioned_ids = LoanAction.objects.filter(
            action_by=user
        ).values_list("loan_application_id", flat=True)

        loan_actions = LoanApplication.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).exclude(
            applicant=user
        ).exclude(
            id__in=loan_actioned_ids
        ).select_related(
            "loan_type",
            "applicant",
            "current_holder",
            "current_group",
        ).distinct().order_by("-created_at")
    else:
        loan_actions = LoanApplication.objects.none()

    # STORES REQUEST ACTIONS
    can_action_store_requests = user.groups.filter(
        name__in=["STORES_MANAGER", "STORES_REQUISITION_APPROVER"]
    ).exists()

    if can_action_store_requests:
        stores_actions = StoreRequest.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).exclude(
            requester=user
        ).select_related(
            "item",
            "requester",
            "current_holder",
            "current_group",
        ).distinct().order_by("-created_at")
    else:
        stores_actions = StoreRequest.objects.none()

    # STORES RESTOCK ACTIONS
    can_action_restock = user.groups.filter(
        name__in=["STORES_MANAGER", "DIRECTOR_FINANCE", "ACCOUNTS"]
    ).exists()

    if can_action_restock:
        restock_actions = StoreRestockRequest.objects.filter(
            models.Q(current_holder=user) |
            models.Q(current_group__in=user_groups)
        ).select_related(
            "created_by",
            "current_holder",
            "current_group",
        ).distinct().order_by("-created_at")
    else:
        restock_actions = StoreRestockRequest.objects.none()

    # ACCOUNTS ACTIONS
    accounts_travel_actions = TravelRequest.objects.none()
    accounts_payment_actions = AccountsPaymentRequest.objects.none()
    accounts_prepared_actions = AccountsPreparedPaymentLine.objects.none()

    if user.groups.filter(name="ACCOUNTS").exists():
        batched_travel_ids = AccountsBatchItem.objects.values_list("travel_request_id", flat=True)

        accounts_travel_actions = TravelRequest.objects.filter(
            status="APPROVED"
        ).exclude(
            id__in=batched_travel_ids
        ).order_by("-updated_at")

        accounts_payment_actions = AccountsPaymentRequest.objects.select_related(
            "memo"
        ).filter(
            status="PENDING"
        ).order_by("-created_at")

        accounts_prepared_actions = AccountsPreparedPaymentLine.objects.select_related(
            "payment_request",
            "payment_request__memo",
            "loan",
            "restock_request",
        ).filter(
            status__in=["DRAFT", "READY"]
        ).order_by("-updated_at", "-created_at")

    # TRANSPORT ACTIONS
    transport_actions = TravelRequest.objects.none()
    if user.groups.filter(name="HR_TRANSPORT").exists():
        approved_travels = TravelRequest.objects.filter(status="APPROVED").prefetch_related(
            "travellers",
            "vehicle_assignments",
        ).order_by("-updated_at")

        pending_ids = []

        for travel in approved_travels:
            travellers = list(travel.travellers.all())
            pool_travellers = [t for t in travellers if t.travel_mode != "COMPANY_CAR"]

            if not pool_travellers:
                continue

            has_assignment = travel.vehicle_assignments.filter(
                is_pool_vehicle=True,
                assigned_driver_user__isnull=False
            ).exists()

            if not has_assignment:
                pending_ids.append(travel.id)

        transport_actions = TravelRequest.objects.filter(
            id__in=pending_ids
        ).order_by("-updated_at")

    # ADMIN ASSIST ACTIONS
    admin_assist_actions = TravelRequest.objects.none()
    if user.groups.filter(name="HR_ADMIN_ASSIST").exists():
        admin_assist_actions = TravelRequest.objects.filter(
            status="APPROVED",
        ).exclude(
            admin_hotel_bookings__status="BOOKED",
        ).distinct().order_by("-updated_at")

    context = {
        "memo_actions": memo_actions,
        "travel_actions": travel_actions,
        "loan_actions": loan_actions,
        "stores_actions": stores_actions,
        "restock_actions": restock_actions,
        "accounts_travel_actions": accounts_travel_actions,
        "accounts_payment_actions": accounts_payment_actions,
        "accounts_prepared_actions": accounts_prepared_actions,
        "transport_actions": transport_actions,
        "admin_assist_actions": admin_assist_actions,
    }
    return render(request, "core/action_center.html", context)

@user_passes_test(in_er_price_group)
def er_price_build_up(request):
    user = request.user
    return render(request, "core/er_price_build_up.html", {
        "is_admin": user.is_staff or user.is_superuser,
        "is_auditor": is_auditor(user),
        "audit_mode": bool(request.session.get("audit_mode", False)),
        "display_name": (user.get_full_name() or user.username),
    })
