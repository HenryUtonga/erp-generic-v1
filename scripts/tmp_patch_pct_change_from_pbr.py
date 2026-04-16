from pathlib import Path

TARGET = Path("er_pricing/views.py")
lines = TARGET.read_text().splitlines(True)

out = []
in_attach = False
changed = False

for line in lines:
    # enter/exit _attach_pbr
    if line.strip().startswith("def _attach_pbr("):
        in_attach = True
    elif in_attach and line.startswith("    def ") and not line.strip().startswith("def _attach_pbr("):
        in_attach = False

    out.append(line)

    # Insert mapping right after KWACHA_PER_LITRE assignment (good stable anchor)
    if in_attach and line.strip() == "block['KWACHA_PER_LITRE'] = _d(getattr(pbr, 'kwacha_per_litre', 0))":
        # Prevent double insert if re-run
        already = any("pct_change_pump" in x for x in lines)
        if not already:
            out.append("\n")
            out.append("        # Percentage Change (Pump) stored as fraction e.g. -0.0836 == -8.36%\n")
            out.append("        pct = _d(getattr(pbr, 'pct_change_pump', 0))\n")
            out.append("        block['PERCENTAGE_CHANGE'] = pct * Decimal('100')\n")
            changed = True

TARGET.write_text("".join(out))
print("PATCH DONE. changed=", changed)
if not changed:
    print("NOTE: Patch not applied (likely already patched or anchor changed). Search views.py for pct_change_pump.")
