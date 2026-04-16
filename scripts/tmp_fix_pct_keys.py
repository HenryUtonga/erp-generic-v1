from pathlib import Path

p = Path("er_pricing/views.py")
lines = p.read_text().splitlines(True)

out = []
changed = False

for ln in lines:

    # Replace current wrong mapping
    if "block['PERCENTAGE_CHANGE'] = pct * Decimal('100')" in ln:
        out.append("        block['PCT_CHANGE_PUMP'] = pct * Decimal('100')\n")
        changed = True
        continue

    out.append(ln)

p.write_text("".join(out))

print("PATCH DONE. changed =", changed)
if not changed:
    raise SystemExit("Expected pump % mapping not found.")
