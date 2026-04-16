#!/bin/bash
set -euo pipefail

echo "Patching /app/er_pricing/views.py ..."

sudo docker compose exec -T web bash -lc 'python - << "PY"
import re

path = \"/app/er_pricing/views.py\"
text = open(path, \"r\", encoding=\"utf-8\").read()

if \"routepricinginput__run\" not in text:
    print(\"No routepricinginput__run found; nothing to patch.\")
    raise SystemExit(0)

# 1) Ensure imports exist
if \"from django.db.models import Exists, OuterRef\" not in text:
    # try insert after the common models import
    if \"from django.db import models\" in text:
        text = text.replace(
            \"from django.db import models\",
            \"from django.db import models\\nfrom django.db.models import Exists, OuterRef\",
            1
        )
    else:
        # fallback: insert near top (after django imports)
        text = \"from django.db.models import Exists, OuterRef\\n\" + text

# 2) Replace the broken qs assignment block (lines 236-254 area)
pattern = re.compile(
    r\"\\n\\s*qs\\s*=\\s*RoutePricingResult\\.objects\\.filter\\(run=run_obj,routepricinginput__run=run_obj,.*?\\)\\s*\\n\",
    re.S
)

replacement = \"\\n        active_rpi = RoutePricingInput.objects.filter(\\n\" \
              \"            run=run_obj,\\n\" \
              \"            is_active=True,\\n\" \
              \"            route__active=True,\\n\" \
              \"            fuel_id=OuterRef(\\\"fuel_id\\\"),\\n\" \
              \"            route_id=OuterRef(\\\"route_id\\\"),\\n\" \
              \"        )\\n\\n\" \
              \"        qs = (\\n\" \
              \"            RoutePricingResult.objects\\n\" \
              \"            .filter(run=run_obj, route__active=True)\\n\" \
              \"            .annotate(_is_active_in_run=Exists(active_rpi))\\n\" \
              \"            .filter(_is_active_in_run=True)\\n\" \
              \"            .values(\\n\" \
              \"                \\\"fuel__code\\\",\\n\" \
              \"                \\\"fuel_id\\\",\\n\" \
              \"                \\\"route_id\\\",\\n\" \
              \"                \\\"fob_tpl\\\",\\n\" \
              \"                \\\"storage_loss_tpl\\\",\\n\" \
              \"                \\\"handling_tpl\\\",\\n\" \
              \"                \\\"clearing_handling_tpl\\\",\\n\" \
              \"                \\\"rail_tpl\\\",\\n\" \
              \"                \\\"rail_loss_tpl\\\",\\n\" \
              \"                \\\"rail_storage_loss_tpl\\\",\\n\" \
              \"                \\\"railage_bt_ll_tpl\\\",\\n\" \
              \"                \\\"road_tpl\\\",\\n\" \
              \"                \\\"broker_commission_tpl\\\",\\n\" \
              \"                \\\"git_ins_tpl\\\",\\n\" \
              \"                \\\"road_loss_tpl\\\",\\n\" \
              \"                \\\"iblc_llw_tpl\\\",\\n\" \
              \"            )\\n\" \
              \"        )\\n\"

new_text, n = pattern.subn(replacement, text, count=1)
if n != 1:
    print(\"FAILED: could not locate the queryset block to replace (matches=%s)\" % n)
    raise SystemExit(1)

open(path, \"w\", encoding=\"utf-8\").write(new_text)
print(\"Patch applied successfully.\")
PY'

echo "Restarting web..."
sudo docker compose restart web

echo "Done."
