from django.contrib import messages
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.mail import send_mail, get_connection, EmailMessage
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.utils.http import urlencode
from sage_integration.services import SageBudgetService
from sage_integration.models import SageExpenseMap
from core.services.email_builder import build_workflow_email

from core.services.ad_department import (
    get_memo_ceo_user,
    get_user_department_code,
    get_user_manager,
)
from django.contrib.auth.models import Group

from .models import FilingIndex, Memo, MemoAction, MemoSupportingDocument
from .forms import MemoForm
from .models import FilingIndex, Memo, MemoAction
from .services.memo_numbering import build_memo_reference
from memo.services.dspace import search_dspace
from core.models import EmailQueue
from travel.models import TravelRequest
from travel.services.travel_numbering import build_travel_reference
import logging


notify_logger = logging.getLogger(__name__)


def _memo_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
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
        notify_logger.exception("Failed to queue memo workflow email: %s", subject)


def _safe_send_memo_emails_batch(items: list[dict]) -> None:
    try:
        queued_any = False
        for item in items:
            recipients = sorted(set([(r or "").strip() for r in item.get("recipients", []) if (r or "").strip()]))
            if not recipients:
                continue
            EmailQueue.objects.create(
                subject=item["subject"],
                body=item["body"],
                recipients=",".join(recipients),
                status="PENDING",
            )
            queued_any = True
        if not queued_any:
            return
    except Exception:
        notify_logger.exception("Failed to queue batched memo workflow emails.")


def _memo_absolute_base(request):
    return request.build_absolute_uri("/").rstrip("/")


def _memo_detail_link(request, memo):
    return f"{_memo_absolute_base(request)}{reverse('memo:detail', args=[memo.id])}"


def _ensure_travel_request_for_approved_memo(memo):
    target_module = (getattr(getattr(memo, "memo_type", None), "target_module", "") or "").strip().upper()
    if target_module != "TRAVEL":
        return None

    existing = TravelRequest.objects.filter(memo=memo).first()
    if existing:
        return existing

    if memo.filing_index_id:
        reference, travel_number = build_travel_reference(memo.filing_index)
    else:
        reference = f"Travel/UNFILED/{TravelRequest.objects.count() + 1}"
        travel_number = TravelRequest.objects.count() + 1

    travel = TravelRequest.objects.create(
        memo=memo,
        reference=reference,
        travel_number=travel_number,
        purpose_of_travel=memo.subject or "",
        status="DRAFT",
        creator=memo.creator,
        current_holder=memo.creator,
        signature_name=(memo.signature_name or memo.creator.get_full_name() or memo.creator.username),
    )
    return travel


def _memo_action_link(request, memo):
    target_module = (getattr(getattr(memo, "memo_type", None), "target_module", "") or "").strip().upper()

    if target_module == "TRAVEL":
        travel = _ensure_travel_request_for_approved_memo(memo)
        if travel:
            return request.build_absolute_uri(reverse("travel:detail", args=[travel.id]))
        return request.build_absolute_uri(f"/travel/new/?memo_id={memo.id}")

    if target_module == "PROCUREMENT":
        return _memo_detail_link(request, memo)

    return _memo_detail_link(request, memo)

import json

def _save_memo_supporting_documents(memo, request):
    urls = request.POST.getlist("supporting_document_urls")
    titles = request.POST.getlist("supporting_document_titles")
    handles = request.POST.getlist("supporting_document_handles")

    memo.documents.all().delete()

    if not urls:
        fallback_url = (request.POST.get("supporting_document_url") or "").strip()
        if fallback_url:
            MemoSupportingDocument.objects.create(
                memo=memo,
                title="Supporting document",
                url=fallback_url,
                handle="",
                added_by=request.user,
            )
        return

    seen = set()

    for index, url in enumerate(urls):
        url = (url or "").strip()
        if not url or url in seen:
            continue

        seen.add(url)

        title = (titles[index] if index < len(titles) else "").strip()
        handle = (handles[index] if index < len(handles) else "").strip()

        MemoSupportingDocument.objects.create(
            memo=memo,
            title=title or "Supporting document",
            url=url,
            handle=handle,
            added_by=request.user,
        )

def _get_department_root(department_code):
    return FilingIndex.objects.filter(
        full_path=f"MERA/{department_code}",
        is_active=True,
    ).first()

def _get_memo_root_by_type(department_code, memo_type):
    memo_type_code = (getattr(memo_type, "code", "") or "").strip().upper()

    if memo_type_code in ["PAYMENT_REQUEST", "ADVANCE_SALARY"]:
        finance_root = FilingIndex.objects.filter(
            full_path="MERA/FIN",
            is_active=True,
        ).first()
        if finance_root:
            return finance_root

    return _get_department_root(department_code)

def _get_memo_finance_director_user():
    group = Group.objects.filter(name="DIRECTOR_FINANCE").first()
    if not group:
        return None
    return group.user_set.filter(is_active=True).order_by("first_name", "last_name", "username").first()

@login_required
def memo_list(request):
    department_code = get_user_department_code(request.user)

    is_endorser = request.user.groups.filter(name="MEMO_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="CEO").exists()
    if is_endorser:
        needs_action = Memo.objects.filter(
            current_holder=request.user,
            status__in=["SUBMITTED", "AMENDMENTS_REQUESTED"],
        )
    elif is_approver:
        needs_action = Memo.objects.filter(
            current_holder=request.user,
            status__in=["ENDORSED", "AMENDMENTS_REQUESTED"],
        )
    else:
        needs_action = Memo.objects.none()

    actioned = Memo.objects.filter(
        actions__action_by=request.user,
        status__in=["APPROVED", "REJECTED"],
    ).distinct()

    my_memos = Memo.objects.filter(creator=request.user)

    my_in_progress = my_memos.exclude(
        status__in=["APPROVED", "REJECTED", "ARCHIVED"]
    )

    my_completed = my_memos.filter(
        status__in=["APPROVED", "REJECTED"]
    )

    context = {
        "department_code": department_code,
        "is_endorser": is_endorser,
        "is_approver": is_approver,
        "needs_action": needs_action.select_related(
            "creator",
            "current_holder",
            "through_user",
        ).order_by("-created_at"),
        "actioned": actioned.select_related(
            "creator",
            "current_holder",
        ).order_by("-updated_at"),
        "my_in_progress": my_in_progress.select_related(
            "current_holder",
        ).order_by("-created_at"),
        "my_completed": my_completed.order_by("-updated_at"),
    }

    return render(request, "memo/list.html", context)


@login_required
def memo_create(request):
    department_code = get_user_department_code(request.user)
    department_root = _get_department_root(department_code)
    finance_director_user = _get_memo_finance_director_user()
    ceo_user = get_memo_ceo_user()

    if request.method == "POST":
        form = MemoForm(request.POST, department_code=department_code)

        if form.is_valid():
            memo = form.save(commit=False)
            selected_root = _get_memo_root_by_type(
                department_code,
                form.cleaned_data.get("memo_type"),
            )
            memo.expense_group = form.cleaned_data.get("expense_group", "")
            memo.expense_item = form.cleaned_data.get("expense_item", "")
            memo.creator = request.user
            memo.current_holder = request.user
            memo.status = "DRAFT"

            if selected_root:
                reference, memo_number = build_memo_reference(selected_root)
                memo.reference = reference
                memo.memo_number = memo_number
                memo.filing_index = selected_root
                memo.is_confidential = selected_root.is_confidential
            else:
                form.add_error(None, "The required filing root could not be found.")

            action_type = request.POST.get("action_type", "draft")

            if action_type == "submit":
                selected_to_user = form.cleaned_data.get("to_user")
                selected_endorser = form.cleaned_data.get("through_user")
                domain_password = form.cleaned_data.get("domain_password", "").strip()
                memo_type = form.cleaned_data.get("memo_type")
                memo_type_code = (getattr(memo_type, "code", "") or "").strip().upper()

                ceo_user = get_memo_ceo_user()

                # All non-informative memos go to CEO
                if memo_type_code != "INFORMATIVE":
                    if ceo_user is None:
                        form.add_error(
                            "to_user",
                            "No CEO approver is configured. Please ask admin to assign a user to CEO."
                        )
                    else:
                        selected_to_user = ceo_user

                # Finance memos → Director of Finance as endorser
                if memo_type_code in ["ADVANCE_SALARY", "PAYMENT_REQUEST"]:
                    finance_director = _get_memo_finance_director_user()
                    if finance_director is None:
                        form.add_error(
                            "through_user",
                            "No Finance Director is configured. Please ask admin to assign a user to DIRECTOR_FINANCE."
                        )
                    else:
                        selected_endorser = finance_director

                # Validation rules
                if memo_type_code == "INFORMATIVE":
                    if not selected_to_user:
                        form.add_error("to_user", "Please select the recipient before submitting.")
                else:
                    if not selected_to_user:
                        form.add_error(
                            "to_user",
                            "No CEO approver is configured. Please ask admin to assign a user to CEO."
                        )
                    if not selected_endorser:
                        form.add_error(
                            "through_user",
                            "Please select an endorser before submitting."
                        )

                if not domain_password:
                    form.add_error(
                        "domain_password",
                        "Please enter your domain password to submit."
                    )

                # Authenticate and submit
                can_submit_now = False

                if memo_type_code == "INFORMATIVE":
                    can_submit_now = bool(selected_to_user and domain_password)
                else:
                    can_submit_now = bool(selected_to_user and selected_endorser and domain_password)

                if can_submit_now:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")
                    else:
                        memo.status = "SUBMITTED"
                        memo.to_user = selected_to_user

                # Set workflow routing
                if memo_type_code == "INFORMATIVE":
                    memo.through_user = None
                    memo.current_holder = selected_to_user
                else:
                    memo.through_user = selected_endorser
                    memo.current_holder = selected_endorser

            if not form.errors:
                memo.save()
                _save_memo_supporting_documents(memo, request)
                MemoAction.objects.create(
                    memo=memo,
                    action="SUBMIT" if memo.status == "SUBMITTED" else "DRAFT_SAVE",
                    action_by=request.user,
                    from_user=request.user,
                    to_user=memo.current_holder if memo.status == "SUBMITTED" else None,
                    comment="Memo submitted to endorser" if memo.status == "SUBMITTED" else "Draft saved",
                )
                if memo.status == "SUBMITTED":
                    messages.success(request, f"Memo {memo.reference} submitted successfully.")
                else:
                    messages.success(request, "Draft saved successfully.")

                return redirect("memo:home")

                if memo.status == "SUBMITTED":
                    subject, body = build_workflow_email(
                        workflow_type="Memo",
                        reference=memo.reference,
                        action_label="Submitted",
                        recipient_name=memo.current_holder.get_full_name() or memo.current_holder.username,
                        subject_text=memo.subject,
                        status_text=memo.status,
                        required_action="Review and endorse the memo.",
                        link=_memo_detail_link(request, memo),
                        extra_lines=[
                            f"Submitted By: {request.user.get_full_name() or request.user.username}",
                        ],
                    )
                    _safe_send_memo_email(
                        subject=subject,
                        body=body,
                        recipients=[_memo_user_email(memo.current_holder)],
                    )

    else:
        suggested_manager = get_user_manager(request.user)
        initial = {}

        if suggested_manager:
            initial["through_user"] = suggested_manager

        form = MemoForm(initial=initial, department_code=department_code)

    return render(
        request,
        "memo/create.html",
        {
            "form": form,
            "department_code": department_code,
            "department_root": department_root,
            "finance_director_user": finance_director_user,
            "ceo_user": ceo_user,
        },
    )


@login_required
@require_POST
def memo_workflow_action(request, memo_id):
    memo = get_object_or_404(
        Memo.objects.select_related(
            "creator",
            "current_holder",
            "to_user",
            "through_user",
        ),
        pk=memo_id,
    )

    action_type = (request.POST.get("action_type") or "").strip().lower()
    memo_type_code = (getattr(memo.memo_type, "code", "") or "").strip().upper()
    comment = (request.POST.get("comment") or "").strip()
    domain_password = (request.POST.get("domain_password") or "").strip()

    if not domain_password:
        messages.error(request, "Please enter your domain password to complete this action.")
        return redirect("memo:detail", memo_id=memo.id)

    auth_user = authenticate(
        request,
        username=request.user.username,
        password=domain_password,
    )

    if auth_user is None:
        messages.error(request, "Domain password is incorrect.")
        return redirect("memo:detail", memo_id=memo.id)

    is_endorser = request.user.groups.filter(name="MEMO_ENDORSER").exists()
    is_ceo = request.user.groups.filter(name="CEO").exists()
    if memo.current_holder_id != request.user.id:
        messages.error(request, "This memo is not currently assigned to you.")
        return redirect("memo:home")

    if action_type == "endorse":
        if not is_endorser or memo.status != "SUBMITTED":
            messages.error(request, "You are not allowed to endorse this memo.")
            return redirect("memo:home")

        ceo_user = get_memo_ceo_user()
        if ceo_user is None:
            messages.error(request, "No CEO approver is configured in CEO.")
            return redirect("memo:home")

        previous_holder = memo.current_holder
        memo.status = "ENDORSED"
        memo.current_holder = ceo_user
        memo.save(update_fields=["status", "current_holder", "updated_at"])

        MemoAction.objects.create(
            memo=memo,
            action="ENDORSE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=ceo_user,
            comment=comment or "Memo endorsed and sent to CEO for approval.",
        )

        creator_subject, creator_body = build_workflow_email(
            workflow_type="Memo",
            reference=memo.reference,
            action_label="Endorsed",
            recipient_name=memo.creator.get_full_name() or memo.creator.username,
            subject_text=memo.subject,
            status_text=memo.status,
            required_action="No action is required from you at this stage. The memo has been forwarded for approval.",
            link=_memo_detail_link(request, memo),
            extra_lines=[
                f"Forwarded To: {ceo_user.get_full_name() or ceo_user.username}",
            ],
        )

        approver_subject, approver_body = build_workflow_email(
            workflow_type="Memo",
            reference=memo.reference,
            action_label="Awaiting Approval",
            recipient_name=ceo_user.get_full_name() or ceo_user.username,
            subject_text=memo.subject,
            status_text=memo.status,
            required_action="Review and approve the memo.",
            link=_memo_detail_link(request, memo),
            extra_lines=[
                f"Submitted By: {memo.creator.get_full_name() or memo.creator.username}",
            ],
        )

        _safe_send_memo_emails_batch([
            {
                "subject": creator_subject,
                "body": creator_body,
                "recipients": [_memo_user_email(memo.creator)],
            },
            {
                "subject": approver_subject,
                "body": approver_body,
                "recipients": [_memo_user_email(ceo_user)],
            },
        ])
        messages.success(request, f"✔ Memo {memo.reference} endorsed and routed to CEO.")

    elif action_type == "redirect":
        if not is_endorser or memo.status != "SUBMITTED":
            messages.error(request, "You are not allowed to redirect this memo.")
            return redirect("memo:home")

        redirect_user_id = request.POST.get("redirect_user")
        User = get_user_model()
        redirect_user = User.objects.filter(
            pk=redirect_user_id,
            is_active=True,
            groups__name="MEMO_ENDORSER",
        ).distinct().first()

        if redirect_user is None:
            messages.error(request, "Please select a valid endorser to forward this memo to.")
            return redirect("memo:home")

        if redirect_user.id == request.user.id:
            messages.error(request, "You cannot forward the memo to yourself.")
            return redirect("memo:home")

        previous_holder = memo.current_holder
        memo.status = "SUBMITTED"
        memo.through_user = redirect_user
        memo.current_holder = redirect_user
        memo.save(update_fields=["status", "through_user", "current_holder", "updated_at"])

        MemoAction.objects.create(
            memo=memo,
            action="REDIRECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=redirect_user,
            comment=comment or "Memo forwarded to another endorser.",
        )
        _safe_send_memo_email(
            subject=f"Memo Redirected: {memo.reference}",
            body=(
                f"Your memo has been redirected to another endorser.\n\n"
                f"Memo Reference: {memo.reference}\n"
                f"Subject: {memo.subject}\n"
                f"Status: {memo.status}\n"
                f"View memo: {_memo_detail_link(request, memo)}\n"
            ),
            recipients=[_memo_user_email(memo.creator)],
        )
        _safe_send_memo_email(
            subject=f"Memo Assigned to You: {memo.reference}",
            body=(
                f"A memo has been redirected to you for action.\n\n"
                f"Memo Reference: {memo.reference}\n"
                f"Subject: {memo.subject}\n"
                f"Submitted by: {memo.creator.get_full_name() or memo.creator.username}\n"
                f"View memo: {_memo_detail_link(request, memo)}\n"
            ),
            recipients=[_memo_user_email(redirect_user)],
        )
        messages.info(request, f"✔ Memo {memo.reference} redirected to another endorser.")

    elif action_type == "request_changes":
        is_informative_receiver = (
            memo_type_code == "INFORMATIVE"
            and memo.status == "SUBMITTED"
            and memo.current_holder_id == request.user.id
        )

        if not (
            is_informative_receiver
            or ((is_endorser and memo.status == "SUBMITTED") or (is_ceo and memo.status == "ENDORSED"))
        ):
            messages.error(request, "You are not allowed to request changes for this memo.")
            return redirect("memo:home")
        previous_holder = memo.current_holder
        if memo_type_code == "INFORMATIVE" and not comment:
            messages.error(request, "Comment is required for informative memo replies / requests for more information.")
            return redirect("memo:detail", memo_id=memo.id)
        if is_ceo:
            memo.status = "AMENDMENTS_REQUESTED"
            memo.current_holder = memo.through_user
            memo.save(update_fields=["status", "current_holder", "updated_at"])

            MemoAction.objects.create(
                memo=memo,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=memo.through_user,
                comment=comment or "Amendments requested by CEO. Memo returned to endorser for updates.",
            )
            _safe_send_memo_email(
                subject=f"Amendments Requested: {memo.reference}",
                body=(
                    f"Amendments have been requested on a memo assigned to you.\n\n"
                    f"Memo Reference: {memo.reference}\n"
                    f"Subject: {memo.subject}\n"
                    f"View memo: {_memo_detail_link(request, memo)}\n"
                ),
                recipients=[_memo_user_email(memo.through_user)],
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to endorser.")

        else:
            memo.status = "AMENDMENTS_REQUESTED"
            memo.current_holder = memo.creator
            memo.save(update_fields=["status", "current_holder", "updated_at"])

            MemoAction.objects.create(
                memo=memo,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=memo.creator,
                comment=comment or "Amendments requested by endorser. Memo returned to creator for updates.",
            )
            _safe_send_memo_email(
                subject=f"Amendments Requested: {memo.reference}",
                body=(
                    f"Amendments have been requested on your memo.\n\n"
                    f"Memo Reference: {memo.reference}\n"
                    f"Subject: {memo.subject}\n"
                    f"View memo: {_memo_detail_link(request, memo)}\n"
                ),
                recipients=[_memo_user_email(memo.creator)],
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to creator.")

    elif action_type == "acknowledge":
        if memo_type_code != "INFORMATIVE":
            messages.error(request, "Acknowledge is only allowed for informative memos.")
            return redirect("memo:detail", memo_id=memo.id)

        if memo.status != "SUBMITTED":
            messages.error(request, "Only submitted informative memos can be acknowledged.")
            return redirect("memo:detail", memo_id=memo.id)

        previous_holder = memo.current_holder
        memo.status = "ARCHIVED"
        memo.current_holder = None
        memo.save(update_fields=["status", "current_holder", "updated_at"])

        MemoAction.objects.create(
            memo=memo,
            action="ACKNOWLEDGE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=memo.creator,
            comment=comment or "Receipt acknowledged.",
        )

        _safe_send_memo_email(
            subject=f"Informative Memo Acknowledged: {memo.reference}",
            body=(
                f"Your informative memo has been acknowledged.\n\n"
                f"Memo Reference: {memo.reference}\n"
                f"Subject: {memo.subject}\n"
                f"Acknowledged by: {request.user.get_full_name() or request.user.username}\n"
                f"Comment: {comment or 'Receipt acknowledged.'}\n"
                f"View memo: {_memo_detail_link(request, memo)}\n"
            ),
            recipients=[_memo_user_email(memo.creator)],
        )

        messages.success(request, f"✔ Informative memo {memo.reference} acknowledged.")

    elif action_type == "reject":
        if not ((is_endorser and memo.status == "SUBMITTED") or (is_ceo and memo.status == "ENDORSED")):
            messages.error(request, "You are not allowed to reject this memo.")
            return redirect("memo:home")

        previous_holder = memo.current_holder
        memo.status = "REJECTED"
        memo.current_holder = memo.creator
        memo.save(update_fields=["status", "current_holder", "updated_at"])

        MemoAction.objects.create(
            memo=memo,
            action="REJECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=memo.creator,
            comment=comment or "Memo rejected.",
        )
        reject_recipients = [_memo_user_email(memo.creator)]
        if is_ceo:
            reject_recipients.append(_memo_user_email(memo.through_user))
        _safe_send_memo_email(
            subject=f"Memo Rejected: {memo.reference}",
            body=(
                f"A memo has been rejected.\n\n"
                f"Memo Reference: {memo.reference}\n"
                f"Subject: {memo.subject}\n"
                f"Status: {memo.status}\n"
                f"View memo: {_memo_detail_link(request, memo)}\n"
            ),
            recipients=reject_recipients,
        )
        messages.error(request, f"✖ Memo {memo.reference} rejected.")

    elif action_type == "approve":
        if not is_ceo or memo.status != "ENDORSED":
            messages.error(request, "You are not allowed to approve this memo.")
            return redirect("memo:home")

        previous_holder = memo.current_holder
        memo.status = "APPROVED"
        memo.current_holder = None
        memo.save(update_fields=["status", "current_holder", "updated_at"])

        created_travel = _ensure_travel_request_for_approved_memo(memo)

        MemoAction.objects.create(
            memo=memo,
            action="APPROVE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=None,
            comment=comment or "Memo approved.",
        )

        approval_link = (
            request.build_absolute_uri(reverse("travel:detail", args=[created_travel.id]))
            if created_travel
            else _memo_action_link(request, memo)
        )

        extra_lines = [
            f"Memo Type: {memo.memo_type.name if memo.memo_type else '—'}",
        ]

        if created_travel:
            extra_lines.append(f"Travel Reference: {created_travel.reference}")

        subject, body = build_workflow_email(
            workflow_type="Memo",
            reference=memo.reference,
            action_label="Approved",
            recipient_name=memo.creator.get_full_name() or memo.creator.username,
            subject_text=memo.subject,
            status_text=memo.status,
            required_action="Review the approved item and proceed with the next step if required.",
            link=approval_link,
            extra_lines=extra_lines,
            approved=True,
        )

        _safe_send_memo_email(
            subject=subject,
            body=body,
            recipients=[_memo_user_email(memo.creator)],
        )
        messages.success(request, f"✔ Memo {memo.reference} approved successfully.")
    else:
        messages.error(request, "Unknown workflow action.")

    return redirect("memo:home")


@login_required
def filing_children_api(request):
    parent_id = request.GET.get("parent_id")
    if not parent_id:
        return JsonResponse({"results": []})

    children = FilingIndex.objects.filter(
        parent_id=parent_id,
        is_active=True,
    ).order_by("code_part", "title")

    return JsonResponse(
        {
            "results": [
                {
                    "id": item.id,
                    "code_part": item.code_part,
                    "title": item.title,
                    "full_path": item.full_path,
                    "is_confidential": item.is_confidential,
                }
                for item in children
            ]
        }
    )


@login_required
def filing_children(request):
    return filing_children_api(request)


@login_required
def memo_detail(request, memo_id):
    memo = get_object_or_404(
        Memo.objects.select_related(
            "filing_index",
            "creator",
            "current_holder",
            "to_user",
            "through_user",
        ),
        pk=memo_id,
    )

    if memo.status == "DRAFT" and memo.creator_id == request.user.id:
        return redirect("memo:edit", memo_id=memo.id)

    if memo.status == "AMENDMENTS_REQUESTED":
        allowed_editor_id = memo.creator_id
        if memo.current_holder_id and memo.current_holder_id != memo.creator_id:
            allowed_editor_id = memo.current_holder_id

        if request.user.id == allowed_editor_id:
            return redirect("memo:edit", memo_id=memo.id)

    actions = memo.actions.select_related(
        "action_by",
        "from_user",
        "to_user",
    ).order_by("created_at")

    is_endorser = request.user.groups.filter(name="MEMO_ENDORSER").exists()
    is_ceo = request.user.groups.filter(name="CEO").exists()
    is_current_holder = memo.current_holder_id == request.user.id if memo.current_holder_id else False

    can_endorse = is_current_holder and is_endorser and memo.status == "SUBMITTED"
    can_redirect = can_endorse
    can_request_changes = is_current_holder and (
        (is_endorser and memo.status == "SUBMITTED") or
        (is_ceo and memo.status == "ENDORSED")
    )
    can_reject = can_request_changes
    can_approve = is_current_holder and is_ceo and memo.status == "ENDORSED"

    User = get_user_model()
    redirect_endorsers = User.objects.filter(
        is_active=True,
        groups__name="MEMO_ENDORSER",
    ).exclude(pk=request.user.pk).distinct().order_by("first_name", "last_name", "username")

    ceo_user = get_memo_ceo_user()

    if memo.status == "SUBMITTED":
        next_step_label = "Awaiting endorser action"
    elif memo.status == "ENDORSED":
        next_step_label = "Awaiting CEO approval"
    elif memo.status == "AMENDMENTS_REQUESTED":
        if memo.current_holder_id == memo.creator_id:
            next_step_label = "Awaiting creator amendments"
        else:
            next_step_label = "Awaiting endorser amendments"
    elif memo.status == "APPROVED":
        next_step_label = "Workflow complete"
    elif memo.status == "REJECTED":
        next_step_label = "Workflow ended - memo rejected"
    else:
        next_step_label = memo.get_status_display()

    return render(
        request,
        "memo/detail.html",
        {
            "memo": memo,
            "actions": actions,
            "department_code": get_user_department_code(request.user),
            "is_endorser": is_endorser,
            "is_ceo": is_ceo,
            "is_current_holder": is_current_holder,
            "can_endorse": can_endorse,
            "can_redirect": can_redirect,
            "can_request_changes": can_request_changes,
            "can_reject": can_request_changes,
            "can_approve": can_approve,
            "redirect_endorsers": redirect_endorsers,
            "ceo_user": ceo_user,
            "next_step_label": next_step_label,
        },
    )


@login_required
def memo_edit(request, memo_id):
    memo = get_object_or_404(Memo, pk=memo_id)

    if memo.status == "AMENDMENTS_REQUESTED":
        if memo.current_holder != request.user:
            messages.error(request, "You are not allowed to edit this memo.")
            return redirect("memo:home")
    else:
        if memo.creator != request.user:
            messages.error(request, "You are not allowed to edit this memo.")
            return redirect("memo:home")

    if memo.status not in ["DRAFT", "AMENDMENTS_REQUESTED"]:
        messages.error(request, "Only draft memos can be edited.")
        return redirect("memo:detail", memo_id=memo.id)

    department_code = get_user_department_code(request.user)

    if request.method == "POST":
        form = MemoForm(request.POST, instance=memo, department_code=department_code)

        if form.is_valid():
            memo = form.save(commit=False)
            memo.expense_group = form.cleaned_data.get("expense_group", "")
            memo.expense_item = form.cleaned_data.get("expense_item", "")
            action_type = request.POST.get("action_type", "draft")
            submit_comment = "Draft updated"

            domain_password = (request.POST.get("domain_password") or "").strip()

            if action_type == "submit":
                selected_to_user = form.cleaned_data.get("to_user")
                selected_endorser = form.cleaned_data.get("through_user")

                if not selected_to_user:
                    form.add_error("to_user", "Please select the recipient before submitting.")
                if not domain_password:
                    form.add_error("domain_password", "Please enter your domain password to submit.")
                else:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")

            if action_type == "submit" and not form.errors:
                if memo.status == "AMENDMENTS_REQUESTED":
                    if request.user == memo.creator:
                        selected_to_user = form.cleaned_data.get("to_user")
                        selected_endorser = form.cleaned_data.get("through_user")

                        if not selected_to_user:
                            form.add_error("to_user", "Please select the recipient before submitting.")
                        elif not selected_endorser:
                            form.add_error("through_user", "Please select an endorser before submitting.")
                        else:
                            memo.status = "SUBMITTED"
                            memo.to_user = selected_to_user
                            memo.current_holder = selected_endorser
                            memo.through_user = selected_endorser
                            submit_comment = "Memo resubmitted by creator after amendments"

                    elif request.user == memo.current_holder:
                        ceo_user = get_memo_ceo_user()

                        if ceo_user is None:
                            form.add_error(None, "No CEO approver is configured in CEO.")
                        else:
                            memo.status = "ENDORSED"
                            memo.current_holder = ceo_user
                            submit_comment = "Memo resubmitted by endorser after CEO amendments"

                    else:
                        form.add_error(None, "You are not allowed to resubmit this memo.")

                else:
                    selected_to_user = form.cleaned_data.get("to_user")
                    selected_endorser = form.cleaned_data.get("through_user")

                    if not selected_to_user:
                        form.add_error("to_user", "Please select the recipient before submitting.")
                    elif not selected_endorser:
                        form.add_error("through_user", "Please select an endorser before submitting.")
                    else:
                        memo.to_user = selected_to_user
                        memo.status = "SUBMITTED"
                        memo.current_holder = selected_endorser
                        memo.through_user = selected_endorser
                        submit_comment = "Memo resubmitted after amendments"

            if not form.errors:
                memo.save()
                _save_memo_supporting_documents(memo, request)
                MemoAction.objects.create(
                    memo=memo,
                    action="SUBMIT" if action_type == "submit" else "DRAFT_SAVE",
                    action_by=request.user,
                    from_user=request.user,
                    to_user=memo.current_holder if action_type == "submit" else None,
                    comment=submit_comment if action_type == "submit" else "Draft updated",
                )

                if action_type == "submit":
                    messages.success(request, f"Memo {memo.reference} updated and submitted successfully.")
                else:
                    messages.success(request, "Memo draft updated successfully.")

                return redirect("memo:home")

    else:
        form = MemoForm(instance=memo, department_code=department_code)

    return render(
        request,
        "memo/create.html",
        {
            "form": form,
            "department_code": department_code,
            "editing": True,
            "memo": memo,
        },
    )


@login_required
def dspace_search_api(request):
    query = request.GET.get("q", "").strip()

    if not query:
        return JsonResponse({"results": []})

    results = search_dspace(query)
    return JsonResponse({"results": results})


@login_required
def memo_check_budget_api(request):
    department_code = get_user_department_code(request.user)

    expense_group = (request.GET.get("expense_group") or "").strip()
    expense_item = (request.GET.get("expense_item") or "").strip()
    requested_amount = (request.GET.get("amount") or "0").strip()

    # This will later come from the budget period system
    period_id = 192

    service = SageBudgetService()

    result = service.check_budget(
        department_code=department_code,
        expense_group=expense_group,
        expense_item=expense_item,
        period_id=period_id,
        requested_amount=requested_amount,
    )

    return JsonResponse(result)

@login_required
def memo_expense_items_api(request):
    department_code = get_user_department_code(request.user)
    expense_group = (request.GET.get("expense_group") or "").strip()

    if not expense_group:
        return JsonResponse({"results": []})

    rows = (
        SageExpenseMap.objects.filter(
            department_code=department_code,
            expense_group=expense_group,
            is_active=True,
        )
        .order_by("sort_order", "expense_item")
        .values("expense_item", "sage_budget_code", "sage_budget_name")
    )

    results = [
        {
            "expense_item": row["expense_item"],
            "sage_budget_code": row["sage_budget_code"],
            "sage_budget_name": row["sage_budget_name"],
        }
        for row in rows
    ]

    return JsonResponse({"results": results})
