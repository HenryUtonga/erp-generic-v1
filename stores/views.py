from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models
from django.shortcuts import redirect, render, get_object_or_404
from django.http import HttpResponseForbidden
from django.contrib.auth import authenticate

from core.models import EmailQueue
from django.urls import reverse
import logging

from .forms import StoreItemForm, StoreRequestForm
from .models import StoreAction, StoreItem, StoreRequest
from django.contrib.auth.models import Group
from django.shortcuts import get_object_or_404
from accounts.models import AccountsSupplier

from django.contrib.auth.models import Group
from .models import StoreItem, StoreRestockRequest, StoreRestockItem, StoreRestockAttachment, StoreRestockDocument
from .models import StoreRestockRequest, StoreRestockItem
from django.utils import timezone
import uuid


notify_logger = logging.getLogger(__name__)


def _stores_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _safe_send_stores_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([(r or "").strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    try:
        EmailQueue.objects.create(
            subject=subject,
            body=body,
            recipients=",".join(recipients),
            status="PENDING",
        )
    except Exception:
        notify_logger.exception("Failed to queue stores workflow email: %s", subject)


def _stores_request_link(request, store_request):
    return request.build_absolute_uri(reverse("stores:request_review", args=[store_request.id]))


def _stores_restock_link(request, restock_request):
    return request.build_absolute_uri(reverse("stores:restock_review", args=[restock_request.id]))

def _save_restock_documents(restock, request):
    urls = request.POST.getlist("quotation_document_urls")
    titles = request.POST.getlist("quotation_document_titles")
    handles = request.POST.getlist("quotation_document_handles")

    restock.documents.all().delete()

    seen = set()

    for index, url in enumerate(urls):
        url = (url or "").strip()
        if not url or url in seen:
            continue

        seen.add(url)

        title = (titles[index] if index < len(titles) else "").strip()
        handle = (handles[index] if index < len(handles) else "").strip()

        StoreRestockDocument.objects.create(
            restock=restock,
            title=title or "Quotation document",
            url=url,
            handle=handle,
            added_by=request.user,
        )

@login_required
def item_create(request):
    if not request.user.groups.filter(name="STORES_MANAGER").exists():
        return HttpResponseForbidden("You do not have permission to add store items.")

    if request.method == "POST":
        form = StoreItemForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Store item added successfully.")
            return redirect("stores:index")
        messages.error(request, "Please correct the errors below.")
    else:
        form = StoreItemForm()

    return render(request, "stores/item_create.html", {"form": form})


@login_required
def request_create(request):
    if request.method == "POST":
        form = StoreRequestForm(request.POST)
        if form.is_valid():
            approver_group = Group.objects.filter(name="STORES_REQUISITION_APPROVER").first()

            if not approver_group:
                form.add_error(None, "Stores requisition approver group is not configured.")
                return render(request, "stores/request_create.html", {"form": form})

            approver = approver_group.user_set.first()

            if not approver:
                form.add_error(None, "No Stores Requisition Approver user is configured.")
                return render(request, "stores/request_create.html", {"form": form})

            store_request = form.save(commit=False)
            store_request.requester = request.user
            store_request.status = "SUBMITTED"
            store_request.current_holder = approver
            store_request.current_group = None
            store_request.save()

            StoreAction.objects.create(
                store_request=store_request,
                action="REQUESTED",
                action_by=request.user,
                comment="Stores requisition submitted.",
            )

            _safe_send_stores_email(
                subject=f"Stores Requisition Submitted: {store_request.id}",
                body=(
                    f"A stores requisition has been submitted and requires your approval.\n\n"
                    f"Request ID: {store_request.id}\n"
                    f"Item: {store_request.item.name}\n"
                    f"Quantity Requested: {store_request.quantity_requested}\n"
                    f"Requested by: {request.user.get_full_name() or request.user.username}\n\n"
                    f"Open request: {_stores_request_link(request, store_request)}\n"
                ),
                recipients=[_stores_user_email(approver)],
            )

            messages.success(request, "Stores requisition submitted successfully.")
            return redirect("stores:index")

        messages.error(request, "Please correct the errors below.")
    else:
        form = StoreRequestForm()

    return render(request, "stores/request_create.html", {"form": form})

@login_required
def index(request):
    user_groups = request.user.groups.all()
    is_stores_manager = request.user.groups.filter(name="STORES_MANAGER").exists()
    is_approver = request.user.groups.filter(name="STORES_REQUISITION_APPROVER").exists()
    can_manage_inventory = request.user.groups.filter(name="STORES_MANAGER").exists()

    if request.method == "POST" and request.POST.get("form_name") == "create_store_item":
        if not can_manage_inventory:
            messages.error(request, "You do not have permission to add store items.")
            return redirect("stores:index")

        item_form = StoreItemForm(request.POST)
        if item_form.is_valid():
            item_form.save()
            messages.success(request, "Store item added successfully.")
            return redirect("stores:index")
        else:
            messages.error(request, "Please correct the errors in the item form.")
    else:
        item_form = StoreItemForm()

    my_in_progress = (
        StoreRequest.objects.filter(requester=request.user)
        .filter(status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"])
        .select_related("item", "current_holder", "current_group")
        .order_by("-created_at")
    )

    my_completed = (
        StoreRequest.objects.filter(requester=request.user)
        .exclude(status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"])
        .select_related("item", "current_holder", "current_group")
        .order_by("-updated_at", "-created_at")
    )

    can_action_requests = request.user.groups.filter(
        name__in=["STORES_MANAGER", "STORES_REQUISITION_APPROVER"]
    ).exists()

    needs_action = StoreRequest.objects.none()
    actioned = StoreRequest.objects.none()

    if can_action_requests:
        needs_action = (
            StoreRequest.objects.filter(
                models.Q(current_holder=request.user) |
                models.Q(current_group__in=user_groups)
            )
            .exclude(requester=request.user)
            .select_related("item", "requester", "current_holder", "current_group")
            .distinct()
            .order_by("-created_at")
        )

        actioned_ids = StoreAction.objects.filter(
            action_by=request.user
        ).values_list("store_request_id", flat=True)

        actioned = (
            StoreRequest.objects.filter(
                id__in=actioned_ids
            )
            .exclude(
                requester=request.user
            )
            .exclude(
                status__in=["DRAFT", "SUBMITTED", "ENDORSED", "APPROVED", "READY_FOR_PICKUP"]
            )
            .select_related("item", "requester", "current_holder", "current_group")
            .distinct()
            .order_by("-updated_at", "-created_at")
        )

    low_stock_items = (
        StoreItem.objects.filter(quantity_available__lte=models.F("reorder_level"))
        .select_related("category")
        .order_by("name")
    )

    all_items = (
        StoreItem.objects.select_related("category")
        .order_by("category__name", "name")
    )

    can_action_restock = request.user.groups.filter(
        name__in=["STORES_MANAGER", "DIRECTOR_FINANCE", "ACCOUNTS"]
    ).exists()

    restock_needs_action = StoreRestockRequest.objects.none()
    processed_restock_requests = StoreRestockRequest.objects.none()

    if can_action_restock:
        restock_needs_action = (
            StoreRestockRequest.objects.filter(
                models.Q(current_holder=request.user) |
                models.Q(current_group__in=user_groups)
            )
            .select_related("created_by", "current_holder", "current_group")
            .distinct()
            .order_by("-created_at")
        )
        if request.user.groups.filter(name="DIRECTOR_FINANCE").exists():
            processed_restock_requests = (
                StoreRestockRequest.objects.filter(
                    status__in=["APPROVED_FINANCE", "REJECTED"]
                )
                .exclude(
                    models.Q(current_holder=request.user) |
                    models.Q(current_group__in=user_groups)
                )
                .select_related("created_by", "current_holder", "current_group")
                .distinct()
                .order_by("-updated_at", "-created_at")
            )
        elif request.user.groups.filter(name="ACCOUNTS").exists():
            processed_restock_requests = (
                StoreRestockRequest.objects.filter(
                    status__in=["FUNDED", "COMPLETED", "REJECTED", "APPROVED_FINANCE"]
                )
                .exclude(
                    models.Q(current_holder=request.user) |
                    models.Q(current_group__in=user_groups)
                )
                .select_related("created_by", "current_holder", "current_group")
                .distinct()
                .order_by("-updated_at", "-created_at")
            )

        elif request.user.groups.filter(name="STORES_MANAGER").exists():
            processed_restock_requests = (
                StoreRestockRequest.objects.filter(
                    status="COMPLETED"
                )
                .select_related("created_by", "current_holder", "current_group")
                .distinct()
                .order_by("-updated_at", "-created_at")
            )

    context = {
        "item_form": item_form,
        "my_in_progress": my_in_progress,
        "my_completed": my_completed,
        "needs_action": needs_action,
        "actioned": actioned,
        "low_stock_items": low_stock_items,
        "all_items": all_items,
        "can_action_requests": can_action_requests,
        "can_manage_inventory": can_manage_inventory,
        "is_stores_manager": is_stores_manager,
        "is_approver": is_approver,
        "restock_needs_action": restock_needs_action,
        "processed_restock_requests": processed_restock_requests,
        "can_action_restock": can_action_restock,
    }
    return render(request, "stores/index.html", context)

@login_required
def submit_request(request, pk):
    store_request = get_object_or_404(StoreRequest, pk=pk)

    # Only creator can submit
    if store_request.requester != request.user:
        return HttpResponseForbidden("You cannot submit this request.")

    if store_request.status != "DRAFT":
        messages.error(request, "Only draft requests can be submitted.")
        return redirect("stores:index")

    # =========================
    # FIND APPROVER (PERSON, NOT GROUP)
    # =========================
    approver_group = Group.objects.get(name="STORES_REQUISITION_APPROVER")
    approver = approver_group.user_set.first()

    if not approver:
        messages.error(request, "No Stores Approver configured.")
        return redirect("stores:index")

    # =========================
    # UPDATE WORKFLOW
    # =========================
    store_request.status = "SUBMITTED"
    store_request.current_holder = approver   # 🔥 PERSON
    store_request.current_group = None        # 🔥 CLEAR GROUP
    store_request.save()

    # Audit log
    StoreAction.objects.create(
        store_request=store_request,
        action="REQUESTED",
        action_by=request.user,
        comment="Request submitted"
    )

    messages.success(request, "Request submitted successfully.")
    return redirect("stores:index")

@login_required
def approve_request(request, pk):
    store_request = get_object_or_404(StoreRequest, pk=pk)

    if store_request.current_holder != request.user:
        return HttpResponseForbidden("You cannot approve this request.")

    if store_request.status != "SUBMITTED":
        messages.error(request, "Only submitted requests can be approved.")
        return redirect("stores:index")

    manager_group = Group.objects.get(name="STORES_MANAGER")
    manager = manager_group.user_set.first()

    if not manager:
        messages.error(request, "No Stores Manager configured.")
        return redirect("stores:index")

    store_request.status = "APPROVED"
    store_request.current_holder = manager
    store_request.current_group = None
    store_request.approved_quantity = store_request.quantity_requested
    store_request.save()

    StoreAction.objects.create(
        store_request=store_request,
        action="APPROVED",
        action_by=request.user,
        comment="Stores requisition approved and forwarded to Stores Manager.",
    )

    _safe_send_stores_email(
        subject=f"Stores Requisition Approved: Request {store_request.id}",
        body=(
            f"Your stores requisition has been approved.\n\n"
            f"Request ID: {store_request.id}\n"
            f"Item: {store_request.item.name}\n"
            f"Approved Quantity: {store_request.approved_quantity}\n"
            f"Status: {store_request.status}\n\n"
            f"Open request: {_stores_request_link(request, store_request)}\n"
        ),
        recipients=[_stores_user_email(store_request.requester)],
    )

    messages.success(request, "Stores requisition approved successfully.")
    return redirect("stores:index")


@login_required
def reject_request(request, pk):
    store_request = get_object_or_404(StoreRequest, pk=pk)

    if store_request.current_holder != request.user:
        return HttpResponseForbidden("You cannot reject this request.")

    if store_request.status != "SUBMITTED":
        messages.error(request, "Only submitted requests can be rejected.")
        return redirect("stores:index")

    store_request.status = "REJECTED"
    store_request.current_holder = None
    store_request.current_group = None
    store_request.save()

    StoreAction.objects.create(
        store_request=store_request,
        action="REJECTED",
        action_by=request.user,
        comment="Stores requisition rejected.",
    )

    _safe_send_stores_email(
        subject=f"Stores Requisition Rejected: Request {store_request.id}",
        body=(
            f"Your stores requisition has been rejected.\n\n"
            f"Request ID: {store_request.id}\n"
            f"Item: {store_request.item.name}\n"
            f"Quantity Requested: {store_request.quantity_requested}\n"
            f"Status: {store_request.status}\n\n"
            f"Open request: {_stores_request_link(request, store_request)}\n"
        ),
        recipients=[_stores_user_email(store_request.requester)],
    )

    messages.success(request, "Stores requisition rejected.")
    return redirect("stores:index")

@login_required
def ready_for_pickup(request, pk):
    store_request = get_object_or_404(StoreRequest, pk=pk)

    if store_request.current_holder != request.user:
        return HttpResponseForbidden("You cannot action this request.")

    if not request.user.groups.filter(name="STORES_MANAGER").exists():
        return HttpResponseForbidden("Only the Stores Manager can mark items ready for pickup.")

    if store_request.status != "APPROVED":
        messages.error(request, "Only approved requests can be marked ready for pickup.")
        return redirect("stores:index")

    store_request.status = "READY_FOR_PICKUP"
    store_request.current_holder = request.user
    store_request.current_group = None
    store_request.save()

    StoreAction.objects.create(
        store_request=store_request,
        action="READY",
        action_by=request.user,
        comment="Items prepared and marked ready for pickup.",
    )

    _safe_send_stores_email(
        subject=f"Stores Items Ready for Pickup: Request {store_request.id}",
        body=(
            f"Your requested stores items are ready for pickup.\n\n"
            f"Request ID: {store_request.id}\n"
            f"Item: {store_request.item.name}\n"
            f"Approved Quantity: {store_request.approved_quantity}\n"
            f"Status: {store_request.status}\n\n"
            f"Open request: {_stores_request_link(request, store_request)}\n"
        ),
        recipients=[_stores_user_email(store_request.requester)],
    )

    messages.success(request, "Request marked ready for pickup.")
    return redirect("stores:index")

@login_required
def confirm_collection(request, pk):
    store_request = get_object_or_404(
        StoreRequest.objects.select_related("item", "requester"),
        pk=pk,
    )

    if store_request.current_holder != request.user:
        return HttpResponseForbidden("You cannot action this request.")

    if not request.user.groups.filter(name="STORES_MANAGER").exists():
        return HttpResponseForbidden("Only the Stores Manager can confirm collection.")

    if store_request.status != "READY_FOR_PICKUP":
        messages.error(request, "Only requests marked ready for pickup can be collected.")
        return redirect("stores:index") 

    requester_password = (request.POST.get("requester_password") or "").strip()

    if not requester_password:
        messages.error(request, "Please enter the requester's domain password.")
        return redirect("stores:index")

    auth_user = authenticate(
        request,
        username=store_request.requester.username,
        password=requester_password,
    )

    if not auth_user:
        messages.error(request, "Requester domain password is incorrect.")
        return redirect("stores:index")

    quantity_to_deduct = store_request.approved_quantity or store_request.quantity_requested

    if store_request.item.quantity_available < quantity_to_deduct:
        messages.error(request, "Insufficient stock available to complete this collection.")
        return redirect("stores:index")

    item = store_request.item
    item.quantity_available -= quantity_to_deduct
    item.save(update_fields=["quantity_available", "updated_at"])

    store_request.status = "COLLECTED"
    store_request.current_holder = None
    store_request.current_group = None
    store_request.save(update_fields=["status", "current_holder", "current_group", "updated_at"])

    StoreAction.objects.create(
        store_request=store_request,
        action="COLLECTED",
        action_by=request.user,
        comment=f"Items collected by requester after password confirmation. Quantity issued: {quantity_to_deduct}.",
    )

    _safe_send_stores_email(
        subject=f"Stores Collection Confirmed: Request {store_request.id}",
        body=(
            f"Your stores collection has been confirmed successfully.\n\n"
            f"Request ID: {store_request.id}\n"
            f"Item: {store_request.item.name}\n"
            f"Collected Quantity: {quantity_to_deduct}\n"
            f"Status: {store_request.status}\n\n"
            f"Open request: {_stores_request_link(request, store_request)}\n"
        ),
        recipients=[_stores_user_email(store_request.requester)],
    )

    messages.success(request, "Collection confirmed successfully and stock deducted.")
    return redirect("stores:index")

@login_required
def request_review(request, pk):
    store_request = get_object_or_404(
        StoreRequest.objects.select_related(
            "item",
            "requester",
            "current_holder",
            "current_group",
        ),
        pk=pk,
    )

    user_groups = request.user.groups.all()
    is_stores_manager = request.user.groups.filter(name="STORES_MANAGER").exists()
    is_approver = request.user.groups.filter(name="STORES_REQUISITION_APPROVER").exists()
    is_creator = store_request.requester == request.user
    is_current_holder = store_request.current_holder == request.user if store_request.current_holder else False
    is_in_group = store_request.current_group in user_groups if store_request.current_group else False

    allowed = is_creator or is_current_holder or is_in_group

    if not allowed:
        return HttpResponseForbidden("You do not have permission to view this request.")

    actions = StoreAction.objects.filter(
        store_request=store_request
    ).select_related("action_by").order_by("-created_at")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if not is_current_holder:
            return HttpResponseForbidden("You do not have permission to action this request.")

        if action == "approve":
            return redirect("stores:approve_request", pk=store_request.pk)

        if action == "reject":
            return redirect("stores:reject_request", pk=store_request.pk)

    context = {
        "req": store_request,
        "actions": actions,
        "is_creator": is_creator,
        "is_current_holder": is_current_holder,
        "is_stores_manager": is_stores_manager,
        "is_approver": is_approver,
    }

    return render(request, "stores/request_review.html", context)

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

@login_required
def inventory_view(request):
    if not request.user.groups.filter(name="STORES_MANAGER").exists():
        return HttpResponseForbidden("You do not have permission to view inventory.")

    items = (
        StoreItem.objects
        .select_related("category")
        .order_by("category__name", "name")
    )

    low_stock_items = items.filter(quantity_available__lte=models.F("reorder_level"))

    context = {
        "items": items,
        "low_stock_items": low_stock_items,
    }

    return render(request, "stores/inventory.html", context)

from django.contrib.auth.models import Group
from .models import StoreRestockRequest, StoreRestockItem
from django.utils import timezone
import uuid

@login_required
def restock_create(request):
    if not request.user.groups.filter(name="STORES_MANAGER").exists():
        return HttpResponseForbidden("You do not have permission to create restock requests.")

    items = StoreItem.objects.select_related("category").order_by("name")
    low_stock_items = items.filter(quantity_available__lte=models.F("reorder_level"))
    suppliers = AccountsSupplier.objects.filter(is_active=True).order_by("name")

    if request.method == "POST":
        selected_items = request.POST.getlist("item_ids")
        requested_amount = request.POST.get("requested_amount") or 0
        supplier_id = request.POST.get("supplier")
        attachments = request.FILES.getlist("attachments")

        if not selected_items:
            messages.error(request, "Select at least one item.")
            return redirect("stores:restock_create")
        if not supplier_id:
            messages.error(request, "Please select a supplier.")
            return redirect("stores:restock_create")

        # generate reference
        reference = f"RESTOCK-{timezone.now().strftime('%Y%m%d%H%M%S')}"

        restock = StoreRestockRequest.objects.create(
            reference=reference,
            created_by=request.user,
            status="SUBMITTED",
            requested_amount=requested_amount,
            supplier_id=supplier_id,
        )

        # assign to Director of Finance (PERSON, not group)
        finance_group = Group.objects.get(name="DIRECTOR_FINANCE")
        approver = finance_group.user_set.first()

        if not approver:
            messages.error(request, "No Director of Finance configured.")
            return redirect("stores:index")

        restock.current_holder = approver
        restock.current_group = None
        restock.save(update_fields=["current_holder", "current_group"])    

        # create line items
        for item_id in selected_items:
            qty = request.POST.get(f"qty_{item_id}") or 0

            if int(qty) > 0:
                StoreRestockItem.objects.create(
                    restock=restock,
                    item_id=item_id,
                    requested_quantity=qty,
                )
        _save_restock_documents(restock, request)

        _safe_send_stores_email(
            subject=f"Stores Restock Request Submitted: {restock.reference}",
            body=(
                f"A stores restock request has been submitted and requires your approval.\n\n"
                f"Reference: {restock.reference}\n"
                f"Requested Amount: {restock.requested_amount}\n"
                f"Supplier: {restock.supplier.name if restock.supplier else '—'}\n"
                f"Submitted by: {request.user.get_full_name() or request.user.username}\n\n"
                f"Open request: {_stores_restock_link(request, restock)}\n"
            ),
            recipients=[_stores_user_email(approver)],
        )

        messages.success(request, "Restock request submitted to Director of Finance.")
        return redirect("stores:index")

    context = {
        "items": items,
        "low_stock_items": low_stock_items,
        "suppliers": suppliers,
    }

    return render(request, "stores/restock_create.html", context)

@login_required
def restock_review(request, pk):
    restock = get_object_or_404(
        StoreRestockRequest.objects.prefetch_related("items__item", "attachments"),
        pk=pk,
    )

    user_groups = request.user.groups.all()

    is_creator = restock.created_by == request.user
    is_current_holder = restock.current_holder == request.user if restock.current_holder else False
    is_in_group = restock.current_group in user_groups if restock.current_group else False

    allowed = is_creator or is_current_holder or is_in_group

    if not allowed:
        return HttpResponseForbidden("You do not have permission to view this request.")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        # Only Finance can act
        if not is_current_holder:
            return HttpResponseForbidden("You cannot action this request.")

        # =========================
        # UPDATE APPROVED QUANTITIES
        # =========================
        for item in restock.items.all():
            qty = int(request.POST.get(f"approved_qty_{item.id}") or 0)
            item.approved_quantity = qty
            item.save(update_fields=["approved_quantity"])

        if action == "approve" and restock.status == "SUBMITTED":
            return redirect("stores:restock_approve", pk=restock.pk)

        if action == "reject" and restock.status == "SUBMITTED":
            return redirect("stores:restock_reject", pk=restock.pk)

        if action == "finalize" and restock.status == "FUNDED":
            return redirect("stores:restock_finalize", pk=restock.pk)

    context = {
        "restock": restock,
        "items": restock.items.all(),
        "attachments": restock.attachments.all(),
        "is_creator": is_creator,
        "is_current_holder": is_current_holder,
    }

    return render(request, "stores/restock_review.html", context)

@login_required
def restock_approve(request, pk):
    restock = get_object_or_404(
        StoreRestockRequest.objects.prefetch_related("items__item"),
        pk=pk,
    )

    if restock.current_holder != request.user:
        return HttpResponseForbidden("You cannot approve this restock request.")

    if restock.status != "SUBMITTED":
        messages.error(request, "Only submitted restock requests can be approved.")
        return redirect("stores:index")

    # =========================
    # CREATE ACCOUNTS ENTRY
    # =========================
    from accounts.models import AccountsPreparedPaymentLine

    supplier = restock.supplier

    AccountsPreparedPaymentLine.objects.create(
        source_type="RESTOCK_PAYMENT",
        restock_request=restock,
        beneficiary_name=supplier.name if supplier else "Stores Restock",
        description=f"Restock: {restock.reference}",
        amount=restock.requested_amount,
        bank_name=supplier.bank_name if supplier else "",
        account_name=supplier.account_name if supplier else "",
        account_number=supplier.account_number if supplier else "",
        sort_code=supplier.sort_code if supplier else "",
    )

    # =========================
    # ROUTE TO ACCOUNTS
    # =========================
    accounts_group = Group.objects.get(name="ACCOUNTS")
    accounts_user = accounts_group.user_set.first()

    if not accounts_user:
        messages.error(request, "No Accounts user is configured.")
        return redirect("stores:index")

    restock.status = "IN_ACCOUNTS"
    restock.current_holder = accounts_user
    restock.current_group = None
    restock.save(update_fields=["status", "current_holder", "current_group", "updated_at"])

    # Notify Stores Manager
    stores_group = Group.objects.get(name="STORES_MANAGER")
    stores_manager = stores_group.user_set.first()

    if stores_manager:
        _safe_send_stores_email(
            subject=f"Restock Approved by Finance: {restock.reference}",
            body=(
                f"Your stores restock request has been approved by the Director of Finance.\n\n"
                f"Reference: {restock.reference}\n"
                f"Approved Amount: {restock.requested_amount}\n"
                f"Status: {restock.status}\n\n"
                f"Open request: {_stores_restock_link(request, restock)}\n"
            ),
            recipients=[_stores_user_email(stores_manager)],
        )

    messages.success(request, "Restock approved and sent to Accounts.")
    return redirect("stores:index")

@login_required
def restock_reject(request, pk):
    restock = get_object_or_404(StoreRestockRequest, pk=pk)

    if restock.current_holder != request.user:
        return HttpResponseForbidden("You cannot reject this restock request.")

    if restock.status != "SUBMITTED":
        messages.error(request, "Only submitted restock requests can be rejected.")
        return redirect("stores:index")

    restock.status = "REJECTED"
    restock.current_holder = None
    restock.current_group = None
    restock.save(update_fields=["status", "current_holder", "current_group", "updated_at"])

    # Notify Stores Manager
    stores_group = Group.objects.get(name="STORES_MANAGER")
    stores_manager = stores_group.user_set.first()

    if stores_manager:
        _safe_send_stores_email(
            subject=f"Restock Rejected: {restock.reference}",
            body=(
                f"Your stores restock request has been rejected by the Director of Finance.\n\n"
                f"Reference: {restock.reference}\n"
                f"Requested Amount: {restock.requested_amount}\n"
                f"Status: {restock.status}\n\n"
                f"Open request: {_stores_restock_link(request, restock)}\n"
            ),
            recipients=[_stores_user_email(stores_manager)],
        )

    messages.success(request, "Restock request rejected.")
    return redirect("stores:index")

@login_required
def restock_finalize(request, pk):
    restock = get_object_or_404(
        StoreRestockRequest.objects.prefetch_related("items__item"),
        pk=pk,
    )

    if restock.current_holder != request.user:
        return HttpResponseForbidden("You cannot finalize this restock request.")

    if restock.status == "COMPLETED":
        messages.error(request, "This restock request has already been finalized and stock was already updated.")
        return redirect("stores:index")

    if restock.status != "FUNDED":
        messages.error(request, "Only funded restock requests can be finalized.")
        return redirect("stores:index")

    if request.method == "POST":
        # Update actual quantities and stock
        for item in restock.items.all():
            actual_qty = int(request.POST.get(f"approved_qty_{item.id}") or 0)

            item.actual_quantity = actual_qty
            item.save(update_fields=["actual_quantity"])

            store_item = item.item
            store_item.quantity_available += actual_qty
            store_item.save(update_fields=["quantity_available", "updated_at"])

        restock.status = "COMPLETED"
        restock.current_holder = None
        restock.current_group = None
        restock.save(update_fields=["status", "current_holder", "current_group", "updated_at"])

        messages.success(request, "Stock updated successfully and restock completed.")
        return redirect("stores:index")

    return redirect("stores:index")
