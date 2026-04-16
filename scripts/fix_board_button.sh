#!/usr/bin/env bash
set -euo pipefail

FILE="/app/er_pricing/templates/er_pricing/run_detail.html"
TS="$(date +%Y%m%d_%H%M%S)"

cp -a "$FILE" "${FILE}.bak_${TS}"
echo "Backup created: ${FILE}.bak_${TS}"

python - <<'PY'
from pathlib import Path
import re

path = Path("/app/er_pricing/templates/er_pricing/run_detail.html")
s = path.read_text(encoding="utf-8")

# --- 1) Fix the broken onclick quotes (this can break templates/JS) ---
# Current file contains: onclick="return confirm("Reject this run? ...")"
# Replace with safe single-quote confirm.
s = s.replace(
    'onclick="return confirm("Reject this run? This ends the workflow.")"',
    "onclick=\"return confirm('Reject this run? This ends the workflow.')\""
)

# --- 2) In SUBMITTED block: wrap action buttons and add a disabled Board Approved on far right ---
sub_pat = re.compile(
    r'(\{%\s*elif\s+run\.status\s*==\s*"SUBMITTED"\s+and\s+is_approver\s*%\}.*?'
    r'<textarea[^>]*></textarea>\s*)'
    r'(?P<buttons>'
    r'<button class="btn btn-primary" name="action" value="approve" type="submit">Approve</button>\s*'
    r'<button class="btn btn-light" name="action" value="request_changes" type="submit">Request Changes</button>\s*'
    r'<button class="btn btn-danger" name="action" value="reject" type="submit"[^>]*>Reject</button>\s*)',
    re.DOTALL
)

def sub_repl(m):
    head = m.group(1)
    buttons = m.group("buttons")
    return head + (
        '<div style="display:flex; justify-content:space-between; align-items:center; gap:14px; flex-wrap:wrap;">\n'
        '  <div style="display:flex; gap:8px; flex-wrap:wrap;">\n'
        f'    {buttons}\n'
        '  </div>\n'
        '  <div style="margin-left:auto;">\n'
        '    <button class="btn btn-success" type="button" disabled '
        'style="opacity:.6; cursor:not-allowed;" '
        'title="Approve the run first, then use Board Approved once the Board accepts the prices.">'
        'Board Approved</button>\n'
        '  </div>\n'
        '</div>\n'
    )

s2, n_sub = sub_pat.subn(sub_repl, s, count=1)
if n_sub == 0:
    print("WARNING: Could not patch SUBMITTED buttons block (pattern not found).")
    s2 = s

# --- 3) Add an APPROVED block for Board Approved (visible after approve) ---
# Insert BEFORE the final "{% else %}" inside the Workflow Actions if/elif chain.
approved_block = r'''
  {% elif run.status == "APPROVED" and is_approver %}
    <div class="muted" style="margin-bottom:8px;">
      Run approved. If the Board accepts the new prices, click <strong>Board Approved</strong>.
      If the Board rejects, do nothing (the next run will keep using the previous deemed values).
    </div>

    <div style="display:flex; justify-content:flex-end; align-items:center; gap:10px; flex-wrap:wrap;">
      {% if run.board_approved %}
        <button class="btn btn-success" type="button" disabled style="opacity:.75; cursor:not-allowed;">
          Board Approved ✓
        </button>
        {% if run.board_approved_at %}
          <span class="muted" style="font-size:12px;">{{ run.board_approved_at|date:"Y-m-d H:i" }}</span>
        {% endif %}
      {% else %}
        <form method="post" action="{% url 'er_pricing:run_board_approved' run_id=run.id %}" style="margin:0;">
          {% csrf_token %}
          <button class="btn btn-success" type="submit"
            onclick="return confirm('Mark this run as Board Approved? This will allow next runs to use these ACTUALS as DEEMED.');">
            Board Approved
          </button>
        </form>
      {% endif %}
    </div>
'''

# Find the Workflow Actions chain and inject the APPROVED branch if not already present
if 'run.status == "APPROVED" and is_approver' not in s2:
    # Insert just before the "{% else %}" that belongs to the workflow actions chain.
    # We anchor on the first occurrence of: "{% else %}\n    <div class="muted">No workflow actions ..."
    anchor = re.search(r'\n\s*\{%\s*else\s*%\}\s*\n\s*<div class="muted">No workflow actions available', s2)
    if not anchor:
        raise SystemExit("ERROR: Could not find Workflow Actions '{% else %}' anchor to insert APPROVED block.")
    insert_at = anchor.start()
    s2 = s2[:insert_at] + approved_block + "\n" + s2[insert_at:]
else:
    print("NOTE: APPROVED board block already present; skipping insert.")

path.write_text(s2, encoding="utf-8")
print("Template patched successfully.")
PY

echo
echo "=== Quick verify: show Workflow Actions area ==="
nl -ba "$FILE" | sed -n '55,120p'

echo
echo "=== Verify: board-approved references in template ==="
grep -n "Board Approved" "$FILE" || true
