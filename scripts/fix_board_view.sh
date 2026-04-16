#!/usr/bin/env bash
set -euo pipefail

echo "=== Fix: add run_board_approved view into /app/er_pricing/views.py ==="

sudo docker compose exec -T web bash -lc '
set -e
FILE=/app/er_pricing/views.py
TS=$(date +%Y%m%d_%H%M%S)

cp -a "$FILE" "${FILE}.bak_${TS}"
echo "Backup created: ${FILE}.bak_${TS}"

python - <<'"'"'PY'"'"'
from pathlib import Path
import re

path = Path("/app/er_pricing/views.py")
s = path.read_text(encoding="utf-8")

# 0) If view already exists, do nothing
if re.search(r"^def\s+run_board_approved\s*\(", s, flags=re.M):
    print("run_board_approved already exists. No change.")
    raise SystemExit(0)

# 1) Ensure required imports exist (messages, timezone)
def ensure_import_line(text: str, line: str, after_pattern: str) -> str:
    if line in text:
        return text
    m = re.search(after_pattern, text, flags=re.M)
    if not m:
        # fallback: insert at top
        return line + "\n" + text
    insert_at = m.end()
    return text[:insert_at] + "\n" + line + text[insert_at:]

# Try to place after other django imports if possible
s = ensure_import_line(
    s,
    "from django.contrib import messages",
    r"^from django\.contrib\.[^\n]+\n"
)

s = ensure_import_line(
    s,
    "from django.utils import timezone",
    r"^from django\.[^\n]+\n"
)

# 2) Insert view code just BEFORE price_buildup (good stable anchor)
anchor = re.search(r"^def\s+price_buildup\s*\(", s, flags=re.M)
if not anchor:
    raise SystemExit("ERROR: Could not find def price_buildup(...). Refusing to patch automatically.")

insert_pos = anchor.start()

view_code = "\n\n" + "\n".join([
    "@login_required",
    "def run_board_approved(request, run_id):",
    "    \"\"\"",
    "    Board decision gate:",
    "    - Only when Board Approved is clicked do we allow this run ACTUALs to become next run DEEMED.",
    "    - If not clicked, next run continues using the previous run DEEMED (engine_buildup.py now enforces this).",
    "    \"\"\"",
    "    run = get_object_or_404(PricingRun, pk=run_id)",
    "",
    "    # Only allow POST",
    "    if request.method != \"POST\":",
    "        return redirect(\"er_pricing:run_detail\", run_id=run.id)",
    "",
    "    # Safety rule: only after LOCKED (finalized internally)",
    "    if getattr(run, \"status\", None) != \"LOCKED\":",
    "        messages.error(request, \"Run must be LOCKED before Board Approval can be recorded.\")",
    "        return redirect(\"er_pricing:run_detail\", run_id=run.id)",
    "",
    "    run.board_approved = True",
    "    run.board_approved_at = timezone.now()",
    "    run.save(update_fields=[\"board_approved\", \"board_approved_at\"])",
    "",
    "    # Audit trail (action string is OK even if not in ACTION_CHOICES; stored as text)",
    "    try:",
    "        PricingRunReview.objects.create(",
    "            run=run,",
    "            action=\"BOARD_APPROVED\",",
    "            comment=\"Board approved\",",
    "            performed_by=request.user,",
    "        )",
    "    except Exception:",
    "        # never block the operation due to audit logging",
    "        pass",
    "",
    "    messages.success(request, \"Board Approved saved. Next run will use this run ACTUALs as DEEMED.\")",
    "    return redirect(\"er_pricing:run_detail\", run_id=run.id)",
]) + "\n"

s2 = s[:insert_pos] + view_code + s[insert_pos:]
path.write_text(s2, encoding="utf-8")
print("Inserted run_board_approved view successfully.")
PY

echo
echo "== Verify insertion (grep) =="
grep -n \"def run_board_approved\" -n \"$FILE\" || true
'
