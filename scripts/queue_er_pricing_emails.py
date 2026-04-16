from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

if "from core.models import EmailQueue" not in text:
    insert_after = "from django.core.mail import send_mail\n"
    if insert_after not in text:
        raise SystemExit("Could not find import location for EmailQueue.")
    text = text.replace(insert_after, insert_after + "from core.models import EmailQueue\n", 1)

old_helper = '''def _safe_send_workflow_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([r.strip() for r in recipients if (r or "").strip()]))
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
        notify_logger.exception("Failed to send workflow email: %s", subject)
'''

new_helper = '''def _safe_send_workflow_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([r.strip() for r in recipients if (r or "").strip()]))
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
        notify_logger.exception("Failed to queue workflow email: %s", subject)
'''

if old_helper not in text:
    raise SystemExit("ER pricing email helper not found.")

text = text.replace(old_helper, new_helper, 1)

path.write_text(text)
print(f"Patched: {path}")
