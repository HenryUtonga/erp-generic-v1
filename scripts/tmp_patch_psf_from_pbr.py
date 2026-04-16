from pathlib import Path

TARGET = Path("er_pricing/views.py")
lines = TARGET.read_text().splitlines()

out = []
changed_attach = False
changed_apply = False

in_attach = False
in_apply = False

for line in lines:

    if line.strip().startswith("def _attach_pbr("):
        in_attach = True
    if in_attach and line.strip().startswith("def ") and not line.strip().startswith("def _attach_pbr("):
        in_attach = False

    if line.strip().startswith("def apply_price_stabilization("):
        in_apply = True
    if in_apply and line.strip().startswith("def ") and not line.strip().startswith("def apply_price_stabilization("):
        in_apply = False

    if in_attach and "UNDER_RECOVERY" in line and "getattr(pbr" in line:
        out.append(line)
        out.append("        block['PRICE_STABILIZATION_FUND'] = _d(getattr(pbr, 'psf_fund_tpl', 0))\n")
        changed_attach = True
        continue

    if in_apply and "PRICE_STABILIZATION_FUND" in line and "0.05" in line:
        out.append('        if not _d(block.get("PRICE_STABILIZATION_FUND")):\n')
        out.append('            block["PRICE_STABILIZATION_FUND"] = (iblc * Decimal("0.05")) if iblc else Decimal("0")\n')
        changed_apply = True
        continue

    out.append(line)

TARGET.write_text("\n".join(out) + "\n")

print("PATCH DONE")
print(" changed_attach:", changed_attach)
print(" changed_apply:", changed_apply)