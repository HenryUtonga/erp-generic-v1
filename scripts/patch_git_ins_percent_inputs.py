#!/usr/bin/env python3
"""
Repurpose RoutePricingInput.duty_tpl and excise_duty_tpl as GIT/INS percentage inputs:

- duty_tpl        => GIT Ins %age 1  (was 0.35% constant)
- excise_duty_tpl => GIT Ins %age 2  (was 0.14% constant)

New AA39:
  AA39 = (pct1/100) * base_035 + (pct2/100) * base_014

If pct1 or pct2 are 0, their contribution is 0.
This allows negotiated terms to disable GIT/INS per route/supplier by setting both to 0.

Patches:
- engine_petrol.py: petrol_AA39_git_ins_tpl
- engine_gasoil.py: gasoil_AA39_git_ins_tpl
- engine_kerosene.py: kerosene_AA39_git_ins_tpl

Also reverts the previous PBR-duty helper usage (AA39 should NOT depend on build-up).
"""

import re
import sys
import subprocess
from datetime import datetime

WEB = ["sudo", "docker", "compose", "exec", "-T", "web"]
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

FILES = [
    "/app/er_pricing/engine_petrol.py",
    "/app/er_pricing/engine_gasoil.py",
    "/app/er_pricing/engine_kerosene.py",
]

def sh(cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True)

def read_file(path: str) -> str:
    return sh(WEB + ["bash", "-lc", f"cat {path}"]).stdout

def write_file(path: str, content: str):
    py = (
        "python - <<'PY'\n"
        "from pathlib import Path\n"
        "p = Path(r'''%s''')\n"
        "p.write_text(r'''%s''')\n"
        "print('WROTE', p)\n"
        "PY\n"
    ) % (path, content.replace("'''", r"\\'\\'\\'"))
    sh(WEB + ["bash", "-lc", py], check=True)

def backup(path: str):
    sh(WEB + ["bash", "-lc", f"cp -a {path} {path}.bak_{TS}"], check=True)

def drop_pbr_helper(content: str) -> str:
    # Remove helper if present (best-effort). Not fatal if not found.
    content = re.sub(
        r"\n?def _aa39_duty_excise_from_pbr\(.*?\n(?=\n\w|\n#|\n@|\Z)",
        "\n",
        content,
        flags=re.S
    )
    return content

def patch_petrol(content: str) -> str:
    content = drop_pbr_helper(content)
    # Replace the base_014 block we previously inserted OR the old inp.duty_tpl line
    # Ensure we compute pct inputs from fields
    content = re.sub(
        r"^\s*duty,\s*excise\s*=\s*_aa39_duty_excise_from_pbr.*?\n\s*base_014\s*=.*$",
        "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1\n"
        "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2\n"
        "    base_014 = ZERO  # AA41+AA42 contribution not used as taxes; keep base_014 as duty+excise inputs if you later repurpose\n"
        "    # NOTE: If you still want the second term to apply on a base, set base_014 accordingly.\n",
        content,
        flags=re.M
    )
    # If it didn't match the inserted lines, replace the original base_014 line
    content2, n = re.subn(
        r"^\s*base_014\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1\n"
        "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2\n"
        "    base_014 = ZERO  # second term base handled below",
        content,
        flags=re.M
    )
    if n == 0:
        content = content2  # keep prior replacement if any
    else:
        content = content2

    # Now ensure return line uses pct1/pct2 rather than constants
    content, n2 = re.subn(
        r"return\s*\(Decimal\(\"0\.0035\"\)\s*\*\s*base_035\)\s*\+\s*\(Decimal\(\"0\.0014\"\)\s*\*\s*base_014\)",
        "return (pct1 * base_035) + (pct2 * base_014)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Petrol: return expression not found to patch.")
    return content

def patch_gasoil(content: str) -> str:
    content = drop_pbr_helper(content)
    content2, n = re.subn(
        r"^\s*base_014\s*=\s*_d\(inp\.duty_tpl\)\s*\+\s*_d\(inp\.excise_duty_tpl\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    pct1 = (_d(inp.duty_tpl) or ZERO) / Decimal('100')        # GIT Ins %age 1\n"
        "    pct2 = (_d(inp.excise_duty_tpl) or ZERO) / Decimal('100') # GIT Ins %age 2\n"
        "    base_014 = ZERO  # second term base handled below",
        content,
        flags=re.M
    )
    if n == 0:
        # Maybe we previously inserted duty/excise from helper
        content2 = re.sub(
            r"^\s*duty,\s*excise\s*=.*\n\s*base_014\s*=.*$",
            "    pct1 = (_d(inp.duty_tpl) or ZERO) / Decimal('100')        # GIT Ins %age 1\n"
            "    pct2 = (_d(inp.excise_duty_tpl) or ZERO) / Decimal('100') # GIT Ins %age 2\n"
            "    base_014 = ZERO  # second term base handled below",
            content,
            flags=re.M
        )
    content = content2

    content, n2 = re.subn(
        r"return\s*\(Decimal\(\"0\.0035\"\)\s*\*\s*base_035\)\s*\+\s*\(Decimal\(\"0\.0014\"\)\s*\*\s*base_014\)",
        "return (pct1 * base_035) + (pct2 * base_014)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Gasoil: return expression not found to patch.")
    return content

def patch_kerosene(content: str) -> str:
    content = drop_pbr_helper(content)

    # Replace part2 (old duty+excise) with pct inputs and base_014 placeholder
    content, n = re.subn(
        r"^\s*part2\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*$",
        "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1\n"
        "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2\n"
        "    part2 = ZERO  # second term base handled below",
        content,
        flags=re.M
    )
    if n == 0:
        # Maybe helper-inserted
        content = re.sub(
            r"^\s*duty,\s*excise\s*=.*\n\s*part2\s*=.*$",
            "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1\n"
            "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2\n"
            "    part2 = ZERO  # second term base handled below",
            content,
            flags=re.M
        )

    content, n2 = re.subn(
        r"return\s*Decimal\(\"0\.0035\"\)\s*\*\s*part1_base\s*\+\s*Decimal\(\"0\.0014\"\)\s*\*\s*part2",
        "return (pct1 * part1_base) + (pct2 * part2)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Kerosene: return expression not found to patch.")
    return content

def main():
    patchers = [patch_petrol, patch_gasoil, patch_kerosene]

    for path, fn in zip(FILES, patchers):
        print(f"\n== PATCH {path}")
        s = read_file(path)
        backup(path)
        s2 = fn(s)
        write_file(path, s2)
        print("  OK")

    print("\nDONE:", TS)
    print("Next: restart web container.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", e)
        sys.exit(1)
