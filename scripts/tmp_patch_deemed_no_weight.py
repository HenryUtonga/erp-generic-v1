from pathlib import Path

TARGET = Path("er_pricing/views.py")
lines = TARGET.read_text().splitlines()

out = []
in_compute = False

changed_sig = changed_w = changed_deemed = changed_actual = False

for line in lines:
    if line.startswith("def compute_build_for_run"):
        in_compute = True

    # change weighted_rollup signature
    if in_compute and line.strip() == "def weighted_rollup(run_obj: PricingRun) -> dict:":
        out.append("    def weighted_rollup(run_obj: PricingRun, ignore_shares: bool = False) -> dict:")
        changed_sig = True
        continue

    # change weight lookup line
    if in_compute and line.strip() == 'w = shares.get(key, Decimal("0"))':
        out.append('            w = Decimal("1") if ignore_shares else shares.get(key, Decimal("0"))')
        changed_w = True
        continue

    # make deemed ignore shares
    if in_compute and line.strip() == "deemed_roll = weighted_rollup(prev_run) if prev_run else {}":
        out.append("    # DEEMED: use previous run totals WITHOUT weighting (do NOT depend on current route_share_pct)")
        out.append("    deemed_roll = weighted_rollup(prev_run, ignore_shares=True) if prev_run else {}")
        changed_deemed = True
        continue

    # keep actual weighted
    if in_compute and line.strip() == "actual_roll = weighted_rollup(run)":
        out.append("    # ACTUAL: keep weighting by current run route_share_pct")
        out.append("    actual_roll = weighted_rollup(run)")
        changed_actual = True
        continue

    # leave compute_build_for_run when next top-level def starts
    if in_compute and line.startswith("def ") and not line.startswith("def compute_build_for_run"):
        in_compute = False

    out.append(line)

TARGET.write_text("\n".join(out) + "\n")

print("PATCH DONE")
print(" changed signature:", changed_sig)
print(" changed weight line:", changed_w)
print(" changed deemed_roll:", changed_deemed)
print(" changed actual_roll:", changed_actual)

if not (changed_sig and changed_w and changed_deemed and changed_actual):
    raise SystemExit("Patch incomplete: patterns did not match exactly.")
