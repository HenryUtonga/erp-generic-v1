#!/bin/bash

FILE="/opt/workflow/django/er_pricing/views.py"

echo "Fixing weighted_rollup queryset..."

python3 << 'PY'
import re

path="/opt/workflow/django/er_pricing/views.py"

with open(path,"r") as f:
    text=f.read()

old_block = r'qs = RoutePricingResult\.objects\.filter\(run=run_obj,routepricinginput__run=run_obj,.*?iblc_llw_tpl",\n\s*\)'
new_block = '''
        active_rpi = RoutePricingInput.objects.filter(
            run=run_obj,
            is_active=True,
            route__active=True,
            fuel_id=OuterRef("fuel_id"),
            route_id=OuterRef("route_id"),
        )

        qs = (
            RoutePricingResult.objects
            .filter(run=run_obj, route__active=True)
            .annotate(_is_active_in_run=Exists(active_rpi))
            .filter(_is_active_in_run=True)
            .values(
                "fuel__code",
                "fuel_id",
                "route_id",
                "fob_tpl",
                "storage_loss_tpl",
                "handling_tpl",
                "clearing_handling_tpl",
                "rail_tpl",
                "rail_loss_tpl",
                "rail_storage_loss_tpl",
                "railage_bt_ll_tpl",
                "road_tpl",
                "broker_commission_tpl",
                "git_ins_tpl",
                "road_loss_tpl",
                "iblc_llw_tpl",
            )
        )
'''

text = re.sub(old_block,new_block,text,flags=re.S)

# ensure imports exist
if "OuterRef" not in text:
    text = text.replace(
        "from django.db import models",
        "from django.db import models\nfrom django.db.models import Exists, OuterRef"
    )

with open(path,"w") as f:
    f.write(text)

print("Patch applied.")
PY

echo "Restarting web container..."
cd /opt/workflow
sudo docker compose restart web

echo "Done."
