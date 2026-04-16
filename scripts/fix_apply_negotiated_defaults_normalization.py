from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    \"""
    Restore negotiated defaults into RoutePricingInput.

    Sources:
      - NegotiationSet (latest active or latest by valid_from)
      - RouteNegotiatedValue
    Only fills blank/zero fields where user_modified=False.
    \"""
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from", "-created_at").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from", "-created_at").first()
    if ns is None:
        return 0

    # Build map: {route_id: {key: value}}
    vals = {}
    q = RouteNegotiatedValue.objects.filter(
        negotiation_set=ns,
        route__fuel=fuel
    ).values("route_id", "key", "value")

    for v in q:
        rid = int(v["route_id"])
        vals.setdefault(rid, {})[v["key"]] = v["value"]

    KEYMAP = {
    "ex_tank_margin_usd_mt": "ex_tank_margin_usd_mt",
    "storage_loss_pct": "storage_loss_pct",
    "storage_loss_mbeya_pct": "storage_loss_mbeya_pct",
    "handling_usd_m3": "handling_usd_m3",
    "handling_other_usd_m3": "handling_other_usd_m3",
    "rail_usd_tonne": "rail_usd_tonne",
    "railage_chil_chpk_tpl": "railage_chil_chpk_tpl",
    "railage_bt_ll_mk_tonne": "railage_bt_ll_mk_tonne",
    "road_forex_usd_m3": "road_forex_usd_m3",
    "road_tpl": "road_tpl",
    "clearing_handling_tpl": "clearing_handling_tpl",
    "rail_loss_pct": "rail_loss_pct",
    "road_loss_pct": "road_loss_pct",
    "git_pct_main": "git_pct_main",
    "git_pct_tax": "git_pct_tax",
    "route_share_pct": "route_share_pct",
    "deemed_iblc_tpl": "deemed_iblc_tpl",
}

    qs = RoutePricingInput.objects.filter(
        run=run,
        fuel=fuel,
    )

    updated = 0

    for row in qs:
        route_map = vals.get(row.route_id, {})
        if not route_map:
            continue

        dirty = []

        for key, field in KEYMAP.items():
            if not hasattr(row, field):
                continue

            # Only touch fields that exist in negotiated map for this route
            if key not in route_map:
                continue

            new_val = route_map[key]
            cur_val = getattr(row, field, None)

            # Avoid unnecessary writes
            if cur_val != new_val:
                setattr(row, field, new_val)
                dirty.append(field)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated
"""

new = """def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    \"""
    Restore negotiated defaults into RoutePricingInput.

    Canonical source of truth = MACHINE KEYS only.
    If a machine key is missing/zero, we may recover from a legacy label key,
    then immediately write that recovered value back into the machine key.
    \"""
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from", "-created_at").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from", "-created_at").first()
    if ns is None:
        return 0

    KEYMAP = {
        "ex_tank_margin_usd_mt": "ex_tank_margin_usd_mt",
        "storage_loss_pct": "storage_loss_pct",
        "storage_loss_mbeya_pct": "storage_loss_mbeya_pct",
        "handling_usd_m3": "handling_usd_m3",
        "handling_other_usd_m3": "handling_other_usd_m3",
        "rail_usd_tonne": "rail_usd_tonne",
        "railage_chil_chpk_tpl": "railage_chil_chpk_tpl",
        "railage_bt_ll_mk_tonne": "railage_bt_ll_mk_tonne",
        "road_forex_usd_m3": "road_forex_usd_m3",
        "road_tpl": "road_tpl",
        "clearing_handling_tpl": "clearing_handling_tpl",
        "rail_loss_pct": "rail_loss_pct",
        "road_loss_pct": "road_loss_pct",
        "git_pct_main": "git_pct_main",
        "git_pct_tax": "git_pct_tax",
        "route_share_pct": "route_share_pct",
        "deemed_iblc_tpl": "deemed_iblc_tpl",
    }

    LEGACY_LABEL_MAP = {
        "ex_tank_margin_usd_mt": "Ex-Tank Margin",
        "storage_loss_mbeya_pct": "Storage loss (%)",
        "storage_loss_pct": "Storage loss (%)",
        "handling_usd_m3": "Handling (US/M3)",
        "rail_usd_tonne": "RAIL US$ Tonne",
        "railage_chil_chpk_tpl": "Railage (Chil-Chpk) (tpl)",
        "railage_bt_ll_mk_tonne": "Railage (BT-LL) (MK/tonne)",
        "road_forex_usd_m3": "Road (forex)",
        "road_tpl": "Road (tpl)",
        "clearing_handling_tpl": "Clearing Charge(tpl)",
        "rail_loss_pct": "Rail loss (%)",
        "road_loss_pct": "ROAD loss (%) *",
        "git_pct_main": "GIT Ins(tpl) %age 1",
        "git_pct_tax": "GIT Ins(tpl) %age 2",
        "route_share_pct": "ROUTE SHARE",
        "deemed_iblc_tpl": "DEEMED IBLC LILONGWE",
    }

    raw_rows = list(
        RouteNegotiatedValue.objects.filter(
            negotiation_set=ns,
            route__fuel=fuel,
        ).order_by("route_id", "id")
    )

    vals = {}
    for obj in raw_rows:
        rid = int(obj.route_id)
        vals.setdefault(rid, {})
        vals[rid].setdefault(obj.key, []).append(obj)

    def _non_zero_decimal(value):
        try:
            return Decimal(str(value or 0)) != Decimal("0")
        except Exception:
            return False

    qs = RoutePricingInput.objects.filter(run=run, fuel=fuel)
    updated = 0

    for row in qs:
        route_map = vals.get(row.route_id, {})
        if not route_map:
            continue

        dirty = []

        for key, field in KEYMAP.items():
            if not hasattr(row, field):
                continue

            machine_rows = route_map.get(key, [])
            machine_non_zero = [x for x in machine_rows if _non_zero_decimal(x.value)]
            chosen = machine_non_zero[-1] if machine_non_zero else (machine_rows[-1] if machine_rows else None)

            if chosen is None or not _non_zero_decimal(chosen.value):
                legacy_key = LEGACY_LABEL_MAP.get(key)
                legacy_rows = route_map.get(legacy_key, []) if legacy_key else []
                legacy_non_zero = [x for x in legacy_rows if _non_zero_decimal(x.value)]
                legacy = legacy_non_zero[-1] if legacy_non_zero else None

                if legacy is not None:
                    chosen, _ = RouteNegotiatedValue.objects.update_or_create(
                        negotiation_set=ns,
                        route_id=row.route_id,
                        key=key,
                        defaults={"value": legacy.value},
                    )
                    route_map.setdefault(key, [])
                    if chosen not in route_map[key]:
                        route_map[key].append(chosen)

            if chosen is None:
                continue

            new_val = chosen.value
            cur_val = getattr(row, field, None)

            if cur_val != new_val:
                setattr(row, field, new_val)
                dirty.append(field)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated
"""

if old not in text:
    raise SystemExit("Target apply_negotiated_defaults block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)

print("Patched:", path)

