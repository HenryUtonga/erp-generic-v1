#!/usr/bin/env python3
"""
Make AA39 (GIT/INS tpl) coefficients configurable per RoutePricingInput:

Repurpose:
- RoutePricingInput.duty_tpl        => GIT Ins %age 1 (e.g. 0.35 means 0.35%)
- RoutePricingInput.excise_duty_tpl => GIT Ins %age 2 (e.g. 0.14 means 0.14%)

Keep Excel structure:
AA39 = pct1*(base_035) + pct2*(S41+S42)

Where:
- pct1 = duty_tpl / 100
- pct2 = excise_duty_tpl / 100
- (S41+S42) base is read from existing model fields:
    RoutePricingInput.aa41_tpl + RoutePricingInput.aa42_tpl
  (These fields already exist in your model.)

This allows negotiated terms to disable GIT/INS per route/supplier by setting both pct fields to 0.
"""

import re
import sys
import subprocess
from datetime import datetime

WEB = ["sudo", "docker", "compose", "exec", "-T", "web"]
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

TARGETS = [
    ("/app/er_pricing/engine_petrol.py",   "petrol"),
    ("/app/er_pricing/engine_gasoil.py",   "gasoil"),
    ("/app/er_pricing/engine_kerosene.py", "kerosene"),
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
    ) % (path, content.replace("'''", r"\'\'\'"))
    sh(WEB + ["bash", "-lc", py], check=True)

def backup(path: str):
    sh(WEB + ["bash", "-lc", f"cp -a {path} {path}.bak_{TS}"], check=True)

def remove_old_pbr_helper(content: str) -> str:
    # Remove helper we previously injected (best-effort)
    content = re.sub(
        r"\n?def _aa39_duty_excise_from_pbr\(.*?\n(?=\n\w|\n#|\n@|\Z)",
        "\n",
        content,
        flags=re.S
    )
    return content

def patch_petrol(content: str) -> str:
    content = remove_old_pbr_helper(content)

    # Replace base_014 assignment inside petrol_AA39_git_ins_tpl
    # Old: base_014 = (inp.duty_tpl or ZERO) + (inp.excise_duty_tpl or ZERO)
    content, n = re.subn(
        r"^\s*base_014\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1 (0.35 => 0.35%)\n"
        "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2 (0.14 => 0.14%)\n"
        "    base_014 = (inp.aa41_tpl or ZERO) + (inp.aa42_tpl or ZERO)  # S41 + S42 base\n",
        content,
        flags=re.M
    )

    # If not found, maybe it was replaced previously; search for our inserted duty/excise-from-pbr block
    if n == 0:
        content, n = re.subn(
            r"^\s*duty,\s*excise\s*=.*\n\s*base_014\s*=.*$",
            "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')\n"
            "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')\n"
            "    base_014 = (inp.aa41_tpl or ZERO) + (inp.aa42_tpl or ZERO)\n",
            content,
            flags=re.M
        )
    if n == 0:
        raise RuntimeError("Petrol: could not patch base_014 block in AA39.")

    # Replace return constants
    content, n2 = re.subn(
        r"return\s*\(Decimal\(\"0\.0035\"\)\s*\*\s*base_035\)\s*\+\s*\(Decimal\(\"0\.0014\"\)\s*\*\s*base_014\)",
        "return (pct1 * base_035) + (pct2 * base_014)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Petrol: could not patch return expression in AA39.")
    return content

def patch_gasoil(content: str) -> str:
    content = remove_old_pbr_helper(content)

    content, n = re.subn(
        r"^\s*base_014\s*=\s*_d\(inp\.duty_tpl\)\s*\+\s*_d\(inp\.excise_duty_tpl\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    pct1 = (_d(inp.duty_tpl) or ZERO) / Decimal('100')        # GIT Ins %age 1\n"
        "    pct2 = (_d(inp.excise_duty_tpl) or ZERO) / Decimal('100') # GIT Ins %age 2\n"
        "    base_014 = (_d(inp.aa41_tpl) or ZERO) + (_d(inp.aa42_tpl) or ZERO)  # S41 + S42 base\n",
        content,
        flags=re.M
    )
    if n == 0:
        content, n = re.subn(
            r"^\s*duty,\s*excise\s*=.*\n\s*base_014\s*=.*$",
            "    pct1 = (_d(inp.duty_tpl) or ZERO) / Decimal('100')\n"
            "    pct2 = (_d(inp.excise_duty_tpl) or ZERO) / Decimal('100')\n"
            "    base_014 = (_d(inp.aa41_tpl) or ZERO) + (_d(inp.aa42_tpl) or ZERO)\n",
            content,
            flags=re.M
        )
    if n == 0:
        raise RuntimeError("Gasoil: could not patch base_014 block in AA39.")

    content, n2 = re.subn(
        r"return\s*\(Decimal\(\"0\.0035\"\)\s*\*\s*base_035\)\s*\+\s*\(Decimal\(\"0\.0014\"\)\s*\*\s*base_014\)",
        "return (pct1 * base_035) + (pct2 * base_014)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Gasoil: could not patch return expression in AA39.")
    return content

def patch_kerosene(content: str) -> str:
    content = remove_old_pbr_helper(content)

    # Replace part2 line in kerosene_AA39_git_ins_tpl
    content, n = re.subn(
        r"^\s*part2\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*$",
        "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')          # GIT Ins %age 1\n"
        "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')   # GIT Ins %age 2\n"
        "    part2 = (inp.aa41_tpl or ZERO) + (inp.aa42_tpl or ZERO)  # S41 + S42 base\n",
        content,
        flags=re.M
    )
    if n == 0:
        content, n = re.subn(
            r"^\s*duty,\s*excise\s*=.*\n\s*part2\s*=.*$",
            "    pct1 = (inp.duty_tpl or ZERO) / Decimal('100')\n"
            "    pct2 = (inp.excise_duty_tpl or ZERO) / Decimal('100')\n"
            "    part2 = (inp.aa41_tpl or ZERO) + (inp.aa42_tpl or ZERO)\n",
            content,
            flags=re.M
        )
    if n == 0:
        raise RuntimeError("Kerosene: could not patch part2 block in AA39.")

    content, n2 = re.subn(
        r"return\s*Decimal\(\"0\.0035\"\)\s*\*\s*part1_base\s*\+\s*Decimal\(\"0\.0014\"\)\s*\*\s*part2",
        "return (pct1 * part1_base) + (pct2 * part2)",
        content
    )
    if n2 == 0:
        raise RuntimeError("Kerosene: could not patch return expression in AA39.")
    return content

def main():
    for path, kind in TARGETS:
        print(f"\n== PATCH {kind}: {path}")
        s = read_file(path)
        backup(path)
        if kind == "petrol":
            s2 = patch_petrol(s)
        elif kind == "gasoil":
            s2 = patch_gasoil(s)
        else:
            s2 = patch_kerosene(s)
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
