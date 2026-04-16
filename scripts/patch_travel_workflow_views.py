from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")

content = r'''from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.forms import modelformset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.models import EmailQueue
from memo.models import Memo

from .forms import TravelRequestForm, TravelTravellerForm
from .models import TravelAction, TravelGradeAllowance, TravelRequest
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


def _get_travel_endorser_for_request(travel: TravelRequest):
    memo_endorser = getattr(getattr(travel, "memo", None), "through_user", None)
    if memo_endorser and memo_endorser.groups.filter(name="TRAVEL_ENDORSER").exists():
        return memo_endorser
    return _get_default_travel_endorser()


def _recalculate_travel_totals(travel: TravelRequest) -> None:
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

        instance = traveller_form.save(commit=False)
        internal_user = traveller_form.cleaned_data.get("internal_user")
        full_name = (traveller_form.cleaned_data.get("full_name") or "").strip()

        if not internal_user and not full_name:
            continue

        if internal_user and not full_name:
            instance.full_name = internal_user.get_full_name() or internal_user.username

        instance.travel_request = travel
        instance.is_external = bool((instance.full_name or "").strip() and not instance.internal_user)

        if instance.internal_user and not instance.grade:
            instance.grade = getattr(instance.internal_user, "grade", "") or ""

        nights = instance.number_of_nights or 0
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
            "estimated_transport_cost",
            "grand_total",
            "updated_at",
        ]
    )


@login_required
def travel_list(request):
    is_endorser = request.user.groups.filter(name="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()

    if is_endorser:
        needs_action = TravelRequest.objects.filter(
            current_holder=request.user,
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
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

        if form.is_valid() and traveller_formset.is_valid():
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
                _save_travellers_from_formset(travel, traveller_formset)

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
                    _queue_email(
                        subject=f"Travel Awaiting Endorsement: {travel.reference}",
                        body=(
                            f"A travel request has been submitted and is awaiting your endorsement.\n\n"
                            f"Travel Reference: {travel.reference}\n"
                            f"Memo Reference: {travel.memo.reference if travel.memo else '-'}\n"
                            f"Purpose: {travel.purpose_of_travel}\n"
                            f"Submitted by: {travel.creator.get_full_name() or travel.creator.username}\n"
                            f"Open travel: {_travel_detail_link(request, travel)}\n"
                        ),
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

    preview_reference = None
    if memo and memo.filing_index_id:
        preview_reference, _ = build_travel_reference(memo.filing_index)

    return render(
        request,
        "travel/create.html",
        {
            "form": form,
            "memo": memo,
            "traveller_formset": traveller_formset,
            "preview_reference": preview_reference,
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

    actions = travel.actions.select_related(
        "action_by",
        "from_user",
        "to_user",
    ).order_by("created_at")

    is_endorser = request.user.groups.filter(name="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()
    is_current_holder = travel.current_holder_id == request.user.id if travel.current_holder_id else False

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

    return render(
        request,
        "travel/detail.html",
        {
            "travel": travel,
            "actions": actions,
            "is_endorser": is_endorser,
            "is_approver": is_approver,
            "is_current_holder": is_current_holder,
            "can_endorse": can_endorse,
            "can_request_changes": can_request_changes,
            "can_reject": can_reject,
            "can_approve": can_approve,
            "next_step_label": next_step_label,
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
            queryset=travel.travellers.all().order_by("id"),
            prefix="travellers",
        )

        if form.is_valid() and traveller_formset.is_valid():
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
                _save_travellers_from_formset(travel, traveller_formset)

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
            queryset=travel.travellers.all().order_by("id"),
            prefix="travellers",
        )

    preview_reference = travel.reference

    return render(
        request,
        "travel/create.html",
        {
            "form": form,
            "memo": travel.memo,
            "traveller_formset": traveller_formset,
            "preview_reference": preview_reference,
            "editing": True,
            "travel": travel,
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

    is_endorser = request.user.groups.filter(name="TRAVEL_ENDORSER").exists()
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

        _queue_emails_batch([
            {
                "subject": f"Travel Endorsed: {travel.reference}",
                "body": (
                    f"Your travel request has been endorsed and forwarded for approval.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Status: {travel.status}\n"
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
                    f"Submitted by: {travel.creator.get_full_name() or travel.creator.username}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": [_travel_user_email(approver)],
            },
        ])
        messages.success(request, f"Travel request {travel.reference} endorsed successfully.")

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
            traveller_lines.append(
                f"- {traveller.full_name}: nights={traveller.number_of_nights}, "
                f"commutation={traveller.total_commutation}, "
                f"subsistence={traveller.total_subsistence}, "
                f"out_of_pocket={traveller.total_out_of_pocket}, "
                f"line_total={traveller.line_total}"
            )

        traveller_summary = "\n".join(traveller_lines) if traveller_lines else "- No traveller lines recorded"

        _queue_emails_batch([
            {
                "subject": f"Travel Approved: {travel.reference}",
                "body": (
                    f"Your travel request has been approved.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Grand Total: {travel.grand_total}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": [_travel_user_email(travel.creator)],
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
                    f"Grand total: {travel.grand_total}\n\n"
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
                    f"Destination: {travel.destination}\n"
                    f"Departure date: {travel.departure_date}\n"
                    f"Return date: {travel.return_date}\n"
                    f"Travel mode: {travel.get_travel_mode_display()}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": _group_emails("TRANSPORT_OFFICER"),
            },
            {
                "subject": f"Administrative Action Required: {travel.reference}",
                "body": (
                    f"A travel request has been approved and hotel arrangements are required.\n\n"
                    f"Travel Reference: {travel.reference}\n"
                    f"Purpose: {travel.purpose_of_travel}\n"
                    f"Accommodation type: {travel.get_accommodation_type_display()}\n"
                    f"Destination: {travel.destination}\n"
                    f"Departure date: {travel.departure_date}\n"
                    f"Return date: {travel.return_date}\n"
                    f"Open travel: {_travel_detail_link(request, travel)}\n"
                ),
                "recipients": _group_emails("ADMINISTRATIVE_ASSISTANTS"),
            },
        ])
        messages.success(request, f"Travel request {travel.reference} approved successfully.")

    else:
        messages.error(request, "Unknown workflow action.")

    return redirect("travel:list")
'''

path.write_text(content)
print(f"Patched: {path}")
