from pathlib import Path

TARGET = Path("er_pricing/views.py")
lines = TARGET.read_text().splitlines(True)

out = []
changed_wrong_line = False
changed_pct_pump = False

for ln in lines:
    # 1) REMOVE the wrong mapping: pct_change_pump must NOT populate "PERCENTAGE_CHANGE"
    #    (that row is the IBLC change row and you want it to remain zero)
    if ln.strip() == "block['PERCENTAGE_CHANGE'] = _d(getattr(pbr, 'pct_change_pump', 0))":
        out.append("        # Keep IBLC % change row separate (leave as 0 here)\n")
        out.append("        block['PERCENTAGE_CHANGE'] = Decimal('0')\n")
        changed_wrong_line = True
        continue

    # 2) FIX the correct key used by the '%age Change' row.
    #    pct_change_pump stored as fraction (-0.0836 == -8.36%), so multiply by 100 for display.
    if ln.strip() == 'block["PCT_CHANGE_PUMP"]    = _d(getattr(pbr, "pct_change_pump", None))':
        out.append('        block["PCT_CHANGE_PUMP"]    = _d(getattr(pbr, "pct_change_pump", 0)) * Decimal("100")\n')
        changed_pct_pump = True
        continue

    out.append(ln)

TARGET.write_text("".join(out))

print("PATCH DONE")
print(" changed wrong PERCENTAGE_CHANGE mapping:", changed_wrong_line)
print(" changed PCT_CHANGE_PUMP mapping:", changed_pct_pump)

if not (changed_wrong_line and changed_pct_pump):
    raise SystemExit("Patch incomplete: expected lines not found. Grep views.py for pct_change_pump/PCT_CHANGE_PUMP and patch manually.")
