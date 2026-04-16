from pathlib import Path

path = Path("/opt/workflow/django/memo/views.py")
text = path.read_text()

if "from core.models import EmailQueue" not in text:
    insert_after = 'from memo.services.dspace import search_dspace\n'
    if insert_after not in text:
        raise SystemExit("Could not find import location for EmailQueue.")
    text = text.replace(insert_after, insert_after + "from core.models import EmailQueue\n", 1)

old_single = '''def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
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

new_single = '''def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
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
'''

if old_single not in text:
    raise SystemExit("Single memo email helper not found.")
text = text.replace(old_single, new_single, 1)

old_batch = '''def _safe_send_memo_emails_batch(items: list[dict]) -> None:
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

new_batch = '''def _safe_send_memo_emails_batch(items: list[dict]) -> None:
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
'''

if old_batch not in text:
    raise SystemExit("Batch memo email helper not found.")
text = text.replace(old_batch, new_batch, 1)

path.write_text(text)
print(f"Patched: {path}")
