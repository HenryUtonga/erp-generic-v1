from pathlib import Path

base = Path("/opt/workflow/django/core/management/commands")
base.mkdir(parents=True, exist_ok=True)

(base.parent / "__init__.py").write_text("")
(base / "__init__.py").write_text("")

cmd_path = base / "send_email_queue.py"

code = '''from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from core.models import EmailQueue
import time


def _send_one(item: EmailQueue) -> None:
    recipients = [r.strip() for r in (item.recipients or "").split(",") if r.strip()]
    if not recipients:
        item.status = "FAILED"
        item.attempts = (item.attempts or 0) + 1
        item.last_error = "No recipients"
        item.save(update_fields=["status", "attempts", "last_error"])
        return

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "no-reply@mera.mw"

    try:
        send_mail(
            subject=item.subject,
            message=item.body,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=False,
        )
        item.status = "SENT"
        item.sent_at = timezone.now()
        item.attempts = (item.attempts or 0) + 1
        item.last_error = ""
        item.save(update_fields=["status", "sent_at", "attempts", "last_error"])
    except Exception as exc:
        item.status = "FAILED"
        item.attempts = (item.attempts or 0) + 1
        item.last_error = str(exc)
        item.save(update_fields=["status", "attempts", "last_error"])


def handle_loop():
    while True:
        pending = list(
            EmailQueue.objects.filter(status="PENDING").order_by("created_at")[:20]
        )

        if not pending:
            time.sleep(2)
            continue

        for item in pending:
            _send_one(item)


if __name__ == "__main__":
    handle_loop()
'''

mgmt_code = '''from django.core.management.base import BaseCommand
from core.management.commands.send_email_queue import handle_loop


class Command(BaseCommand):
    help = "Continuously sends pending emails from EmailQueue"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Email queue worker started"))
        handle_loop()
'''

cmd_path.write_text(code)
(base / "run_email_queue.py").write_text(mgmt_code)

print(f"Created: {cmd_path}")
print(f"Created: {base / 'run_email_queue.py'}")
