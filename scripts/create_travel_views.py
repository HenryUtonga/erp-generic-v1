from pathlib import Path

target = Path("/opt/workflow/django/travel/views.py")

content = '''from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from memo.models import Memo
from .forms import TravelRequestForm
from .models import TravelGradeAllowance, TravelRequest


def _build_travel_reference() -> str:
    last = TravelRequest.objects.order_by("-id").first()
    next_id = 1 if not last else last.id + 1
    return f"TRV-{next_id:05d}"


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


@login_required
def travel_create(request):
    memo_id = request.GET.get("memo_id") or request.POST.get("memo_id")
    if not memo_id:
        messages.error(request, "Travel request must start from an approved memo.")
        return redirect("memo:home")

    memo = get_object_or_404(
        Memo.objects.select_related("creator", "memo_type"),
        pk=memo_id,
    )

    memo_type_code = getattr(memo.memo_type, "code", "") if memo.memo_type else ""
    if memo.status != "APPROVED" or memo_type_code != "TRAVEL_REQUEST":
        messages.error(request, "This memo is not an approved travel memo.")
        return redirect("memo:detail", memo_id=memo.id)

    existing = TravelRequest.objects.filter(memo=memo).first()
    if existing:
        messages.info(request, f"Travel request {existing.reference} already exists for this memo.")
        return redirect("travel:detail", travel_id=existing.id)

    if request.method == "POST":
        form = TravelRequestForm(request.POST)

        if form.is_valid():
            travel = form.save(commit=False)
            travel.memo = memo
            travel.reference = _build_travel_reference()
            travel.creator = request.user
            travel.current_holder = request.user
            travel.status = "DRAFT"

            if travel.team_leader:
                travel.team_leader_name = travel.team_leader.get_full_name() or travel.team_leader.username

            rates = _grade_rates(travel.team_leader_grade)
            nights = travel.number_of_nights or 0

            travel.total_commutation = rates["commutation_rate"]
            travel.total_subsistence = rates["subsistence_rate"] * nights
            travel.total_out_of_pocket = rates["out_of_pocket_rate"] * nights
            travel.estimated_transport_cost = Decimal("0.00")
            travel.grand_total = (
                travel.total_commutation
                + travel.total_subsistence
                + travel.total_out_of_pocket
                + travel.estimated_transport_cost
            )

            if not travel.signature_name:
                travel.signature_name = memo.signature_name or request.user.get_full_name() or request.user.username

            travel.save()
            messages.success(request, f"Travel request {travel.reference} saved successfully.")
            return redirect("travel:detail", travel_id=travel.id)
    else:
        initial = {
            "purpose_of_travel": memo.subject,
            "signature_name": memo.signature_name or request.user.get_full_name() or request.user.username,
        }
        form = TravelRequestForm(initial=initial)

    return render(
        request,
        "travel/create.html",
        {
            "form": form,
            "memo": memo,
        },
    )


@login_required
def travel_detail(request, travel_id):
    travel = get_object_or_404(
        TravelRequest.objects.select_related("memo", "creator", "team_leader"),
        pk=travel_id,
    )
    return render(
        request,
        "travel/detail.html",
        {
            "travel": travel,
        },
    )
'''

target.write_text(content)
print(f"Wrote: {target}")
