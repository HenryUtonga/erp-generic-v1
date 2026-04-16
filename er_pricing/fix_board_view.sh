#!/usr/bin/env bash
set -euo pipefail

# Fix: insert run_board_approved view into /app/er_pricing/views.py (inside container)
# Also ensure timezone import exists.
#
# NOTE: models.py, engine_buildup.py, urls.py were already patched earlier.
# This script only repairs the views.py patch that failed due to quoting.

sudo docker compose exec -T web bash -lc '
set -e
FILE=/app/er_pricing/views.py
TS=$(date +%Y%m%d_%H%M%S)

cp -a "$FILE" "${FILE}.bak_${TS}"
echo "Backup created: ${FILE}.bak_${TS}"

python - << "PY"
import re
from pathlib import Path

path = Path("/app/er_pricing/views.py")
s = path.read_text(encoding="utf-8")

# 1) Ensure timezone import
if "from django.utils import timezone" not in s:
    # Insert near other django imports (best-effort)
    # Prefer placing after "from django.utils..." if exists, else after first block of imports.
    m = re.search(r"(from django\.utils[^\n]*\n)", s)
    if m:
        insert_at = m.end()
        s = s[:insert_at] + "from django.utils import timezone\n" + s[insert_at:]
    else:
        # Put after other django imports (after django.shortcuts import ... if exists)
        m2 = re.search(r"(from django\.shortcuts[^\n]*\n)", s)
        if m2:
            insert_at = m2.end()
            s = s[:insert_at] + "from django.utils import timezone\n" + s[insert_at:]
        else:
            # Fallback: prepend
            s = "from django.utils import timezone\n" + s

# 2) If view already exists, stop
if re.search(r"^def\s+run_board_approved\s*\(", s, flags=re.M):
    path.write_text(s, encoding="utf-8")
    print("run_board_approved already exists. No changes needed.")
    raise SystemExit(0)

view_code = r"""
@login_required
def run_board_approved(request, run_id):
    \"\"\"Final board acceptance.
    If board_approved is set on a LOCKED run, its ACTUALS become the next run's DEEMED.
    \"\"\"
    run = get_object_or_404(PricingRun, id=run_id)

    # Only allow POST to change state
    if request.method != "POST":
        return redirect("er_pricing:run_detail", run_id=run.id)

    # Must be LOCKED first (your workflow: built -> endorsed -> approved -> locked -> board approved)
    if run.status != "LOCKED":
        messages.error(request, "Run must be LOCKED before Board Approved can be applied.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    run.board_approved = True
    run.board_approved_at = timezone.now()
    run.save(update_fields=["board_approved", "board_approved_at"])

    messages.success(request, "Board Approved saved. This run’s ACTUALS will feed the next run’s DEEMED.")
    return redirect("er_pricing:run_detail", run_id=run.id)
"""

# 3) Choose insertion point: after run_lock (preferred), else after run_approve, else append end
def insert_after(func_name: str, text: str) -> str | None:
    # Find "def func_name(...):" then insert after that whole function block (best-effort by next top-level def)
    pat = re.compile(rf"^def\s+{re.escape(func_name)}\s*\(.*?\):\s*$", re.M)
    m = pat.search(text)
    if not m:
        return None

    start = m.start()
    # Find next top-level "def " after the current function
    m_next = re.search(r"^\s*def\s+[A-Za-z_]\w*\s*\(", text[m.end():], flags=re.M)
    if m_next:
        insert_pos = m.end() + m_next.start()
    else:
        insert_pos = len(text)

    return text[:insert_pos] + "\n" + view_code.strip("\n") + "\n\n" + text[insert_pos:]

out = insert_after("run_lock", s)
if out is None:
    out = insert_after("run_approve", s)

if out is None:
    # Append near end (but before "if __name__" if any)
    m_end = re.search(r"^if\s+__name__\s*==\s*[\"\\\']__main__[\"\\\']\s*:\s*$", s, flags=re.M)
    if m_end:
        out = s[:m_end.start()] + "\n\n" + view_code.strip("\n") + "\n\n" + s[m_end.start():]
    else:
        out = s.rstrip() + "\n\n" + view_code.strip("\n") + "\n"

path.write_text(out, encoding="utf-8")
print("Inserted run_board_approved into views.py successfully.")
PY

# quick verify
echo
echo "== Verify view exists now =="
grep -n \"def run_board_approved\" -n \"$FILE\" || true
'
echo "Done."
