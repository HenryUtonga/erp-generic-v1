from pathlib import Path

target = Path("/opt/workflow/django/memo/views.py")
text = target.read_text()

if "def _safe_send_memo_email(" in text:
    print("Memo notification helpers already exist. No changes made.")
    raise SystemExit(0)

if "from django.conf import settings" not in text:
    text = text.replace(
        "from django.contrib import messages\n",
        "from django.contrib import messages\nfrom django.conf import settings\n",
        1,
    )

if "from django.core.mail import send_mail" not in text:
    text = text.replace(
        "from django.http import JsonResponse\n",
        "from django.http import JsonResponse\nfrom django.core.mail import send_mail\n",
        1,
    )

if "from django.urls import reverse" not in text:
    text = text.replace(
        "from django.shortcuts import get_object_or_404, redirect, render\n",
        "from django.shortcuts import get_object_or_404, redirect, render\nfrom django.urls import reverse\n",
        1,
    )

if "from django.utils.http import urlencode" not in text:
    text = text.replace(
        "from django.views.decorators.http import require_POST\n",
        "from django.views.decorators.http import require_POST\nfrom django.utils.http import urlencode\n",
        1,
    )

if "import logging" not in text:
    text = text.replace(
        "from memo.services.dspace import search_dspace\n",
        "from memo.services.dspace import search_dspace\nimport logging\n",
        1,
    )

anchor = "def _get_department_root(department_code):\n"
helpers = '''notify_logger = logging.getLogger(__name__)


def _memo_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _safe_send_memo_email(subject: str, body: str, recipients: list[str]) -> None:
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


def _memo_absolute_base(request):
    return request.build_absolute_uri("/").rstrip("/")


def _memo_detail_link(request, memo):
    return f"{_memo_absolute_base(request)}{reverse('memo:detail', args=[memo.id])}"


def _memo_action_link(request, memo):
    target_module = (getattr(getattr(memo, "memo_type", None), "target_module", "") or "").strip().upper()
    memo_link = _memo_detail_link(request, memo)

    if target_module == "TRAVEL":
        return memo_link + "?" + urlencode({"next_action": "create_travel", "memo_reference": memo.reference})
    if target_module == "PROCUREMENT":
        return memo_link + "?" + urlencode({"next_action": "create_procurement", "memo_reference": memo.reference})

    return memo_link


'''
if anchor not in text:
    print("Anchor for helper insertion not found. No changes made.")
    raise SystemExit(1)

text = text.replace(anchor, helpers + anchor, 1)

target.write_text(text)
print(f"Patched: {target}")
