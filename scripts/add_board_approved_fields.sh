#!/usr/bin/env bash
set -euo pipefail

echo "=== Add Board Approved workflow (model + engine + url + view + template) ==="

WEB="sudo docker compose exec -T web bash -lc"
TS="$(date +%Y%m%d_%H%M%S)"

echo
echo "1) Patch models.py: add PricingRun.board_approved + board_approved_at"
$WEB "
set -e
FILE=/app/er_pricing/models.py
cp -a \"\$FILE\" \"\${FILE}.bak_${TS}\"
python - <<'PY'
from pathlib import Path
import re

p = Path('/app/er_pricing/models.py')
s = p.read_text()

# Find PricingRun model block and insert fields if missing
if 'board_approved' in s:
    print('models.py already has board_approved; skipping insert')
    raise SystemExit(0)

# Insert after status field (best anchor)
pattern = r\"(\\n\\s*status\\s*=\\s*models\\.CharField\\([^\\n]*\\)\\n)\"
m = re.search(pattern, s)
if not m:
    raise SystemExit('ERROR: Could not find PricingRun.status field to anchor insert')

insert = (
    m.group(1)
    + \"    # Board acceptance flag: controls whether this run's ACTUAL becomes next run's DEEMED\\n\"
    + \"    board_approved = models.BooleanField(default=False, db_index=True)\\n\"
    + \"    board_approved_at = models.DateTimeField(null=True, blank=True)\\n\"
)

s2 = s[:m.start(1)] + insert + s[m.end(1):]
p.write_text(s2)
print('Inserted PricingRun.board_approved and board_approved_at')
PY

echo \"Backup created: \${FILE}.bak_${TS}\"
"

echo
echo "2) Make migrations + migrate"
$WEB "
set -e
cd /app
python manage.py makemigrations er_pricing
python manage.py migrate
"

echo
echo "3) Patch engine_buildup.py: deemed selection depends on prev.board_approved"
$WEB "
set -e
FILE=/app/er_pricing/engine_buildup.py
cp -a \"\$FILE\" \"\${FILE}.bak_${TS}\"

python - <<'PY'
from pathlib import Path
import re

p = Path('/app/er_pricing/engine_buildup.py')
s = p.read_text()

# --- Patch #1: build_weighted_iblc_only_for_run deemed block ---
# Replace the existing prev_fwr logic with board_approved-aware logic.
old_block_re = re.compile(
    r\"\"\"\\s*prev_fwr\\s*=\\s*FuelWeightedResult\\.objects\\.filter\\(run=prev, fuel=fuel\\)\\.first\\(\\)\\n\\s*if\\s+prev_fwr\\s+and\\s+prev_fwr\\.wiblc_tpl\\s+is\\s+not\\s+None:\\n\\s*deemed_iblc\\s*=\\s*prev_fwr\\.wiblc_tpl\\n\\s*else:\\n\\s*deemed_iblc\\s*=\\s*_weighted_sum\\(prev, fuel, lambda r: r\\.iblc_llw_tpl\\)\\n\"\"\",
    re.M
)

new_block = (
    \"        prev_fwr = FuelWeightedResult.objects.filter(run=prev, fuel=fuel).first()\\n\"
    \"        if prev_fwr:\\n\"
    \"            if getattr(prev, 'board_approved', False):\\n\"
    \"                # Board approved => next run DEEMED = previous run ACTUAL\\n\"
    \"                deemed_iblc = prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)\\n\"
    \"            else:\\n\"
    \"                # Not board approved => carry forward the same DEEMED used in previous run\\n\"
    \"                deemed_iblc = prev_fwr.diblc_tpl if prev_fwr.diblc_tpl is not None else (prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl))\\n\"
    \"        else:\\n\"
    \"            deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)\\n\"
)

s2, n1 = old_block_re.subn(new_block, s, count=1)
if n1 != 1:
    raise SystemExit(f'ERROR: Could not patch build_weighted_iblc_only_for_run deemed block (matches={n1})')

# --- Patch #2: build_fuel_buildup_for_run deemed block ---
# Replace:
#   deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)
# with board_approved-aware logic using prev FuelWeightedResult.
old_line_re = re.compile(
    r\"\"\"\\n\\s*# 2\\) deemed IBLC \\(previous run, weighted\\)\\n\\s*prev = _previous_run\\(run\\)\\n\\s*deemed_iblc = ZERO\\n\\s*if prev:\\n\\s*    deemed_iblc = _weighted_sum\\(prev, fuel, lambda r: r\\.iblc_llw_tpl\\)\\n\"\"\",
    re.M
)

new_lines = (
    \"\\n    # 2) deemed IBLC (previous run, board-dependent)\\n\"
    \"    prev = _previous_run(run)\\n\"
    \"    deemed_iblc = ZERO\\n\"
    \"    if prev:\\n\"
    \"        prev_fwr = FuelWeightedResult.objects.filter(run=prev, fuel=fuel).first()\\n\"
    \"        if prev_fwr:\\n\"
    \"            if getattr(prev, 'board_approved', False):\\n\"
    \"                deemed_iblc = prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)\\n\"
    \"            else:\\n\"
    \"                deemed_iblc = prev_fwr.diblc_tpl if prev_fwr.diblc_tpl is not None else (prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl))\\n\"
    \"        else:\\n\"
    \"            deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)\\n\"
)

s3, n2 = old_line_re.subn(new_lines, s2, count=1)
if n2 != 1:
    raise SystemExit(f'ERROR: Could not patch build_fuel_buildup_for_run deemed block (matches={n2})')

p.write_text(s3)
print('Patched engine_buildup.py deemed logic (board-approved aware)')
PY

echo \"Backup created: \${FILE}.bak_${TS}\"
"

echo
echo "4) Patch urls.py: add board-approved endpoint"
$WEB "
set -e
FILE=/app/er_pricing/urls.py
cp -a \"\$FILE\" \"\${FILE}.bak_${TS}\"

python - <<'PY'
from pathlib import Path

p = Path('/app/er_pricing/urls.py')
s = p.read_text()

if 'run_board_approved' in s:
    print('urls.py already has run_board_approved; skipping')
    raise SystemExit(0)

needle = 'urlpatterns = ['
i = s.find(needle)
if i == -1:
    raise SystemExit('ERROR: Could not find urlpatterns = [')

# Insert near other run actions; simplest: add after system-admin routes or after run_detail patterns if present.
# We'll append just before closing bracket to avoid brittle anchors.
ins = \"    path(\\\"runs/<int:run_id>/board-approved/\\\", views.run_board_approved, name=\\\"run_board_approved\\\"),\\n\"

# Insert before the last closing bracket of urlpatterns list
pos = s.rfind(']')
if pos == -1:
    raise SystemExit('ERROR: Could not find closing ] for urlpatterns')

s2 = s[:pos] + ins + s[pos:]
p.write_text(s2)
print('Inserted run_board_approved url')
PY

echo \"Backup created: \${FILE}.bak_${TS}\"
"

echo
echo "5) Patch views.py: add run_board_approved view"
$WEB "
set -e
FILE=/app/er_pricing/views.py
cp -a \"\$FILE\" \"\${FILE}.bak_${TS}\"

python - <<'PY'
from pathlib import Path
import re

p = Path('/app/er_pricing/views.py')
s = p.read_text()

if 'def run_board_approved' in s:
    print('views.py already has run_board_approved; skipping')
    raise SystemExit(0)

# Ensure imports: timezone + redirect
if 'from django.utils import timezone' not in s:
    # add near other django imports (best effort)
    s = s.replace('from django.shortcuts import render', 'from django.shortcuts import render\\nfrom django.utils import timezone', 1)

if 'redirect' not in s:
    # if shortcuts line already has redirect, skip; else add
    s = re.sub(r'from django\\.shortcuts import ([^\\n]+)',
               lambda m: m.group(0) if 'redirect' in m.group(1) else f\"from django.shortcuts import {m.group(1).strip()}, redirect\",
               s, count=1)

# Insert view near other run actions: place just above price_buildup view if found, else append at end.
anchor = re.search(r'^def\\s+price_buildup\\b', s, re.M)
insert_at = anchor.start() if anchor else len(s)

view_code = '''
@login_required
def run_board_approved(request, run_id: int):
    # Button should be used by final approver after LOCKED when Board accepts prices.
    run = get_object_or_404(PricingRun, id=run_id)

    if request.method != "POST":
        return redirect("er_pricing:run_detail", run_id=run.id)

    # Only allow when locked
    if run.status != "LOCKED":
        messages.error(request, "Board approval can only be set when the run is LOCKED.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    run.board_approved = True
    run.board_approved_at = timezone.now()
    run.save(update_fields=["board_approved", "board_approved_at"])

    messages.success(request, "Board Approved recorded. Next run will use this run's ACTUAL as DEEMED.")
    return redirect("er_pricing:run_detail", run_id=run.id)

'''

s2 = s[:insert_at] + view_code + "\\n\\n" + s[insert_at:]
p.write_text(s2)
print('Inserted run_board_approved view')
PY

echo \"Backup created: \${FILE}.bak_${TS}\"
"

echo
echo "6) Patch run_detail.html: show Board Approved badge + button (POST)"
$WEB "
set -e
FILE=/app/er_pricing/templates/er_pricing/run_detail.html
cp -a \"\$FILE\" \"\${FILE}.bak_${TS}\"

python - <<'PY'
from pathlib import Path
import re

p = Path('/app/er_pricing/templates/er_pricing/run_detail.html')
s = p.read_text()

# Add a small badge near Status block, and a button for LOCKED + not board_approved
if 'Board Approved' in s and 'run_board_approved' in s:
    print('run_detail.html already patched; skipping')
    raise SystemExit(0)

# Insert badge right after the Status line block (best effort: after the closing </div> of muted status block)
# We'll place it after the status pill block ends (search for "</div>\\n\\n  <hr")
m = re.search(r'(</div>\\s*\\n\\s*\\n\\s*<hr\\s+style=\"margin:16px 0;)', s)
if not m:
    raise SystemExit('ERROR: Could not find status block area in run_detail.html')

badge_and_button = '''
  <div style="margin-top:10px;">
    <strong>Board:</strong>
    {% if run.board_approved %}
      <span style="display:inline-block; padding:2px 8px; border:1px solid #d1e7dd; background:#e9f7ef; color:#0f5132; border-radius:999px; font-size:12px;">
        Board Approved
      </span>
      {% if run.board_approved_at %}
        <span class="muted" style="margin-left:8px; font-size:12px;">{{ run.board_approved_at }}</span>
      {% endif %}
    {% else %}
      <span style="display:inline-block; padding:2px 8px; border:1px solid #fff3cd; background:#fff8e1; color:#664d03; border-radius:999px; font-size:12px;">
        Not Approved
      </span>
      {% if run.status == "LOCKED" %}
        <form method="post" action="{% url 'er_pricing:run_board_approved' run.id %}" style="display:inline-block; margin-left:10px;">
          {% csrf_token %}
          <button type="submit" style="padding:6px 10px; border:1px solid #198754; background:#198754; color:white; border-radius:8px; cursor:pointer;">
            Board approved
          </button>
        </form>
      {% endif %}
    {% endif %}
  </div>

'''

s2 = s[:m.start(1)] + badge_and_button + s[m.start(1):]
p.write_text(s2)
print('Inserted Board Approved UI into run_detail.html')
PY

echo \"Backup created: \${FILE}.bak_${TS}\"
"

echo
echo "7) Restart web"
sudo docker compose restart web

echo
echo "DONE ✅"
echo "Next: open run detail page, and when run is LOCKED you should see 'Board approved' button."
echo "When clicked, next run DEEMED logic will follow the rule."
