from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
src = path.read_text()

old1 = '''    if request.method == "POST" and status_norm in ("LOCKED", "REJECTED"):
        return HttpResponseForbidden("Run is locked/read-only. No further changes allowed.")
'''
new1 = '''    if request.method == "POST" and status_norm in ("LOCKED", "REJECTED"):
        messages.error(request, "Run is locked/read-only. No further changes allowed.")
        qs = "?show=all" if show_all else ""
        return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")
'''
src = src.replace(old1, new1)

old2 = '''@login_required
def run_change_status(request, run_id: int):
    if _is_auditor(request.user):
        return HttpResponseForbidden("Auditors have read-only access.")

    if request.method != "POST":
        return HttpResponseForbidden("POST required")

    from er_pricing.models import PricingRun, PricingRunReview

    run = PricingRun.objects.get(id=run_id)
    status_norm = (run.status or "").strip().upper()

    if status_norm in ("BUILT", "LOCKED", "REJECTED"):
        return HttpResponseForbidden("Run is final (BUILT/LOCKED/REJECTED). No further changes allowed.")
'''
new2 = '''@login_required
def run_change_status(request, run_id: int):
    run = PricingRun.objects.get(id=run_id)

    if _is_auditor(request.user):
        messages.error(request, "Auditors have read-only access.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    if request.method != "POST":
        messages.error(request, "POST required.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    from er_pricing.models import PricingRunReview

    status_norm = (run.status or "").strip().upper()

    if status_norm in ("BUILT", "LOCKED", "REJECTED"):
        messages.error(request, "Run is final (BUILT/LOCKED/REJECTED). No further changes allowed.")
        return redirect("er_pricing:run_detail", run_id=run.id)
'''
src = src.replace(old2, new2)

old3 = '''        if status_norm != "DRAFT":
            return HttpResponseForbidden("Only DRAFT runs can be reviewed by ENDORSER.")
'''
new3 = '''        if status_norm != "DRAFT":
            messages.error(request, "Only DRAFT runs can be reviewed by ENDORSER.")
            return redirect("er_pricing:run_detail", run_id=run.id)
'''
src = src.replace(old3, new3)

old4 = '''        if status_norm != "SUBMITTED":
            return HttpResponseForbidden("Only SUBMITTED runs can be reviewed by APPROVER.")
'''
new4 = '''        if status_norm != "SUBMITTED":
            messages.error(request, "Only SUBMITTED runs can be reviewed by APPROVER.")
            return redirect("er_pricing:run_detail", run_id=run.id)
'''
src = src.replace(old4, new4)

old5 = '''    if action in ("endorse", "request_changes", "reject"):
        return HttpResponseForbidden("Only ENDORSER can perform this action.")
    if action == "approve":
        return HttpResponseForbidden("Only APPROVER can approve.")

    return HttpResponseForbidden("Unknown action")
'''
new5 = '''    if action in ("endorse", "request_changes", "reject"):
        messages.error(request, "Only ENDORSER can perform this action.")
        return redirect("er_pricing:run_detail", run_id=run.id)
    if action == "approve":
        messages.error(request, "Only APPROVER can approve.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    messages.error(request, "Unknown action.")
    return redirect("er_pricing:run_detail", run_id=run.id)
'''
src = src.replace(old5, new5)

path.write_text(src)
print(f"Patched: {path}")
