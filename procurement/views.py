from decimal import Decimal
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from admin_assist.models import AdminHotelBooking
from .models import ProcurementBatch, ProcurementBatchItem


def _parse_source_booking_ids(raw_value):
    if not raw_value:
        return []
    return [int(x) for x in str(raw_value).split(",") if str(x).strip().isdigit()]


def _already_batched_booking_ids():
    ids = []
    for item in ProcurementBatchItem.objects.all().only("source_booking_ids"):
        ids.extend(_parse_source_booking_ids(item.source_booking_ids))
    return set(ids)


def _hotel_group_key(booking):
    if booking.booked_hotel_id and booking.booked_hotel:
        return booking.booked_hotel.name.strip()
    return "Unknown Hotel"


@login_required
def index(request):
    already_batched_ids = _already_batched_booking_ids()

    needs_action = (
        AdminHotelBooking.objects.select_related(
            "travel_request",
            "traveller",
            "traveller__destination",
            "booked_hotel",
        )
        .filter(
            status__in=["BOOKED", "REPLACED"],
            booked_hotel__isnull=False,
        )
        .exclude(id__in=already_batched_ids)
        .order_by("booked_hotel__name", "travel_request__reference", "traveller__full_name")
    )

    open_batches = ProcurementBatch.objects.filter(status="OPEN").order_by("-created_at")
    processed_batches = ProcurementBatch.objects.filter(status="PROCESSED").order_by("-processed_at", "-created_at")

    return render(
        request,
        "procurement/index.html",
        {
            "needs_action": needs_action,
            "open_batches": open_batches,
            "processed_batches": processed_batches,
        },
    )


@login_required
@transaction.atomic
def create_batch(request):
    if request.method != "POST":
        return redirect("procurement:index")

    selected_ids = request.POST.getlist("booking_ids")
    selected_ids = [int(x) for x in selected_ids if str(x).isdigit()]

    if not selected_ids:
        messages.error(request, "Select at least one hotel booking to create a procurement batch.")
        return redirect("procurement:index")

    already_batched_ids = _already_batched_booking_ids()
    selected_ids = [x for x in selected_ids if x not in already_batched_ids]

    if not selected_ids:
        messages.error(request, "All selected hotel bookings are already in procurement batches.")
        return redirect("procurement:index")

    bookings = list(
        AdminHotelBooking.objects.select_related(
            "travel_request",
            "traveller",
            "booked_hotel",
        ).filter(
            id__in=selected_ids,
            status__in=["BOOKED", "REPLACED"],
            booked_hotel__isnull=False,
        )
    )

    if not bookings:
        messages.error(request, "No valid booked hotel lines were found for procurement batching.")
        return redirect("procurement:index")

    today_str = timezone.localdate().strftime("%Y%m%d")
    seq = ProcurementBatch.objects.filter(reference__startswith=f"PROC-BATCH-{today_str}-").count() + 1
    batch = ProcurementBatch.objects.create(
        reference=f"PROC-BATCH-{today_str}-{seq}",
        status="OPEN",
        created_by=request.user,
        total_amount=Decimal("0.00"),
    )

    grouped = defaultdict(list)
    for booking in bookings:
        grouped[_hotel_group_key(booking)].append(booking)

    batch_total = Decimal("0.00")

    for hotel_name, rows in grouped.items():
        total_amount = sum((row.total_cost or Decimal("0.00")) for row in rows)
        total_nights = sum((row.number_of_nights or 0) for row in rows)
        number_of_people = len(rows)

        travel_refs = sorted({row.travel_request.reference for row in rows if row.travel_request})
        booking_ids = sorted({row.id for row in rows})

        ProcurementBatchItem.objects.create(
            batch=batch,
            hotel_name=hotel_name,
            number_of_people=number_of_people,
            total_nights=total_nights,
            total_amount=total_amount,
            travel_references=", ".join(travel_refs),
            source_booking_ids=",".join(str(x) for x in booking_ids),
        )

        batch_total += total_amount

    batch.total_amount = batch_total
    batch.save(update_fields=["total_amount"])

    messages.success(request, f"Procurement batch {batch.reference} created successfully.")
    return redirect("procurement:batch_detail", batch_id=batch.id)


@login_required
def batch_detail(request, batch_id):
    batch = get_object_or_404(
        ProcurementBatch.objects.prefetch_related("items"),
        id=batch_id,
    )
    return render(
        request,
        "procurement/batch_detail.html",
        {
            "batch": batch,
            "items": batch.items.all().order_by("hotel_name"),
        },
    )


@login_required
@transaction.atomic
def mark_processed(request, batch_id):
    if request.method != "POST":
        return redirect("procurement:batch_detail", batch_id=batch_id)

    batch = get_object_or_404(ProcurementBatch, id=batch_id)

    if batch.status != "OPEN":
        messages.error(request, "Only open procurement batches can be marked processed.")
        return redirect("procurement:batch_detail", batch_id=batch.id)

    batch.status = "PROCESSED"
    batch.processed_by = request.user
    batch.processed_at = timezone.now()
    batch.save(update_fields=["status", "processed_by", "processed_at"])

    messages.success(request, f"Procurement batch {batch.reference} marked as processed.")
    return redirect("procurement:batch_detail", batch_id=batch.id)
