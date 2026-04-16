for rpi in qs:
    col = (rpi.route.excel_column or "").strip()
    j = json_by_col.get(col)
    if not j:
        continue

    new_val = (
        Decimal(str(j["deemed_fob_tpl"])) +
        Decimal(str(j["deemed_storage_loss_tpl"])) +
        Decimal(str(j["deemed_handling_tpl"])) +
        Decimal(str(j["deemed_railage_tpl"])) +
        Decimal(str(j["deemed_road_freight_tpl"])) +
        Decimal(str(j["deemed_clearing_handling_tpl"])) +
        Decimal(str(j["deemed_brokers_commission_tpl"])) +
        Decimal(str(j["deemed_git_insurance_tpl"]))
    )

    rpr = RoutePricingResult.objects.filter(run=run, fuel=fuel, route=rpi.route).first()
    current = None if not rpr else rpr.iblc_llw_tpl

    print(
        "ROUTE_ID=", rpi.route.id,
        "| COL=", col,
        "| ROUTE=", rpi.route.route_name,
        "| CURRENT=", current,
        "| NEW=", new_val
    )
