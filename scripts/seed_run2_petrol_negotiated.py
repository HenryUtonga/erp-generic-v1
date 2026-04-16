from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 2
FUEL_CODE = "PETROL"

# Map Excel column -> values from your screenshot
# NOTE: put Decimal("...") values as strings exactly.
DATA = {
    # S..Z (DAR / Oilcom / Camel / Unknown)
    "S":  {"ex_tank_margin_usd_mt":"371.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0",      "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"20.90", "deemed_iblc_tpl":"98390.4008"},
    "T":  {"ex_tank_margin_usd_mt":"237.86",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"15156.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"3.00",  "deemed_iblc_tpl":"98390.4008"},
    "U":  {"ex_tank_margin_usd_mt":"240.84",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"15156.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"2.06",  "deemed_iblc_tpl":"98390.4008"},
    "V":  {"ex_tank_margin_usd_mt":"308.56",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"15156.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0",     "deemed_iblc_tpl":"98390.4008"},
    "W":  {"ex_tank_margin_usd_mt":"237.86",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"16829.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"7.05",  "deemed_iblc_tpl":"98390.4008"},
    "X":  {"ex_tank_margin_usd_mt":"240.84",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"16829.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"7.79",  "deemed_iblc_tpl":"98390.4008"},
    "Y":  {"ex_tank_margin_usd_mt":"308.56",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"16829.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0",     "deemed_iblc_tpl":"98390.4008"},
    "Z":  {"ex_tank_margin_usd_mt":"373.99",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"10731.0000","rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0",     "deemed_iblc_tpl":"98390.4008"},

    # AA..AL (LakeOil/Camel/Augusta/Totsa/Alfa etc.)
    "AA": {"ex_tank_margin_usd_mt":"339.99",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0",      "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"4.30", "deemed_iblc_tpl":"98390.4008"},
    "AB": {"ex_tank_margin_usd_mt":"338.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0",      "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"10.00","deemed_iblc_tpl":"98390.4008"},
    "AC": {"ex_tank_margin_usd_mt":"411.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0",      "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"17.50","deemed_iblc_tpl":"98390.4008"},

    # Augusta NAC-BT all rail (from your screenshot: RAIL US$ Tonne 76.5, Rail loss 1.0)
    "AD": {"ex_tank_margin_usd_mt":"229.05",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0", "rail_usd_tonne":"76.5000", "rail_loss_pct":"1.0000", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0.54","deemed_iblc_tpl":"98390.4008"},

    # Augusta NAC-BT road (road_tpl 10242)
    "AE": {"ex_tank_margin_usd_mt":"229.05",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"10242.0000", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},

    # Totsa / BEIRA-BT all road (road_tpl 9726)
    "AF": {"ex_tank_margin_usd_mt":"145.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"9726.0000", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"9.00", "deemed_iblc_tpl":"98390.4008"},

    # LakeOil BEI-BT NOCMA (from screenshot road_tpl 0, but clearing applies)
    "AG": {"ex_tank_margin_usd_mt":"354.88",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},

    # Alfa BEI-Bt all road (road_tpl 9726)
    "AH": {"ex_tank_margin_usd_mt":"120.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"9726.0000", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},

    # Totsa BEI-LLW all road (road_tpl 12668.4200)
    "AI": {"ex_tank_margin_usd_mt":"145.00",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"12668.4200", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"4.56", "deemed_iblc_tpl":"98390.4008"},

    # LakeOil BEI-LLW NOCMA (road_tpl 0)
    "AJ": {"ex_tank_margin_usd_mt":"297.70",  "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},

    # Remaining LakeOil columns on screenshot
    "AK": {"ex_tank_margin_usd_mt":"0", "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},
    "AL": {"ex_tank_margin_usd_mt":"0", "usd_mwk_rate":"1036.2494", "density":"0.7400",
           "road_tpl":"0", "rail_usd_tonne":"0", "rail_loss_pct":"0", "road_loss_pct":"0.5000",
           "clearing_handling_tpl":"18.7543", "duty_tpl":"4466.6800", "excise_duty_tpl":"4913.3400",
           "route_share_pct":"0", "deemed_iblc_tpl":"98390.4008"},
}

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

updated = 0
missing = []
for col, vals in DATA.items():
    rpi = (
        RoutePricingInput.objects
        .filter(run=run, fuel=fuel, route__excel_column=col)
        .select_related("route")
        .first()
    )
    if not rpi:
        missing.append(col)
        continue

    # only update active ones
    if not rpi.is_active:
        continue

    for field, v in vals.items():
        setattr(rpi, field, Decimal(v))
    rpi.save()
    updated += 1

print(f"Updated {updated} PETROL RoutePricingInput rows for Run {RUN_ID}.")
if missing:
    print("Missing columns in DB:", missing)
