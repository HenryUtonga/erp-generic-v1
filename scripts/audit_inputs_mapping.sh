#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

sudo docker compose exec -T web sh -lc 'python manage.py shell -c "
from er_pricing.models import (
    RoutePricingInput, RoutePricingResult, BuildUpUserInput, PriceBuildUpResult,
    FuelGlobalSettings, ERGlobalSettings
)

def has_field(model, field):
    return field in [f.name for f in model._meta.fields]

rows = [
  # ---- INPUTS (stored in RoutePricingInput) ----
  (\"Ex-Tank Margin\",                    \"NEGOTIATED\", \"RoutePricingInput\", \"ex_tank_margin_usd_mt\"),
  (\"Platt\\x27s (FOB Med)\",              \"GLOBAL\",     \"RoutePricingInput\", \"platts_fob_usd_mt\"),
  (\"X-change Rate (US$)\",               \"GLOBAL\",     \"RoutePricingInput\", \"usd_mwk_rate\"),
  (\"Finance factor\",                    \"GLOBAL\",     \"RoutePricingInput\", \"finance_factor\"),
  (\"Density\",                           \"GLOBAL\",     \"RoutePricingInput\", \"density\"),

  (\"Handling (US$/M3)\",                 \"NEGOTIATED\", \"RoutePricingInput\", \"handling_usd_m3\"),
  (\"RAIL US$ Tonne\",                    \"NEGOTIATED\", \"RoutePricingInput\", \"rail_usd_tonne\"),
  (\"Railage (Chil-Chpk) (tpl)\",         \"NEGOTIATED\", \"RoutePricingInput\", \"railage_chil_chpk_tpl\"),
  (\"Railage (BT-LL) (MK/tonne)\",        \"NEGOTIATED\", \"RoutePricingInput\", \"railage_bt_ll_mk_tonne\"),
  (\"Rail loss (%)\",                     \"NEGOTIATED\", \"RoutePricingInput\", \"rail_loss_pct\"),
  (\"Storage loss (%)\",                  \"NEGOTIATED\", \"RoutePricingInput\", \"storage_loss_pct\"),

  (\"Road (forex) US$/M3\",               \"NEGOTIATED\", \"RoutePricingInput\", \"road_forex_usd_m3\"),
  (\"Road (tpl)\",                        \"NEGOTIATED\", \"RoutePricingInput\", \"road_tpl\"),

  (\"Clearing / handling Charge (tpl)\",  \"NEGOTIATED\", \"RoutePricingInput\", \"clearing_handling_tpl\"),
  (\"ROAD loss (%)\",                     \"NEGOTIATED\", \"RoutePricingInput\", \"road_loss_pct\"),
  (\"DUTY (tpl)\",                        \"NEGOTIATED\", \"RoutePricingInput\", \"duty_tpl\"),
  (\"EXCISE DUTY (tpl)\",                 \"NEGOTIATED\", \"RoutePricingInput\", \"excise_duty_tpl\"),

  (\"ROUTE SHARE\",                       \"NEGOTIATED\", \"RoutePricingInput\", \"route_share_pct\"),
  (\"DEEMED IBLC LILONGWE\",              \"NEGOTIATED\", \"RoutePricingInput\", \"deemed_iblc_tpl\"),

  # ---- FORMULAS (stored in RoutePricingResult) ----
  (\"FOB (Port of Discharge)\",           \"FORMULA\",    \"RoutePricingResult\", \"fob_port_usd_mt\"),
  (\"FOB (tpl)\",                         \"FORMULA\",    \"RoutePricingResult\", \"fob_tpl\"),
  (\"Storage loss (tpl)\",                \"FORMULA\",    \"RoutePricingResult\", \"storage_loss_tpl\"),
  (\"Handling (tpl)\",                    \"FORMULA\",    \"RoutePricingResult\", \"handling_tpl\"),
  (\"RAIL (tpl)\",                        \"FORMULA\",    \"RoutePricingResult\", \"rail_tpl\"),
  (\"Railage (BT-LL) (tpl)\",             \"FORMULA\",    \"RoutePricingResult\", \"railage_bt_ll_tpl\"),
  (\"Rail loss (tpl)\",                   \"FORMULA\",    \"RoutePricingResult\", \"rail_loss_tpl\"),
  (\"BROKER COMMISSION (tpl)\",           \"FORMULA\",    \"RoutePricingResult\", \"broker_commission_tpl\"),
  (\"GIT Ins (tpl)\",                     \"FORMULA\",    \"RoutePricingResult\", \"git_ins_tpl\"),
  (\"Road loss (tpl)\",                   \"FORMULA\",    \"RoutePricingResult\", \"road_loss_tpl\"),
  (\"IBLC LILONGWE tpl\",                 \"FORMULA\",    \"RoutePricingResult\", \"iblc_llw_tpl\"),
  (\"PSF REVENUE tpl\",                   \"FORMULA\",    \"RoutePricingResult\", \"psf_revenue_tpl\"),

  # ---- OUTPUT (likely formula; leaving as CHECK) ----
  (\"Percentage Change\",                 \"CHECK\",      \"PriceBuildUpResult\", \"pct_change\"),
]

models = {
  \"RoutePricingInput\": RoutePricingInput,
  \"RoutePricingResult\": RoutePricingResult,
  \"BuildUpUserInput\": BuildUpUserInput,
  \"PriceBuildUpResult\": PriceBuildUpResult,
}

print(\"\\n=== INPUTS MAPPING AUDIT (field existence) ===\")
bad = 0
for label, kind, mname, field in rows:
    M = models.get(mname)
    ok = has_field(M, field) if M else False
    status = \"OK\" if ok else \"MISSING\"
    if not ok:
        bad += 1
    print(f\"{status:7} | {kind:10} | {mname}.{field:28} | {label}\")

print(\"\\n=== NOTES (how values are supposed to flow) ===\")
print(\"- Reload Defaults (globals snapshot) updates: RoutePricingInput.usd_mwk_rate, density, platts_fob_usd_mt and BuildUpUserInput.ac19-ac27\")
print(\"- Negotiated defaults apply only to negotiated fields when blank/0 and only where user_modified=False\")
print(\"- Formula fields are produced by engines into RoutePricingResult and rollups into PriceBuildUpResult\")

print(f\"\\nTOTAL MISSING FIELDS: {bad}\")
" 1>&2'
