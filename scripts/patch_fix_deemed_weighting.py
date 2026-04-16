#!/usr/bin/env python3
import re
from datetime import datetime
from pathlib import Path

TARGET = Path("/opt/workflow/django/er_pricing/views.py")

def backup_file(path: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = path.with_suffix(path.suffix + f".bak_{ts}")
    bak.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"[OK] Backup created: {bak}")
    return bak

def main():
    if not TARGET.exists():
        raise SystemExit(f"[ERROR] Target not found: {TARGET}")

    src = TARGET.read_text(encoding="utf-8")

    # We patch compute_build_for_run so:
    # - ACTUAL uses CURRENT run shares (current run RoutePricingInput.route_share_pct)
    # - DEEMED uses PREVIOUS run shares (prev run RoutePricingInput.route_share_pct)
    #
    # This matches: "this year's deemed = last run's actual (weighted using last run shares)"
    #
    # IMPORTANT: This avoids using current run shares to weight previous run, and avoids unweighted summing.
    pattern = re.compile(
        r"""
        #\s*Pull\s*current\s*run\s*shares.*?\n
        \s*shares\s*=\s*\{\}\s*\n
        \s*for\s+row\s+in\s+RoutePricingInput\.objects\.filter\(run=run,\s*is_active=True\)\.values\("fuel_id",\s*"route_id",\s*"route_share_pct"\):\s*\n
        .*?\n
        \s*shares\[\(row\["fuel_id"\],\s*row\["route_id"\]\)\]\s*=\s*w\s*\n
        \s*\n
        \s*def\s+weighted_rollup\(run_obj:\s*PricingRun,\s*ignore_shares:\s*bool\s*=\s*False\)\s*->\s*dict:\s*\n
        """,
        re.VERBOSE | re.DOTALL
    )

    replacement = r'''# Pull CURRENT run shares (fuel_id, route_id) -> weight fraction
    shares_current = {}
    for row in RoutePricingInput.objects.filter(run=run, is_active=True).values("fuel_id", "route_id", "route_share_pct"):
        pct = _d(row["route_share_pct"])
        w = pct / Decimal("100") if pct else Decimal("0")
        shares_current[(row["fuel_id"], row["route_id"])] = w

    # Pull PREVIOUS run shares (deemed should follow last run's weights, not this run's)
    shares_prev = {}
    if prev_run:
        for row in RoutePricingInput.objects.filter(run=prev_run, is_active=True).values("fuel_id", "route_id", "route_share_pct"):
            pct = _d(row["route_share_pct"])
            w = pct / Decimal("100") if pct else Decimal("0")
            shares_prev[(row["fuel_id"], row["route_id"])] = w

    def weighted_rollup(run_obj: PricingRun, shares_map: dict, ignore_shares: bool = False) -> dict:
'''

    new_src, n = pattern.subn(replacement, src, count=1)
    if n != 1:
        print("[ERROR] Could not find the expected shares + weighted_rollup block to replace.")
        print("        No changes applied.")
        raise SystemExit(1)

    # Now patch the line that chooses w = ... shares.get(...)
    # old: w = Decimal("1") if ignore_shares else shares.get(key, Decimal("0"))
    new_src2, n2 = re.subn(
        r'w\s*=\s*Decimal\("1"\)\s*if\s*ignore_shares\s*else\s*shares\.get\(key,\s*Decimal\("0"\)\)',
        r'w = Decimal("1") if ignore_shares else shares_map.get(key, Decimal("0"))',
        new_src,
        count=1
    )
    if n2 != 1:
        print("[ERROR] Could not patch the weighting line inside weighted_rollup (shares.get -> shares_map.get).")
        print("        No changes applied.")
        raise SystemExit(1)

    # Now patch the calls:
    # old:
    #   deemed_roll = weighted_rollup(prev_run, ignore_shares=True)
    #   actual_roll = weighted_rollup(run)
    #
    # new:
    #   deemed_roll = weighted_rollup(prev_run, shares_prev, ignore_shares=False)  (fallback to ignore_shares=True if no shares_prev)
    #   actual_roll = weighted_rollup(run, shares_current, ignore_shares=False)
    new_src3 = new_src2

    # Replace deemed_roll line (handle slight variations)
    new_src3, n3 = re.subn(
        r'deemed_roll\s*=\s*weighted_rollup\(prev_run,\s*ignore_shares=True\)\s*if\s*prev_run\s*else\s*\{\}',
        r'deemed_roll = weighted_rollup(prev_run, shares_prev, ignore_shares=(not bool(shares_prev))) if prev_run else {}',
        new_src3,
        count=1
    )
    if n3 != 1:
        print("[ERROR] Could not patch deemed_roll line.")
        print("        No changes applied.")
        raise SystemExit(1)

    # Replace actual_roll line
    new_src3, n4 = re.subn(
        r'actual_roll\s*=\s*weighted_rollup\(run\)',
        r'actual_roll = weighted_rollup(run, shares_current)',
        new_src3,
        count=1
    )
    if n4 != 1:
        print("[ERROR] Could not patch actual_roll line.")
        print("        No changes applied.")
        raise SystemExit(1)

    # Also update the comment above deemed_roll so it matches new logic (optional but nice)
    new_src3 = re.sub(
        r'#\s*DEEMED:\s*use\s*previous\s*run\s*totals\s*WITHOUT\s*weighting\s*\(do\s*NOT\s*depend\s*on\s*current\s*route_share_pct\)\s*',
        r'# DEEMED: use previous run ACTUAL weighted with previous run shares (deemed = last actual)',
        new_src3,
        count=1
    )

    # Write back
    backup_file(TARGET)
    TARGET.write_text(new_src3, encoding="utf-8")
    print("[OK] Patched compute_build_for_run: deemed now uses previous-run weights; actual uses current-run weights.")
    print(f"[OK] Updated: {TARGET}")

if __name__ == "__main__":
    main()
