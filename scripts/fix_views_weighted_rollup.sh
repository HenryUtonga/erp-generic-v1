#!/bin/bash

FILE="/opt/workflow/django/er_pricing/views.py"

echo "Backing up views.py..."
cp $FILE ${FILE}.backup_$(date +%Y%m%d_%H%M%S)

echo "Removing broken queryset..."

sed -i '/routepricinginput__run=run_obj/,/iblc_llw_tpl"/d' $FILE

echo "Inserting corrected queryset..."

sed -i '/if not run_obj:/a\
\
        active_rpi = RoutePricingInput.objects.filter(\
            run=run_obj,\
            is_active=True,\
            route__active=True,\
            fuel_id=OuterRef("fuel_id"),\
            route_id=OuterRef("route_id"),\
        )\
\
        qs = (\
            RoutePricingResult.objects\
            .filter(run=run_obj, route__active=True)\
            .annotate(_is_active_in_run=Exists(active_rpi))\
            .filter(_is_active_in_run=True)\
            .values(\
                "fuel__code",\
                "fuel_id",\
                "route_id",\
                "fob_tpl",\
                "storage_loss_tpl",\
                "handling_tpl",\
                "clearing_handling_tpl",\
                "rail_tpl",\
                "rail_loss_tpl",\
                "rail_storage_loss_tpl",\
                "railage_bt_ll_tpl",\
                "road_tpl",\
                "broker_commission_tpl",\
                "git_ins_tpl",\
                "road_loss_tpl",\
                "iblc_llw_tpl",\
            )\
        )' $FILE

echo "Ensuring imports exist..."

grep -q "OuterRef" $FILE || sed -i '1i from django.db.models import Exists, OuterRef' $FILE

echo "Restarting container..."

cd /opt/workflow
sudo docker compose restart web

echo "Fix complete."

