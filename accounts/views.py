from decimal import Decimal
from memo.models import Memo
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import AccountsPreparedPaymentLine
from django.db.models import Q
from .models import AccountsAttendanceReview

import csv

from django.http import HttpResponse
from transport.models import TransportEmployeeProfile

from travel.models import TravelRequest
from .models import (
    AccountsBatch,
    AccountsBatchItem,
    AccountsPaymentRequest,
    AccountsPreparedPaymentLine,
)

from core.models import EmailQueue
from django.urls import reverse
import logging

notify_logger = logging.getLogger(__name__)


def _accounts_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _safe_send_accounts_email(subject: str, body: str, recipients: list[str]) -> None:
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
        notify_logger.exception("Failed to queue accounts workflow email: %s", subject)


def _accounts_batch_link(request, batch):
    return request.build_absolute_uri(reverse("accounts:batch_detail", args=[batch.id]))

def _build_accounts_batch_reference() -> str:
    today = timezone.now().strftime("%Y%m%d")
    last_batch = AccountsBatch.objects.order_by("-id").first()
    next_no = 1 if not last_batch else last_batch.id + 1
    return f"ACCT-BATCH-{today}-{next_no}"

def _sync_payment_request_intake():
    approved_payment_memos = Memo.objects.filter(
        status="APPROVED",
    ).filter(
        Q(memo_type__code="PAYMENT_REQUEST") |
        Q(memo_type__code="ADVANCE_SALARY")
    ).select_related("memo_type")

    for memo in approved_payment_memos:
        AccountsPaymentRequest.objects.get_or_create(
            memo=memo,
            defaults={
                "requested_amount": memo.requested_payment_amount or Decimal("0.00"),
                "status": "PENDING",
            },
        )

@login_required
def index(request):
    _sync_payment_request_intake()
    if request.method == "POST" and request.POST.get("form_name") == "create_accounts_batch":
        selected_ids = request.POST.getlist("travel_ids")

        if not selected_ids:
            messages.error(request, "Select at least one travel to create an accounts batch.")
            return redirect("accounts:index")

        selected_travels = (
            TravelRequest.objects.filter(status="APPROVED", id__in=selected_ids)
            .prefetch_related("travellers", "admin_hotel_bookings")
            .order_by("-updated_at")
        )

        if not selected_travels.exists():
            messages.error(request, "No valid approved travels were selected.")
            return redirect("accounts:index")

        batch = AccountsBatch.objects.create(
            reference=_build_accounts_batch_reference(),
            created_by=request.user,
            status="OPEN",
        )

        batch_total_allowances = Decimal("0.00")
        batch_total_hotel_cost = Decimal("0.00")
        batch_total_transport_cost = Decimal("0.00")
        batch_grand_total = Decimal("0.00")

        for travel in selected_travels:
            hotel_map = {}
            for booking in travel.admin_hotel_bookings.all():
                hotel_map[booking.traveller_id] = booking.total_cost or Decimal("0.00")

            for traveller in travel.travellers.all().order_by("id"):
                allowance_total = traveller.line_total or Decimal("0.00")
                hotel_total = hotel_map.get(traveller.id, Decimal("0.00"))

                AccountsBatchItem.objects.create(
                    batch=batch,
                    travel_request=travel,
                    internal_user=traveller.internal_user,
                    traveller_name=traveller.full_name,
                    grade=traveller.grade or "",
                    allowance_type=traveller.allowance_type or "",
                    destination=traveller.destination.name if traveller.destination else "",
                    purpose=travel.memo.subject if travel.memo else "",
                    total_allowance=allowance_total,
                    total_hotel_cost=hotel_total,
                )

                batch_total_allowances += allowance_total
                batch_total_hotel_cost += hotel_total

            batch_total_transport_cost += travel.estimated_transport_cost or Decimal("0.00")
            batch_grand_total += travel.grand_total or Decimal("0.00")

        batch.total_allowances = batch_total_allowances
        batch.total_hotel_cost = batch_total_hotel_cost
        batch.total_transport_cost = batch_total_transport_cost
        batch.grand_total = batch_grand_total
        batch.save(
            update_fields=[
                "total_allowances",
                "total_hotel_cost",
                "total_transport_cost",
                "grand_total",
            ]
        )

        messages.success(request, f"Accounts batch {batch.reference} created successfully.")
        return redirect("accounts:index")

    elif request.method == "POST" and request.POST.get("form_name") == "mark_accounts_batch_processed":
        batch_id = request.POST.get("batch_id")
        batch = get_object_or_404(AccountsBatch, id=batch_id)

        if batch.status != "PROCESSED":
            batch.status = "PROCESSED"
            batch.processed_by = request.user
            batch.processed_at = timezone.now()
            batch.save(update_fields=["status", "processed_by", "processed_at"])

            # Notify travellers in this batch
            batch_items = batch.items.select_related("internal_user", "travel_request").all()

            for item in batch_items:
                if item.internal_user:
                    _safe_send_accounts_email(
                        subject=f"Travel Allowance Processed: {batch.reference}",
                        body=(
                            f"Your travel allowance has been processed and sent for payment.\n\n"
                            f"Batch Reference: {batch.reference}\n"
                            f"Travel Reference: {item.travel_request.reference if item.travel_request else '—'}\n"
                            f"Purpose: {item.purpose or '—'}\n"
                            f"Allowance Amount: {item.total_allowance}\n"
                            f"Hotel Amount: {item.total_hotel_cost}\n\n"
                            f"Open batch: {_accounts_batch_link(request, batch)}\n"
                        ),
                        recipients=[_accounts_user_email(item.internal_user)],
                    )

            # Notify users whose payment requests were processed in this batch
            prepared_lines = AccountsPreparedPaymentLine.objects.filter(
                batch=batch
            ).select_related(
                "payment_request",
                "payment_request__memo",
                "payment_request__memo__creator",
            )

            for line in prepared_lines:
                creator = None
                if line.payment_request and line.payment_request.memo:
                    creator = line.payment_request.memo.creator

                if creator:
                    _safe_send_accounts_email(
                        subject=f"Payment Processed: {batch.reference}",
                        body=(
                            f"Your payment request has been processed and sent for payment.\n\n"
                            f"Batch Reference: {batch.reference}\n"
                            f"Payment Reference: {line.payment_request.memo.reference}\n"
                            f"Subject: {line.payment_request.memo.subject}\n"
                            f"Amount: {line.amount}\n\n"
                            f"Open batch: {_accounts_batch_link(request, batch)}\n"
                        ),
                        recipients=[_accounts_user_email(creator)],
                    )

            from django.contrib.auth.models import Group

            stores_group = Group.objects.get(name="STORES_MANAGER")
            stores_manager = stores_group.user_set.first()

            if stores_manager:
                restock_lines = AccountsPreparedPaymentLine.objects.filter(
                    batch=batch,
                    source_type="RESTOCK_PAYMENT",
                ).select_related("restock_request")

                for line in restock_lines:
                    if line.restock_request:
                        line.restock_request.status = "FUNDED"
                        line.restock_request.current_holder = stores_manager
                        line.restock_request.current_group = None
                        line.restock_request.save(
                            update_fields=["status", "current_holder", "current_group", "updated_at"]
                        )

    elif request.method == "POST" and request.POST.get("form_name") == "create_prepared_payments_batch":
        selected_ids = request.POST.getlist("prepared_line_ids")

        if not selected_ids:
            messages.error(request, "Select at least one prepared payment line.")
            return redirect("accounts:index")

        selected_lines = AccountsPreparedPaymentLine.objects.filter(
            id__in=selected_ids,
            status__in=["DRAFT", "READY"],
        ).select_related("payment_request", "payment_request__memo")

        if not selected_lines.exists():
            messages.error(request, "No valid prepared payment lines were selected.")
            return redirect("accounts:index")

        batch = AccountsBatch.objects.create(
            reference=_build_accounts_batch_reference(),
            created_by=request.user,
            status="OPEN",
        )

        batch_total = Decimal("0.00")

        for line in selected_lines:
            batch_total += line.amount or Decimal("0.00")
            line.status = "BATCHED"
            line.batch = batch
            line.save(update_fields=["status", "batch", "updated_at"])

            if line.payment_request and line.payment_request.status != "BATCHED":
                line.payment_request.status = "BATCHED"
                line.payment_request.save(update_fields=["status", "updated_at"])

        batch.grand_total = batch_total
        batch.save(update_fields=["grand_total"])

        messages.success(
            request,
            f"Prepared payment lines added to batch {batch.reference} successfully."
        )
        return redirect("accounts:index")


        messages.success(request, f"Accounts batch {batch.reference} marked as processed.")
        return redirect("accounts:index")

    elif request.method == "POST" and request.POST.get("form_name") == "prepare_payment_request":
        request_id = request.POST.get("request_id")
        payment_request = get_object_or_404(AccountsPaymentRequest, id=request_id)

        if payment_request.status == "BATCHED":
            messages.error(request, "This payment request has already been batched.")
            return redirect("accounts:index")

        # Create a default prepared line only if none exists yet
        if not payment_request.prepared_payment_lines.exists():
            AccountsPreparedPaymentLine.objects.create(
                source_type="PAYMENT_REQUEST",
                status="DRAFT",
                payment_request=payment_request,
                beneficiary_name="",
                description=payment_request.memo.subject or "",
                amount=payment_request.requested_amount or Decimal("0.00"),
                bank_name="",
                account_name="",
                account_number="",
                sort_code="",
            )

        messages.success(
            request,
            f"Payment request {payment_request.memo.reference} is now ready for split preparation."
        )
        return redirect("accounts:index")

    batched_travel_ids = AccountsBatchItem.objects.values_list("travel_request_id", flat=True)

    needs_action_travels = (
        TravelRequest.objects.filter(status="APPROVED")
        .exclude(id__in=batched_travel_ids)
        .distinct()
        .order_by("-updated_at")
    )

    pending_payment_requests = (
        AccountsPaymentRequest.objects.select_related("memo")
        .filter(status="PENDING")
        .order_by("-created_at")
    )

    prepared_payment_lines = (
        AccountsPreparedPaymentLine.objects.select_related(
            "payment_request",
            "payment_request__memo",
            "loan",
            "restock_request",
        )
        .filter(status__in=["DRAFT", "READY"])
        .filter(
            Q(payment_request__isnull=False) |
            Q(loan__isnull=False) |
            Q(restock_request__isnull=False)
        )
        .order_by("-updated_at", "-created_at")
    )

    open_batches = (
        AccountsBatch.objects.filter(status="OPEN")
        .prefetch_related("items", "items__travel_request")
        .order_by("-created_at")
    )

    processed_batches = (
        AccountsBatch.objects.filter(status="PROCESSED")
        .prefetch_related("items", "items__travel_request")
        .order_by("-processed_at", "-created_at")
    )

    attendance_pending_reviews = (
        AccountsAttendanceReview.objects.select_related(
            "attendance_register",
            "attendance_register__travel_request",
            "attendance_register__created_by",
        )
        .filter(
            attendance_register__status="COMPLETED",
            status="PENDING",
        )
        .order_by("-attendance_register__completed_at", "-created_at")
    )

    attendance_reviewed = (
        AccountsAttendanceReview.objects.select_related(
            "attendance_register",
            "attendance_register__travel_request",
            "attendance_register__created_by",
            "reviewed_by",
        )
        .filter(
            attendance_register__status="COMPLETED",
            status="REVIEWED",
        )
        .order_by("-reviewed_at", "-created_at")
    )

    context = {
        "needs_action_travels": needs_action_travels,
        "open_batches": open_batches,
        "processed_batches": processed_batches,
        "pending_payment_requests": pending_payment_requests,
    }
    return render(request, "accounts/index.html", {
        "needs_action_travels": needs_action_travels,
        "open_batches": open_batches,
        "processed_batches": processed_batches,
        "pending_payment_requests": pending_payment_requests,
        "prepared_payment_lines": prepared_payment_lines,
        "attendance_pending_reviews": attendance_pending_reviews,
        "attendance_reviewed": attendance_reviewed,
    })

@login_required
def batch_detail(request, batch_id):
    batch = get_object_or_404(
        AccountsBatch.objects.prefetch_related("items", "items__travel_request"),
        id=batch_id,
    )

    items = batch.items.all().order_by("travel_request__reference", "traveller_name")

    context = {
        "batch": batch,
        "items": items,
    }
    return render(request, "accounts/batch_detail.html", context)

def _clean_csv_value(value):
    if value is None:
        return ""
    return str(value).strip()

def _bank_profile_for_item(item):
    """
    Safe lookup using the stored internal_user FK on AccountsBatchItem.
    """
    if item.internal_user:
        return TransportEmployeeProfile.objects.filter(
            user=item.internal_user
        ).first()
    return None

@login_required
def payment_request_detail(request, request_id):
    payment_request = get_object_or_404(
        AccountsPaymentRequest.objects.select_related("memo"),
        id=request_id,
    )

    if request.method == "POST":
        form_name = (request.POST.get("form_name") or "").strip()

        if form_name == "add_payment_line":
            beneficiary_name = (request.POST.get("beneficiary_name") or "").strip()
            description = (request.POST.get("description") or "").strip()
            amount_raw = (request.POST.get("amount") or "").strip()
            bank_name = (request.POST.get("bank_name") or "").strip()
            account_name = (request.POST.get("account_name") or "").strip()
            account_number = (request.POST.get("account_number") or "").strip()
            sort_code = (request.POST.get("sort_code") or "").strip()

            if not beneficiary_name:
                messages.error(request, "Beneficiary name is required.")
                return redirect("accounts:payment_request_detail", request_id=payment_request.id)

            try:
                amount = Decimal(amount_raw.replace(",", ""))
            except Exception:
                messages.error(request, "Enter a valid amount.")
                return redirect("accounts:payment_request_detail", request_id=payment_request.id)

            if amount <= 0:
                messages.error(request, "Amount must be greater than zero.")
                return redirect("accounts:payment_request_detail", request_id=payment_request.id)

            AccountsPaymentLine.objects.create(
                payment_request=payment_request,
                beneficiary_name=beneficiary_name,
                description=description,
                amount=amount,
                bank_name=bank_name,
                account_name=account_name,
                account_number=account_number,
                sort_code=sort_code,
            )
            messages.success(request, "Payment split line added successfully.")
            return redirect("accounts:payment_request_detail", request_id=payment_request.id)

        elif form_name == "delete_payment_line":
            line_id = request.POST.get("line_id")
            line = get_object_or_404(
                AccountsPaymentLine,
                id=line_id,
                payment_request=payment_request,
            )
            line.delete()
            messages.success(request, "Payment split line removed.")
            return redirect("accounts:payment_request_detail", request_id=payment_request.id)

        elif form_name == "mark_split_ready":
            lines = payment_request.lines.all()
            if not lines.exists():
                messages.error(request, "Add at least one split line before marking ready.")
                return redirect("accounts:payment_request_detail", request_id=payment_request.id)

            split_total = sum((line.amount or Decimal("0.00")) for line in lines)
            requested_amount = payment_request.requested_amount or Decimal("0.00")

            if split_total != requested_amount:
                messages.error(
                    request,
                    f"Split total ({split_total}) must equal requested amount ({requested_amount})."
                )
                return redirect("accounts:payment_request_detail", request_id=payment_request.id)

            payment_request.status = "SPLIT_READY"
            payment_request.save(update_fields=["status", "updated_at"])
            messages.success(request, "Payment request marked as split ready.")
            return redirect("accounts:payment_request_detail", request_id=payment_request.id)

    lines = payment_request.lines.all().order_by("id")
    split_total = sum((line.amount or Decimal("0.00")) for line in lines)
    balance = (payment_request.requested_amount or Decimal("0.00")) - split_total

    context = {
        "payment_request": payment_request,
        "lines": lines,
        "split_total": split_total,
        "balance": balance,
    }
    return render(request, "accounts/payment_request_detail.html", context)

@login_required
def export_batch(request, batch_id):
    batch = get_object_or_404(
        AccountsBatch.objects.prefetch_related("items", "items__travel_request", "items__travel_request__memo"),
        id=batch_id,
    )

    # ------------------------------------------------------------------
    # BANK FILE HEADER SETTINGS
    # These can later move to a proper configuration model/page.
    # ------------------------------------------------------------------
    value_date = timezone.localdate().strftime("%d.%m.%Y")
    batch_reference = batch.reference
    main_account = "SET-MAIN-ACCOUNT"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{batch.reference}.csv"'

    writer = csv.writer(response)

    # ------------------------------------------------------------------
    # Build beneficiary rows
    # Current scope:
    #   1. Allowance payments to employees
    # Hotel payments will need hotel/vendor bank details before export.
    # ------------------------------------------------------------------
    beneficiary_rows = []
    total_amount = Decimal("0.00")
    validation_errors = []

    items = batch.items.all().order_by("travel_request__reference", "traveller_name")

    for item in items:
        memo_subject = ""
        if item.travel_request and getattr(item.travel_request, "memo", None):
            memo_subject = item.travel_request.memo.subject or ""

        # -------------------------
        # Employee allowance row
        # -------------------------
        allowance_amount = item.total_allowance or Decimal("0.00")
        if allowance_amount > 0:
            profile = _bank_profile_for_item(item)

            account_number = profile.bank_account_number if profile else ""
            account_name = profile.bank_account_name if profile else item.traveller_name
            sort_code = profile.bank_sort_code if profile else ""

            if not profile:
                validation_errors.append(
                    f"{item.traveller_name}: missing employee bank profile"
                )
            else:
                if not account_name:
                    validation_errors.append(
                        f"{item.traveller_name}: missing bank account name"
                    )
                if not account_number:
                    validation_errors.append(
                        f"{item.traveller_name}: missing bank account number"
                    )
                if not sort_code:
                    validation_errors.append(
                        f"{item.traveller_name}: missing bank sort code"
                    )

            beneficiary_rows.append([
                "11",
                f"{allowance_amount:.2f}",
                _clean_csv_value(account_name),
                _clean_csv_value(account_number),
                _clean_csv_value(memo_subject),
                _clean_csv_value(sort_code),
            ])
            total_amount += allowance_amount
        # -------------------------
        # Hotel payment rows
        # -------------------------
        if item.total_hotel_cost and item.total_hotel_cost > 0:
            hotel_bookings = item.travel_request.admin_hotel_bookings.filter(
                traveller__full_name=item.traveller_name,
                status__in=["BOOKED", "REPLACED"],
                booked_hotel__isnull=False,
            ).select_related("booked_hotel")

            for booking in hotel_bookings:
                hotel = booking.booked_hotel
                if not hotel:
                    continue

                hotel_amount = booking.total_cost or Decimal("0.00")
                if hotel_amount <= 0:
                    continue

                hotel_account_name = hotel.bank_account_name or hotel.name
                hotel_account_number = hotel.bank_account_number or ""
                hotel_sort_code = hotel.bank_sort_code or ""

                if not hotel_account_number:
                    validation_errors.append(f"{hotel.name}: missing account number")
                if not hotel_sort_code:
                    validation_errors.append(f"{hotel.name}: missing sort code")

                beneficiary_rows.append([
                    "11",
                    f"{hotel_amount:.2f}",
                    _clean_csv_value(hotel_account_name),
                    _clean_csv_value(hotel_account_number),
                    _clean_csv_value(memo_subject),
                    _clean_csv_value(hotel_sort_code),
                ])

                total_amount += hotel_amount

    # -------------------------
    # Prepared payment lines (Loans + Payment Requests)
    # -------------------------
    prepared_lines = AccountsPreparedPaymentLine.objects.filter(
        status="BATCHED"
    )

    for line in prepared_lines:
        if not line.amount or line.amount <= 0:
            continue

        account_name = line.account_name or line.beneficiary_name
        account_number = line.account_number or ""
        sort_code = line.sort_code or ""

        if not account_name:
            validation_errors.append(f"{line.beneficiary_name}: missing account name")
        if not account_number:
            validation_errors.append(f"{line.beneficiary_name}: missing account number")
        if not sort_code:
            validation_errors.append(f"{line.beneficiary_name}: missing sort code")

        beneficiary_rows.append([
            "11",
            f"{line.amount:.2f}",
            _clean_csv_value(account_name),
            _clean_csv_value(account_number),
            _clean_csv_value(line.description or ""),
            _clean_csv_value(sort_code),
        ])

        total_amount += line.amount

    if validation_errors:
        messages.error(request, "EFT export blocked due to missing bank details.")
        for err in validation_errors:
            messages.error(request, err)
        return redirect("accounts:batch_detail", batch_id=batch.id)   

    # ------------------------------------------------------------------
    # CSV layout based on EFT sample structure
    # ------------------------------------------------------------------
    writer.writerow(["1", "VALUE.DATE", value_date, "REFERENCE", batch_reference, "MAINACCT", main_account])
    writer.writerow(["10", "TOTAL.AMOUNT", f"{total_amount:.2f}"])
    writer.writerow(["11", "AMOUNT", "BEN.NAME", "BENACCT", "BEN.REFERENCE", "BEN.SORT.CODE"])

    for row in beneficiary_rows:
        writer.writerow(row)

    return response

from django.shortcuts import get_object_or_404, render, redirect
from django.contrib import messages

def split_payment(request, line_id):
    line = get_object_or_404(AccountsPreparedPaymentLine, id=line_id)

    if request.method == "POST":
        beneficiary_name = request.POST.get("beneficiary_name")
        description = request.POST.get("description")
        from decimal import Decimal
        try:
            split_amount = Decimal(request.POST.get("amount", "0").replace(",", ""))
        except Exception:
            messages.error(request, "Enter a valid amount.")
            return redirect("accounts:split_payment", line_id=line.id)

        if split_amount <= 0:
            messages.error(request, "Amount must be greater than zero.")
            return redirect("accounts:split_payment", line_id=line.id)

        if split_amount >= (line.amount or Decimal("0.00")):
            messages.error(request, "Split amount must be less than the current amount.")
            return redirect("accounts:split_payment", line_id=line.id)

        bank_name = request.POST.get("bank_name")
        account_name = request.POST.get("account_name")
        account_number = request.POST.get("account_number")
        sort_code = request.POST.get("sort_code")

        # Reduce original line
        original_amount = line.amount or Decimal("0.00")
        remaining_amount = original_amount - split_amount

        line.amount = remaining_amount
        line.save(update_fields=["amount"])

        # Create new split line
        AccountsPreparedPaymentLine.objects.create(
            source_type=line.source_type,
            payment_request=line.payment_request,
            beneficiary_name=beneficiary_name,
            description=description,
            amount=split_amount,
            bank_name=bank_name,
            account_name=account_name,
            account_number=account_number,
            sort_code=sort_code,
            status="READY",
        )
        messages.success(request, "Payment split added successfully.")
        return redirect("accounts:index")

    return render(request, "accounts/split_payment.html", {
        "line": line
    })

from django.shortcuts import render, redirect
from django.contrib import messages
from .models import AccountsSupplier


def supplier_list(request):
    suppliers = AccountsSupplier.objects.all().order_by("-id")
    return render(request, "accounts/supplier_list.html", {
        "suppliers": suppliers
    })


def add_supplier(request):
    if request.method == "POST":
        name = request.POST.get("name")
        bank_name = request.POST.get("bank_name")
        account_name = request.POST.get("account_name")
        account_number = request.POST.get("account_number")
        sort_code = request.POST.get("sort_code")

        if not name:
            messages.error(request, "Supplier name is required")
            return redirect("accounts:supplier_list")

        AccountsSupplier.objects.create(
            name=name,
            bank_name=bank_name,
            account_name=account_name,
            account_number=account_number,
            sort_code=sort_code,
            is_active=True,
        )

        messages.success(request, "Supplier added successfully")
        return redirect("accounts:supplier_list")

    return redirect("accounts:supplier_list")

def update_supplier(request, supplier_id):
    supplier = AccountsSupplier.objects.get(id=supplier_id)

    if request.method == "POST":
        supplier.name = request.POST.get("name")
        supplier.bank_name = request.POST.get("bank_name")
        supplier.account_name = request.POST.get("account_name")
        supplier.account_number = request.POST.get("account_number")
        supplier.sort_code = request.POST.get("sort_code")
        supplier.save()

        messages.success(request, "Supplier updated successfully.")
        return redirect("accounts:supplier_list")

    return redirect("accounts:supplier_list")


def delete_supplier(request, supplier_id):
    supplier = AccountsSupplier.objects.get(id=supplier_id)

    if request.method == "POST":
        supplier.delete()
        messages.success(request, "Supplier deleted successfully.")
        return redirect("accounts:supplier_list")

    return redirect("accounts:supplier_list")

@login_required
def attendance_review_detail(request, review_id):
    review = get_object_or_404(
        AccountsAttendanceReview.objects.select_related(
            "attendance_register",
            "attendance_register__travel_request",
            "attendance_register__created_by",
            "reviewed_by",
        ),
        id=review_id,
    )

    register = review.attendance_register
    lines = register.lines.select_related("internal_user").order_by("id")

    if request.method == "POST":
        form_name = (request.POST.get("form_name") or "").strip()

        if form_name == "mark_attendance_reviewed" and review.status != "REVIEWED":
            review.status = "REVIEWED"
            review.reviewed_by = request.user
            review.reviewed_at = timezone.now()
            review.save(update_fields=["status", "reviewed_by", "reviewed_at"])

            messages.success(request, f"Attendance register '{register.title}' marked as reviewed.")
            return redirect("accounts:attendance_review_detail", review_id=review.id)

    return render(request, "accounts/attendance_review_detail.html", {
        "review": review,
        "register": register,
        "lines": lines,
    })
