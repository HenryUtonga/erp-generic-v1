from pathlib import Path

TARGET = Path("er_pricing/engine_buildup.py")
lines = TARGET.read_text().splitlines()

out = []
in_func = False
changed = False

for line in lines:
    if line.startswith("def build_weighted_iblc_only_for_run"):
        in_func = True

    # Replace weight line
    if in_func and line.strip() == 'w = pct / Decimal("100") if pct else Decimal("0")':
        out.append('        w = Decimal("1") if is_deemed else (pct / Decimal("100") if pct else Decimal("0"))')
        changed = True
        continue

    out.append(line)

TARGET.write_text("\n".join(out) + "\n")

print("PATCH DONE:", changed)
if not changed:
    raise SystemExit("Pattern not matched – inspect function manually.")
