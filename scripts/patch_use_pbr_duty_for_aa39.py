#!/usr/bin/env python3
"""
Patch: Stop using RoutePricingInput.duty_tpl / excise_duty_tpl inside AA39 (GIT/INS).
Instead, AA39 will pull duty/excise from PriceBuildUpResult (fuel-level calculated duty/excise).

Files patched inside container:
- /app/er_pricing/engine_petrol.py
- /app/er_pricing/engine_gasoil.py
- /app/er_pricing/engine_kerosene.py

NOTE:
This patch changes AA39 to *use PBR duty/excise if present*. If PBR isn't available at that moment,
it falls back to ZERO. If your build sequence computes route engines before PBR exists, we will
add a follow-up change to do a second-pass rebuild so AA39 reflects PBR (no negotiated terms).
"""

import re
import sys
import subprocess
from datetime import datetime

WEB = ["sudo", "docker", "compose", "exec", "-T", "web"]
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

FILES = {
    "petrol":   "/app/er_pricing/engine_petrol.py",
    "gasoil":   "/app/er_pricing/engine_gasoil.py",
    "kerosene": "/app/er_pricing/engine_kerosene.py",
}

HELPER_SNIPPET = r'''
def _aa39_duty_excise_from_pbr(inp, fuel_code: str):
    """
    Returns (duty_tpl, excise_duty_tpl) from PriceBuildUpResult for this input's run+fuel.
    Falls back to (ZERO, ZERO) if unavailable.
    """
    try:
        run = getattr(inp, "run", None)
        if not run:
            return ZERO, ZERO
        # Lazy import to avoid circular imports at module load time
        from er_pricing.models import PriceBuildUpResult
        pbr = PriceBuildUpResult.objects.filter(run=run, fuel__code=fuel_code).first()
        if not pbr:
            return ZERO, ZERO
        return _d(getattr(pbr, "duty_tpl", None)), _d(getattr(pbr, "excise_duty_tpl", None))
    except Exception:
        return ZERO, ZERO
'''.lstrip("\n")


def sh(cmd, check=True, capture=True, text=True):
    return subprocess.run(cmd, check=check, capture_output=capture, text=text)


def read_file(path: str) -> str:
    r = sh(WEB + ["bash", "-lc", f"cat {path}"])
    return r.stdout


def write_file(path: str, content: str):
    # Write via python inside container to avoid heredoc/quoting issues
    py = (
        "python - <<'PY'\n"
        "from pathlib import Path\n"
        "p = Path(r'''%s''')\n"
        "p.write_text(r'''%s''')\n"
        "print('WROTE', p)\n"
        "PY\n"
    ) % (path, content.replace("'''", r"\'\'\'"))
    sh(WEB + ["bash", "-lc", py], check=True)


def backup_file(path: str):
    sh(WEB + ["bash", "-lc", f"cp -a {path} {path}.bak_{TS}"], check=True)


def ensure_helper(content: str) -> str:
    if "_aa39_duty_excise_from_pbr" in content:
        return content

    # Insert helper after ZERO definition (common pattern), else after the first _d() helper.
    m = re.search(r"^ZERO\s*=\s*Decimal\([^)]+\)\s*$", content, flags=re.M)
    if m:
        insert_at = m.end()
        return content[:insert_at] + "\n\n" + HELPER_SNIPPET + "\n" + content[insert_at:]

    m = re.search(r"^def\s+_d\(", content, flags=re.M)
    if m:
        # insert helper after _d() function block (best-effort: after next blank line following _d)
        after = content.find("\n\n", m.start())
        if after != -1:
            after = content.find("\n\n", after + 2)
        if after != -1:
            return content[:after] + "\n" + HELPER_SNIPPET + "\n" + content[after:]

    # Fallback: prepend near top (after imports)
    m = re.search(r"(\n\n)", content)
    if m:
        return content[:m.end()] + HELPER_SNIPPET + "\n" + content[m.end():]

    return HELPER_SNIPPET + "\n" + content


def patch_petrol(content: str) -> str:
    content = ensure_helper(content)

    # Replace base_014 line inside petrol_AA39_git_ins_tpl
    content, n = re.subn(
        r"^\s*base_014\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    duty, excise = _aa39_duty_excise_from_pbr(inp, \"PETROL\")\n"
        "    base_014 = duty + excise  # AA41 + AA42 (from PriceBuildUpResult; NOT negotiated terms)",
        content,
        flags=re.M,
    )
    if n == 0:
        raise RuntimeError("Petrol: did not find expected base_014 line to replace.")

    return content


def patch_gasoil(content: str) -> str:
    content = ensure_helper(content)

    content, n = re.subn(
        r"^\s*base_014\s*=\s*_d\(inp\.duty_tpl\)\s*\+\s*_d\(inp\.excise_duty_tpl\)\s*#\s*AA41\s*\+\s*AA42\s*$",
        "    duty, excise = _aa39_duty_excise_from_pbr(inp, \"GASOIL\")\n"
        "    base_014 = duty + excise  # AA41 + AA42 (from PriceBuildUpResult; NOT negotiated terms)",
        content,
        flags=re.M,
    )
    if n == 0:
        raise RuntimeError("Gasoil: did not find expected base_014 line to replace.")

    return content


def patch_kerosene(content: str) -> str:
    content = ensure_helper(content)

    content, n = re.subn(
        r"^\s*part2\s*=\s*\(inp\.duty_tpl\s*or\s*ZERO\)\s*\+\s*\(inp\.excise_duty_tpl\s*or\s*ZERO\)\s*$",
        "    duty, excise = _aa39_duty_excise_from_pbr(inp, \"KEROSENE\")\n"
        "    part2 = duty + excise  # AA41 + AA42 (from PriceBuildUpResult; NOT negotiated terms)",
        content,
        flags=re.M,
    )
    if n == 0:
        raise RuntimeError("Kerosene: did not find expected part2 line to replace.")

    return content


def main():
    patches = {
        "petrol": patch_petrol,
        "gasoil": patch_gasoil,
        "kerosene": patch_kerosene,
    }

    for key, path in FILES.items():
        print(f"\n== PATCHING {key}: {path}")
        original = read_file(path)
        backup_file(path)

        updated = patches[key](original)

        if updated == original:
            print("  (no changes?)")
        else:
            write_file(path, updated)
            print("  OK: updated + backup created:", f"{path}.bak_{TS}")

    print("\nDONE.")
    print("Next: restart web container or reload code, then we will verify build order (2-pass if needed).")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", e)
        sys.exit(1)
