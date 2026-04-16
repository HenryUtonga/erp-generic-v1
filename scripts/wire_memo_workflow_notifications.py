from pathlib import Path

target = Path("/opt/workflow/django/memo/views.py")
text = target.read_text()

if '_safe_send_memo_email(\n            subject=f"Memo Endorsed:' in text:
    print("Workflow notification calls already exist. No changes made.")
    raise SystemExit(0)

replacements = [
    (
        '''        MemoAction.objects.create(
            memo=memo,
            action="ENDORSE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=ceo_user,
            comment=comment or "Memo endorsed and sent to CEO for approval.",
        )
        messages.success(request, f"✔ Memo {memo.reference} endorsed and routed to CEO.")
''',
        '''        MemoAction.objects.create(
            memo=memo,
            action="ENDORSE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=ceo_user,
            comment=comment or "Memo endorsed and sent to CEO for approval.",
        )
        _safe_send_memo_email(
            subject=f"Memo Endorsed: {memo.reference}",
            body=(
                f"Your memo has been endorsed and forwarded for approval.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Status: {memo.status}\\n"
                f"View memo: {_memo_detail_link(request, memo)}\\n"
            ),
            recipients=[_memo_user_email(memo.creator)],
        )
        _safe_send_memo_email(
            subject=f"Memo Awaiting Approval: {memo.reference}",
            body=(
                f"A memo is awaiting your approval.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Submitted by: {memo.creator.get_full_name() or memo.creator.username}\\n"
                f"View memo: {_memo_detail_link(request, memo)}\\n"
            ),
            recipients=[_memo_user_email(ceo_user)],
        )
        messages.success(request, f"✔ Memo {memo.reference} endorsed and routed to CEO.")
'''
    ),
    (
        '''        MemoAction.objects.create(
            memo=memo,
            action="REDIRECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=redirect_user,
            comment=comment or "Memo forwarded to another endorser.",
        )
        messages.info(request, f"✔ Memo {memo.reference} redirected to another endorser.")
''',
        '''        MemoAction.objects.create(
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
                f"Your memo has been redirected to another endorser.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Status: {memo.status}\\n"
                f"View memo: {_memo_detail_link(request, memo)}\\n"
            ),
            recipients=[_memo_user_email(memo.creator)],
        )
        _safe_send_memo_email(
            subject=f"Memo Assigned to You: {memo.reference}",
            body=(
                f"A memo has been redirected to you for action.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Submitted by: {memo.creator.get_full_name() or memo.creator.username}\\n"
                f"View memo: {_memo_detail_link(request, memo)}\\n"
            ),
            recipients=[_memo_user_email(redirect_user)],
        )
        messages.info(request, f"✔ Memo {memo.reference} redirected to another endorser.")
'''
    ),
    (
        '''            MemoAction.objects.create(
                memo=memo,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=memo.through_user,
                comment=comment or "Amendments requested by CEO. Memo returned to endorser for updates.",
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to endorser.")
''',
        '''            MemoAction.objects.create(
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
                    f"Amendments have been requested on a memo assigned to you.\\n\\n"
                    f"Memo Reference: {memo.reference}\\n"
                    f"Subject: {memo.subject}\\n"
                    f"View memo: {_memo_detail_link(request, memo)}\\n"
                ),
                recipients=[_memo_user_email(memo.through_user)],
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to endorser.")
'''
    ),
    (
        '''            MemoAction.objects.create(
                memo=memo,
                action="REQUEST_AMENDMENTS",
                action_by=request.user,
                from_user=previous_holder,
                to_user=memo.creator,
                comment=comment or "Amendments requested by endorser. Memo returned to creator for updates.",
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to creator.")
''',
        '''            MemoAction.objects.create(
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
                    f"Amendments have been requested on your memo.\\n\\n"
                    f"Memo Reference: {memo.reference}\\n"
                    f"Subject: {memo.subject}\\n"
                    f"View memo: {_memo_detail_link(request, memo)}\\n"
                ),
                recipients=[_memo_user_email(memo.creator)],
            )
            messages.warning(request, f"✔ Amendments requested for memo {memo.reference}. Memo returned to creator.")
'''
    ),
    (
        '''        MemoAction.objects.create(
            memo=memo,
            action="REJECT",
            action_by=request.user,
            from_user=previous_holder,
            to_user=memo.creator,
            comment=comment or "Memo rejected.",
        )
        messages.error(request, f"✖ Memo {memo.reference} rejected.")
''',
        '''        MemoAction.objects.create(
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
                f"A memo has been rejected.\\n\\n"
                f"Memo Reference: {memo.reference}\\n"
                f"Subject: {memo.subject}\\n"
                f"Status: {memo.status}\\n"
                f"View memo: {_memo_detail_link(request, memo)}\\n"
            ),
            recipients=reject_recipients,
        )
        messages.error(request, f"✖ Memo {memo.reference} rejected.")
'''
    ),
    (
        '''        MemoAction.objects.create(
            memo=memo,
            action="APPROVE",
            action_by=request.user,
            from_user=previous_holder,
            to_user=None,
            comment=comment or "Memo approved.",
        )
        messages.success(request, f"✔ Memo {memo.reference} approved successfully.")
''',
        '''        MemoAction.objects.create(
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
'''
    ),
]

changed = False
for old, new in replacements:
    if old in text:
        text = text.replace(old, new, 1)
        changed = True

if not changed:
    print("Expected workflow blocks not found. No changes made.")
    raise SystemExit(1)

target.write_text(text)
print(f"Patched: {target}")
