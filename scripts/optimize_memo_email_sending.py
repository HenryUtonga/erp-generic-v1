from pathlib import Path

path = Path("/opt/workflow/django/memo/views.py")
text = path.read_text()

old_import = "from django.core.mail import send_mail\n"
new_import = "from django.core.mail import send_mail, get_connection, EmailMessage\n"

if old_import in text and new_import not in text:
    text = text.replace(old_import, new_import, 1)

old_func = '''def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([(r or "").strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "no-reply@mera.mw"
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=False,
        )
    except Exception:
        notify_logger.exception("Failed to send memo workflow email: %s", subject)
'''

new_func = '''def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([(r or "").strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "no-reply@mera.mw"
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=False,
        )
    except Exception:
        notify_logger.exception("Failed to send memo workflow email: %s", subject)


def _safe_send_memo_emails_batch(items: list[dict]) -> None:
    prepared = []
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "no-reply@mera.mw"

    for item in items:
        recipients = sorted(set([(r or "").strip() for r in item.get("recipients", []) if (r or "").strip()]))
        if not recipients:
            continue
        prepared.append(
            EmailMessage(
                subject=item["subject"],
                body=item["body"],
                from_email=from_email,
                to=recipients,
            )
        )

    if not prepared:
        return

    try:
        connection = get_connection(fail_silently=False)
        connection.send_messages(prepared)
    except Exception:
        notify_logger.exception("Failed to send batched memo workflow emails.")
'''

if old_func not in text:
    raise SystemExit("Original email helper function not found.")
text = text.replace(old_func, new_func, 1)

old_block = '''        _safe_send_memo_email(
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
'''

new_block = '''        _safe_send_memo_emails_batch([
            {
                "subject": f"Memo Endorsed: {memo.reference}",
                "body": (
                    f"Your memo has been endorsed and forwarded for approval.\\n\\n"
                    f"Memo Reference: {memo.reference}\\n"
                    f"Subject: {memo.subject}\\n"
                    f"Status: {memo.status}\\n"
                    f"View memo: {_memo_detail_link(request, memo)}\\n"
                ),
                "recipients": [_memo_user_email(memo.creator)],
            },
            {
                "subject": f"Memo Awaiting Approval: {memo.reference}",
                "body": (
                    f"A memo is awaiting your approval.\\n\\n"
                    f"Memo Reference: {memo.reference}\\n"
                    f"Subject: {memo.subject}\\n"
                    f"Submitted by: {memo.creator.get_full_name() or memo.creator.username}\\n"
                    f"View memo: {_memo_detail_link(request, memo)}\\n"
                ),
                "recipients": [_memo_user_email(ceo_user)],
            },
        ])
'''

if old_block not in text:
    raise SystemExit("Endorse email block not found.")
text = text.replace(old_block, new_block, 1)

path.write_text(text)
print(f"Patched: {path}")
