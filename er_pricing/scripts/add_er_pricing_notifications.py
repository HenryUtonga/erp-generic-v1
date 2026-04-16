from pathlib import Path
import re

views_path = Path("/opt/workflow/django/er_pricing/views.py")
settings_path = Path("/opt/workflow/django/config/settings.py")

views_src = views_path.read_text()
settings_src = settings_path.read_text()

# 1) Add mail imports near the workflow imports
old_import_block = """from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
"""
new_import_block = """from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.mail import send_mail
import logging
"""
if old_import_block in views_src and "from django.core.mail import send_mail" not in views_src:
    views_src = views_src.replace(old_import_block, new_import_block, 1)

# 2) Add helper functions before run_change_status
anchor = """def _is_auditor(user) -> bool:
    return user.is_authenticated and user.groups.filter(name="AUDITORS").exists()

@login_required
def run_change_status(request, run_id: int):
"""
helper_block = """def _is_auditor(user) -> bool:
    return user.is_authenticated and user.groups.filter(name="AUDITORS").exists()

notify_logger = logging.getLogger(__name__)

def _group_emails(group_name: str) -> list[str]:
    User = get_user_model()
    emails = []
    for user in User.objects.filter(groups__name=group_name, is_active=True).distinct():
        email = (getattr(user, "email", "") or "").strip()
        if email:
            emails.append(email)
    return sorted(set(emails))

def _safe_send_workflow_email(subject: str, body: str, recipients: list[str]) -> None:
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

def _notify_endorsers_run_built(run) -> None:
    recipients = _group_emails("ER_PRICING_ENDORSER")
    if not recipients:
        return
    subject = f"ER Pricing Run Built: Run {run.id}"
    body = (
        f"An ER Pricing run has been built and is ready for endorsement.\\n\\n"
        f"Run ID: {run.id}\\n"
        f"Run date: {run.run_date}\\n"
        f"Current status: {run.status}\\n"
    )
    _safe_send_workflow_email(subject, body, recipients)

def _notify_approvers_run_endorsed(run) -> None:
    recipients = _group_emails("ER_PRICING_APPROVER")
    if not recipients:
        return
    subject = f"ER Pricing Run Endorsed: Run {run.id}"
    body = (
        f"An ER Pricing run has been endorsed and is ready for approval.\\n\\n"
        f"Run ID: {run.id}\\n"
        f"Run date: {run.run_date}\\n"
        f"Current status: {run.status}\\n"
    )
    _safe_send_workflow_email(subject, body, recipients)

def _notify_creator_and_endorsers_run_approved(run) -> None:
    recipients = _group_emails("ER_PRICING_ENDORSER")
    creator_email = (getattr(getattr(run, "created_by", None), "email", "") or "").strip()
    if creator_email:
        recipients.append(creator_email)
    recipients = sorted(set(recipients))
    if not recipients:
        return
    subject = f"ER Pricing Run Approved: Run {run.id}"
    body = (
        f"An ER Pricing run has been approved.\\n\\n"
        f"Run ID: {run.id}\\n"
        f"Run date: {run.run_date}\\n"
        f"Current status: {run.status}\\n"
    )
    _safe_send_workflow_email(subject, body, recipients)

@login_required
def run_change_status(request, run_id: int):
"""
if anchor in views_src and "def _safe_send_workflow_email(" not in views_src:
    views_src = views_src.replace(anchor, helper_block, 1)

# 3) Notify on endorse
old_endorse = """        if action == "endorse":
            run.status = "SUBMITTED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_ENDORSE)
            messages.success(request, "Run endorsed.")
            return redirect("er_pricing:run_detail", run_id=run.id)
"""
new_endorse = """        if action == "endorse":
            run.status = "SUBMITTED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_ENDORSE)
            _notify_approvers_run_endorsed(run)
            messages.success(request, "Run endorsed.")
            return redirect("er_pricing:run_detail", run_id=run.id)
"""
if old_endorse in views_src:
    views_src = views_src.replace(old_endorse, new_endorse, 1)

# 4) Notify on approve
old_approve = """        if action == "approve":
            run.status = "LOCKED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_APPROVE)
            messages.success(request, "Run approved and locked.")
            return redirect("er_pricing:run_detail", run_id=run.id)
"""
new_approve = """        if action == "approve":
            run.status = "LOCKED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_APPROVE)
            _notify_creator_and_endorsers_run_approved(run)
            messages.success(request, "Run approved and locked.")
            return redirect("er_pricing:run_detail", run_id=run.id)
"""
if old_approve in views_src:
    views_src = views_src.replace(old_approve, new_approve, 1)

# 5) Notify on build completion
old_build_end = """    messages.success(request, "RUN completed: route-level + weighted IBLC + price build-up calculated and saved.")
    logger.info("RUN completed for run_id=%s status=%s", run_id, run.status)

    return redirect("er_pricing:run_detail", run_id=run.id)
"""
new_build_end = """    _notify_endorsers_run_built(run)
    messages.success(request, "RUN completed: route-level + weighted IBLC + price build-up calculated and saved.")
    logger.info("RUN completed for run_id=%s status=%s", run_id, run.status)

    return redirect("er_pricing:run_detail", run_id=run.id)
"""
if old_build_end in views_src:
    views_src = views_src.replace(old_build_end, new_build_end, 1)

# 6) Add email settings to settings.py if missing
if "EMAIL_BACKEND = os.getenv(" not in settings_src:
    settings_src += """

# =========================
# Email / SMTP
# =========================
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "0") == "1"
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "no-reply@mera.mw")
"""
views_path.write_text(views_src)
settings_path.write_text(settings_src)

print(f"Patched: {views_path}")
print(f"Patched: {settings_path}")
