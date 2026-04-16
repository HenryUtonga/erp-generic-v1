#!/usr/bin/env python3
"""
Patch views.py run_build() so RoutePricingResult stores road_tpl and clearing_handling_tpl.
This fixes the issue where "Build run" produces zeros for weighted rollups (because results had 0s).
"""

from __future__ import annotations

import os
import re
from datetime import datetime


VIEWS_PATH = "/opt/workflow/django/er_pricing/views.py"


def backup_file(path: str) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = f"{path}.bak_{ts}"
    with open(path, "rb") as fsrc, open(bak, "wb") as fdst:
        fdst.write(fsrc.read())
    return bak


def patch_upsert_dicts(text: str) -> tuple[str, int]:
    """
    Insert two fields into each upsert_result dict (PETROL/GASOIL/KEROSENE) if missing:
      - "road_tpl": _d(inp.road_tpl),
      - "clearing_handling_tpl": _d(inp.clearing_handling_tpl),

    We insert them just before "broker_commission_tpl": ... for consistency.
    """
    lines = text.splitlines(True)

    out = []
    patches = 0

    in_run_build = False
    in_branch = None  # "PETROL" / "GASOIL" / "KEROSENE" / None
    in_upsert_dict = False
    dict_buf = []
    dict_has_road = False
    dict_has_clearing = False

    # helpers
    def flush_dict_buf():
        nonlocal patches, dict_buf, dict_has_road, dict_has_clearing
        if not dict_buf:
            return

        # If both already present, emit as-is
        if dict_has_road and dict_has_clearing:
            out.extend(dict_buf)
            dict_buf = []
            dict_has_road = False
            dict_has_clearing = False
            return

        # Find insertion point (before broker_commission_tpl) within this dict buffer
        insert_idx = None
        indent = None
        for i, ln in enumerate(dict_buf):
            if '"broker_commission_tpl"' in ln:
                insert_idx = i
                indent = re.match(r"^(\s*)", ln).group(1)
                break

        # If we can't find broker_commission_tpl, just emit as-is (safer)
        if insert_idx is None or indent is None:
            out.extend(dict_buf)
            dict_buf = []
            dict_has_road = False
            dict_has_clearing = False
            return

        inserts = []
        if not dict_has_road:
            inserts.append(f'{indent}"road_tpl": _d(inp.road_tpl),\n')
        if not dict_has_clearing:
            inserts.append(f'{indent}"clearing_handling_tpl": _d(inp.clearing_handling_tpl),\n')

        new_buf = dict_buf[:insert_idx] + inserts + dict_buf[insert_idx:]
        out.extend(new_buf)
        patches += 1

        dict_buf = []
        dict_has_road = False
        dict_has_clearing = False

    # detect run_build block start/end loosely
    run_build_def_re = re.compile(r"^\s*def\s+run_build\s*\(")
    next_def_re = re.compile(r"^\s*def\s+\w+\s*\(")

    # detect branch markers
    branch_petrol_re = re.compile(r'^\s*if\s+code\s*==\s*"PETROL"\s*:\s*$')
    branch_gasoil_re = re.compile(r'^\s*elif\s+code\s*==\s*"GASOIL"\s*:\s*$')
    branch_kerosene_re = re.compile(r'^\s*elif\s+code\s*==\s*"KEROSENE"\s*:\s*$')

    # detect upsert_result dict start
    dict_start_re = re.compile(r"^\s*\{\s*$")

    # We only want to patch the dict passed to upsert_result(..., { ... })
    # We'll enter dict mode when we see a line containing "upsert_result(" and later a line "{"
    saw_upsert_call = False

    for idx, ln in enumerate(lines):
        if not in_run_build and run_build_def_re.search(ln):
            in_run_build = True
            out.append(ln)
            continue

        if in_run_build and next_def_re.search(ln) and not run_build_def_re.search(ln):
            # leaving run_build; flush if needed
            if in_upsert_dict:
                flush_dict_buf()
                in_upsert_dict = False
            in_run_build = False
            in_branch = None
            saw_upsert_call = False
            out.append(ln)
            continue

        if not in_run_build:
            out.append(ln)
            continue

        # inside run_build
        if branch_petrol_re.match(ln):
            in_branch = "PETROL"
            saw_upsert_call = False
            out.append(ln)
            continue
        if branch_gasoil_re.match(ln):
            in_branch = "GASOIL"
            saw_upsert_call = False
            out.append(ln)
            continue
        if branch_kerosene_re.match(ln):
            in_branch = "KEROSENE"
            saw_upsert_call = False
            out.append(ln)
            continue

        # Track upsert_result call
        if "upsert_result" in ln and "(" in ln:
            saw_upsert_call = True
            out.append(ln)
            continue

        # Dict capture start
        if saw_upsert_call and (not in_upsert_dict) and dict_start_re.match(ln):
            in_upsert_dict = True
            dict_buf = [ln]
            dict_has_road = False
            dict_has_clearing = False
            continue

        if in_upsert_dict:
            dict_buf.append(ln)
            if '"road_tpl"' in ln:
                dict_has_road = True
            if '"clearing_handling_tpl"' in ln:
                dict_has_clearing = True

            # detect dict end: a line starting with "}" possibly with comma
            if re.match(r"^\s*\}\s*,?\s*$", ln):
                # flush patched dict buf
                flush_dict_buf()
                in_upsert_dict = False
                # keep saw_upsert_call True until we pass out of this call; safest to reset now
                saw_upsert_call = False
            continue

        # default pass-through
        out.append(ln)

    # final flush if file ended mid-dict (shouldn't happen)
    if in_upsert_dict:
        flush_dict_buf()

    return ("".join(out), patches)


def main():
    if not os.path.exists(VIEWS_PATH):
        print(f"[ERROR] views.py not found at: {VIEWS_PATH}")
        raise SystemExit(1)

    with open(VIEWS_PATH, "r", encoding="utf-8") as f:
        original = f.read()

    updated, patches = patch_upsert_dicts(original)

    if patches == 0:
        print("[WARN] No changes applied (either already patched or pattern not found).")
        raise SystemExit(2)

    bak = backup_file(VIEWS_PATH)
    with open(VIEWS_PATH, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"[OK] Applied patches to upsert dict(s): {patches}")
    print(f"[OK] Backup created: {bak}")
    print(f"[OK] Updated: {VIEWS_PATH}")


if __name__ == "__main__":
    main()
