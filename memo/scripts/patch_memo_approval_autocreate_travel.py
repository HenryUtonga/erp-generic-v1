from pathlib import Path

path = Path("/opt/workflow/django/memo/views.py")
text = path.read_text()

if "def _ensure_travel_request_for_approved_memo(" in text:
    print("Auto-create travel helper already exists. No changes made.")
    raise SystemExit(0)

import_block = """from core.models import EmailQueue
import logging
"""
new_import_block = """from core.models import EmailQueue
from travel.models import TravelRequest
from travel.services.travel_numbering import build_travel_reference
import logging
"""
if import_block in text and "from travel.models import TravelRequest" not in text:
    text = text.replace(import_block, new_import_block, 1)

insert_after = """def _memo_detail_link(request, memo):
    return f"{_memo_absolute_base(request)}{reverse('memo:detail', args=[memo.id])}"

"""
helper = """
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


"""
if helper.strip() not in text:
    text = text.replace(insert_after, insert_after + helper, 1)

old_action_link = """def _memo_action_link(request, memo):
    target_module = (getattr(getattr(memo, "memo_type", None), "target_module", "") or "").strip().upper()

    if target_module == "TRAVEL":
        return request.build_absolute_uri(f"/travel/new/?memo_id={memo.id}")

    if target_module == "PROCUREMENT":
        return _memo_detail_link(request, memo)

    return _memo_detail_link(request, memo)
"""
new_action_link = """def _memo_action_link(request, memo):
    target_module = (getattr(getattr(memo, "memo_type", None), "target_module", "") or "").strip().upper()

    if target_module == "TRAVEL":
        travel = _ensure_travel_request_for_approved_memo(memo)
        if travel:
            return request.build_absolute_uri(reverse("travel:detail", args=[travel.id]))
        return request.build_absolute_uri(f"/travel/new/?memo_id={memo.id}")

    if target_module == "PROCUREMENT":
        return _memo_detail_link(request, memo)

    return _memo_detail_link(request, memo)
"""
if old_action_link in text:
    text = text.replace(old_action_link, new_action_link, 1)
else:
    raise SystemExit("Could not find _memo_action_link block.")

old_approve_block = """    elif action_type == "approve":
        if not is_ceo or memo.status != "ENDORSED":
            messages.error(request, "You are not allowed to approve this memo.")
            return redirect("memo:home")

        previous_holder = memo.current_holder
        memo.status = "APPROVED"
        memo.current_holder = None
        memo.save(update_fields=["status", "current_holder", "updated_at"])

        MemoAction.objects.create(
            memo=memo,
            action="APPROVE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=None,
            comment=comment or "Memo approved.",
        )

        _safe_send_memo_email(
            subject=f"Memo Approved: {memo.reference}",
            body=(
                f"Your memo has been approved.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Memo Type: {memo.memo_type.name if memo.memo_type else ''}\\n"
                f"Next action link: {_memo_action_link(request, memo)}\\n"
            ),
            recipients=[_memo_user_email(memo.creator)],
        )
        messages.success(request, f"✔ Memo {memo.reference} approved successfully.")
"""
new_approve_block = """    elif action_type == "approve":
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

        email_body = (
            f"Your memo has been approved.\\n\\n"
            f"Memo Reference: {memo.reference}\\n"
            f"Subject: {memo.subject}\\n"
            f"Memo Type: {memo.memo_type.name if memo.memo_type else ''}\\n"
        )

        if created_travel:
            email_body += (
                f"Travel Reference: {created_travel.reference}\\n"
                f"Open travel: {request.build_absolute_uri(reverse('travel:detail', args=[created_travel.id]))}\\n"
            )
        else:
            email_body += f"Next action link: {_memo_action_link(request, memo)}\\n"

        _safe_send_memo_email(
            subject=f"Memo Approved: {memo.reference}",
            body=email_body,
            recipients=[_memo_user_email(memo.creator)],
        )
        messages.success(request, f"✔ Memo {memo.reference} approved successfully.")
"""
if old_approve_block in text:
    text = text.replace(old_approve_block, new_approve_block, 1)
else:
    raise SystemExit("Could not find memo approve block.")

path.write_text(text)
print("Updated django/memo/views.py")
