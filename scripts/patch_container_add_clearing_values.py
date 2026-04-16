#!/usr/bin/env python3
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path


TARGET = Path("/opt/workflow/django/er_pricing/views.py")


def backup_file(path: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = path.with_name(path.name + f".bak_{ts}")
    bak.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return bak


def main() -> int:
    if not TARGET.exists():
        print(f"[ERROR] Target not found: {TARGET}")
        return 1

    s = TARGET.read_text(encoding="utf-8")

    # We are fixing KeyError: 'clearing_handling_tpl' inside compute_build_for_run -> weighted_rollup
    # The bug: RoutePricingResult.objects.filter(...).values(...) does NOT include "clearing_handling_tpl"
    #
    # We'll locate the first occurrence of:
    #   qs = RoutePricingResult.objects.filter(run=run_obj).values(
    #      ...
    #   )
    # and ensure "clearing_handling_tpl" is present in that values(...) list.

    anchor = "qs = RoutePricingResult.objects.filter(run=run_obj).values("
    idx = s.find(anchor)
    if idx == -1:
        print("[ERROR] Could not find weighted_rollup values(...) anchor.")
        return 1

    # Find the closing paren of that values(...) call by searching forward for "\n        )"
    # (this matches your indentation level in views.py)
    close_pat = "\n        )"
    end_idx = s.find(close_pat, idx)
    if end_idx == -1:
        print("[ERROR] Could not find end of values(...) block (pattern '\\n        )').")
        return 1

    block = s[idx:end_idx + len(close_pat)]

    # If already present, do nothing.
    if '"clearing_handling_tpl"' in block or "'clearing_handling_tpl'" in block:
        print("[OK] clearing_handling_tpl already present in weighted_rollup values(...). No change.")
        return 0

    # Insert it near handling_tpl for readability.
    # Prefer inserting after "handling_tpl", otherwise after "road_tpl", otherwise before closing.
    inserted = False

    def try_insert(after_key: str) -> str | None:
        nonlocal inserted
        # match: "handling_tpl", (with any quotes) possibly with spaces
        pat = re.compile(rf'(\n\s*["\']{re.escape(after_key)}["\']\s*,)')
        m = pat.search(block)
        if not m:
            return None
        pos = m.end(1)
        ins = '\n            "clearing_handling_tpl",'
        new_block = block[:pos] + ins + block[pos:]
        inserted = True
        return new_block

    new_block = try_insert("handling_tpl")
    if new_block is None:
        new_block = try_insert("road_tpl")

    if new_block is None:
        # Fallback: insert just before the closing "\n        )"
        pos = new_block_pos = block.rfind(close_pat)
        if pos == -1:
            print("[ERROR] Unexpected: cannot find closing marker inside extracted block.")
            return 1
        ins = '\n            "clearing_handling_tpl",'
        new_block = block[:pos] + ins + block[pos:]
        inserted = True

    if not inserted:
        print("[ERROR] Failed to insert clearing_handling_tpl (unexpected).")
        return 1

    # Replace in full file
    s2 = s.replace(block, new_block, 1)

    bak = backup_file(TARGET)
    TARGET.write_text(s2, encoding="utf-8")

    print(f"[OK] Backup created: {bak}")
    print("[OK] Patched weighted_rollup values(...): added clearing_handling_tpl")
    print(f"[OK] Updated: {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
