from pathlib import Path

ENGINE = Path("/app/er_pricing/engine_gasoil.py")

def die(msg: str):
    raise SystemExit(f"[ERROR] {msg}")

text = ENGINE.read_text(encoding="utf-8")

# --- Patch 1: AA18 storage loss should use Mbeya storage loss %
old_aa18 = "pct = _d(inp.storage_loss_pct)"
new_aa18 = "pct = _d(inp.storage_loss_mbeya_pct)"

if old_aa18 not in text:
    die(f"Expected AA18 line not found: {old_aa18}")
text = text.replace(old_aa18, new_aa18, 1)

# --- Patch 2: AA31 handling2 should use handling_other_usd_m3 (NOT road_forex_usd_m3)
old_aa31 = "usd_m3 = _d(inp.road_forex_usd_m3)"
new_aa31 = "usd_m3 = _d(inp.handling_other_usd_m3)"

if old_aa31 not in text:
    die(f"Expected AA31 line not found: {old_aa31}")
text = text.replace(old_aa31, new_aa31, 1)

ENGINE.write_text(text, encoding="utf-8")

print("[OK] Patched engine_gasoil.py")
print(" - AA18: storage_loss_pct -> storage_loss_mbeya_pct")
print(" - AA31: road_forex_usd_m3 -> handling_other_usd_m3")
