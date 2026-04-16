#!/usr/bin/env python3
"""
Debug runner for ER Pricing build (run_build) WITHOUT modifying views.py.

Usage (inside container):
  python /app/debug_run_build.py 2
or from host via docker exec (we'll do this in Step 4).

What it does:
- Loads Django
- Reproduces run_build logic
- Prints EXACT failing fuel/route and full traceback
"""

import os
import sys
import traceback
from decimal import Decimal

RUN_ID_DEFAULT = 2


def _d(x):
    if x is None:
        return Decimal("0")
    try:
        return Decimal(str(x))
    except Exception:
        return Decimal("0")


def main():
    run_id = RUN_ID_DEFAULT
    if len(sys.argv) >= 2:
        try:
            run_id = int(sys.argv[1])
        except Exception:
            print("Invalid run_id argument. Must be an integer.")
            return 2

    # Django bootstrap
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django  # noqa

    django.setup()

    # Imports after setup
    from er_pricing.models import (  # noqa
        PricingRun,
        FuelProduct,
        Route,
        RoutePricingInput,
        RoutePricingResult,
        BuildUpUserInput,
        PriceBuildUpResult,
    )
    from er_pricing.views import seed_route_inputs_for_run, copy_deemed_iblc_from_previous_run  # noqa

    # Engines
    from er_pricing.engine_petrol import (  # noqa
        petrol_AA16_fob_tpl,
        petrol_AA18_storage_loss_tpl,
        petrol_AA20_handling_tpl,
        petrol_AA22_rail_tpl,
        petrol_AA25_railage_bt_ll_tpl,
        petrol_AA27_rail_loss_tpl,
        petrol_AA38_broker_commission_tpl,
        petrol_AA39_git_ins_tpl,
        petrol_AA43_road_loss_tpl_partial,
        petrol_AA44_iblc_llw_tpl_partial,
        petrol_AA47_psf_revenue_tpl,
    )
    from er_pricing.engine_gasoil import (  # noqa
        gasoil_AA16_fob_tpl,
        gasoil_AA18_storage_loss_tpl,
        gasoil_AA20_handling_tpl,
        gasoil_AA22_rail_tpl,
        gasoil_AA25_railage_bt_ll_tpl,
        gasoil_AA27_rail_loss_tpl,
        gasoil_AA38_broker_commission_tpl,
        gasoil_AA39_git_ins_tpl,
        gasoil_AA43_road_loss_tpl,
        gasoil_AA44_iblc_llw_tpl_partial,
        gasoil_AA47_psf_revenue_tpl,
    )
    from er_pricing.engine_kerosene import (  # noqa
        kerosene_AA16_fob_tpl,
        kerosene_AA18_storage_loss_tpl,
        kerosene_AA20_handling_tpl,
        kerosene_AA22_rail_tpl,
        kerosene_AA25_railage_bt_ll_tpl,
        kerosene_AA27_rail_loss_tpl,
        kerosene_AA38_broker_commission_tpl,
        kerosene_AA39_git_ins_tpl,
        kerosene_AA43_road_loss_tpl,
        kerosene_AA44_iblc_llw_tpl,
        kerosene_AA47_psf_revenue_tpl,
    )

    from er_pricing.engine_buildup import (  # noqa
        build_weighted_iblc_only_for_run,
        BuildUpInputs,
        compute_buildup_ac_chain,
    )

    def upsert_result(run_obj, fuel_obj, route_obj, vals: dict):
        obj, _ = RoutePricingResult.objects.get_or_create(
            run=run_obj, fuel=fuel_obj, route=route_obj
        )
        for k, v in vals.items():
            setattr(obj, k, v)
        obj.save()

    # Load run
    run = PricingRun.objects.get(id=run_id)
    print(f"[DEBUG] Starting debug build for run_id={run.id} status={run.status} date={run.run_date}")

    # Self-heal inputs + deemed copy
    print("[DEBUG] Seeding inputs (self-heal) ...")
    seed_route_inputs_for_run(run)
    print("[DEBUG] Copying deemed IBLC from previous run (if any) ...")
    copy_deemed_iblc_from_previous_run(run)

    fuels = FuelProduct.objects.all().order_by("code")

    # 1) Route-level results
    print("[DEBUG] Computing route-level results ...")
    for fuel in fuels:
        routes = Route.objects.filter(fuel=fuel, active=True).order_by("excel_column")
        code = (fuel.code or "").upper()
        print(f"  [DEBUG] fuel={code} routes={routes.count()}")

        for r in routes:
            try:
                inp = RoutePricingInput.objects.get(run=run, fuel=fuel, route=r)
            except RoutePricingInput.DoesNotExist:
                continue

            try:
                if code == "PETROL":
                    iblc = petrol_AA44_iblc_llw_tpl_partial(inp)
                    psf = petrol_AA47_psf_revenue_tpl(inp)
                    upsert_result(
                        run,
                        fuel,
                        r,
                        {
                            "fob_tpl": petrol_AA16_fob_tpl(inp),
                            "storage_loss_tpl": petrol_AA18_storage_loss_tpl(inp),
                            "handling_tpl": petrol_AA20_handling_tpl(inp),
                            "rail_tpl": petrol_AA22_rail_tpl(inp),
                            "railage_bt_ll_tpl": petrol_AA25_railage_bt_ll_tpl(inp),
                            "rail_loss_tpl": petrol_AA27_rail_loss_tpl(inp),
                            "road_tpl": _d(inp.road_tpl),
                            "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
                            "broker_commission_tpl": petrol_AA38_broker_commission_tpl(inp),
                            "git_ins_tpl": petrol_AA39_git_ins_tpl(inp),
                            "road_loss_tpl": petrol_AA43_road_loss_tpl_partial(inp),
                            "iblc_llw_tpl": iblc,
                            "psf_revenue_tpl": psf,
                        },
                    )

                elif code == "GASOIL":
                    iblc = gasoil_AA44_iblc_llw_tpl_partial(inp)
                    psf = gasoil_AA47_psf_revenue_tpl(inp)
                    upsert_result(
                        run,
                        fuel,
                        r,
                        {
                            "fob_tpl": gasoil_AA16_fob_tpl(inp),
                            "storage_loss_tpl": gasoil_AA18_storage_loss_tpl(inp),
                            "handling_tpl": gasoil_AA20_handling_tpl(inp),
                            "rail_tpl": gasoil_AA22_rail_tpl(inp),
                            "railage_bt_ll_tpl": gasoil_AA25_railage_bt_ll_tpl(inp),
                            "rail_loss_tpl": gasoil_AA27_rail_loss_tpl(inp),
                            "road_tpl": _d(inp.road_tpl),
                            "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
                            "broker_commission_tpl": gasoil_AA38_broker_commission_tpl(inp),
                            "git_ins_tpl": gasoil_AA39_git_ins_tpl(inp),
                            "road_loss_tpl": gasoil_AA43_road_loss_tpl(inp),
                            "iblc_llw_tpl": iblc,
                            "psf_revenue_tpl": psf,
                        },
                    )

                elif code == "KEROSENE":
                    iblc = kerosene_AA44_iblc_llw_tpl(inp)
                    psf = kerosene_AA47_psf_revenue_tpl(inp)
                    upsert_result(
                        run,
                        fuel,
                        r,
                        {
                            "fob_tpl": kerosene_AA16_fob_tpl(inp),
                            "storage_loss_tpl": kerosene_AA18_storage_loss_tpl(inp),
                            "handling_tpl": kerosene_AA20_handling_tpl(inp),
                            "rail_tpl": kerosene_AA22_rail_tpl(inp),
                            "railage_bt_ll_tpl": kerosene_AA25_railage_bt_ll_tpl(inp),
                            "rail_loss_tpl": kerosene_AA27_rail_loss_tpl(inp),
                            "road_tpl": _d(inp.road_tpl),
                            "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
                            "broker_commission_tpl": kerosene_AA38_broker_commission_tpl(inp),
                            "git_ins_tpl": kerosene_AA39_git_ins_tpl(inp),
                            "road_loss_tpl": kerosene_AA43_road_loss_tpl(inp),
                            "iblc_llw_tpl": iblc,
                            "psf_revenue_tpl": psf,
                        },
                    )

            except Exception as e:
                print("\n" + "=" * 90)
                print("[ERROR] Exception during route-level calc")
                print(f"run_id={run_id} fuel={code} route_id={getattr(r,'id',None)} route={r}")
                print(f"Exception: {type(e).__name__}: {e}")
                print("-" * 90)
                traceback.print_exc()
                print("=" * 90 + "\n")
                return 1

    # 2) Weighted + Build-up outputs
    print("[DEBUG] Computing weighted IBLC + buildup outputs ...")
    for fuel in fuels:
        code = (fuel.code or "").upper()
        try:
            fwr = build_weighted_iblc_only_for_run(run, fuel)
            bui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

            bi = BuildUpInputs(
                actual_iblc=fwr.wiblc_tpl,
                deemed_iblc=fwr.diblc_tpl,
                ac19=bui.ac19, ac20=bui.ac20, ac21=bui.ac21, ac22=bui.ac22, ac23=bui.ac23,
                ac24=bui.ac24, ac25=bui.ac25, ac26=bui.ac26, ac27=bui.ac27,
                ac36=bui.ac36, ac38=bui.ac38, ac42=bui.ac42,
            )

            out = compute_buildup_ac_chain(bi)

            pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)

            pbr.wiblc_tpl = fwr.wiblc_tpl
            pbr.diblc_tpl = fwr.diblc_tpl

            pbr.energy_reg_levy_tpl = bui.ac19
            pbr.road_levy_tpl = bui.ac20
            pbr.mbs_cess_tpl = bui.ac21
            pbr.rural_electrification_levy_tpl = bui.ac22
            pbr.storage_levy_tpl = bui.ac23
            pbr.carbon_levy_tpl = bui.ac25
            pbr.distribution_margin_tpl = bui.ac24
            pbr.iblc_loss_recovery_tpl = bui.ac26
            pbr.under_recovery_tpl = bui.ac27
            pbr.import_margin_tpl = bui.ac36
            pbr.retail_margin_tpl = bui.ac42
            pbr.gross_margin_tpl = bui.ac38

            pbr.duty_free_price_tpl = out.duty_free_price
            pbr.duty_tpl = out.duty
            pbr.excise_duty_tpl = out.excise
            pbr.duty_paid_price_tpl = out.duty_paid_price
            pbr.importers_price_tpl = out.importers_price
            pbr.wholesale_price_tpl = out.wholesale_price
            pbr.pump_price_tpl = out.pump_price
            pbr.kwacha_per_litre = out.kwacha_per_litre

            pbr.save()
            print(f"  [DEBUG] buildup OK fuel={code}")

        except Exception as e:
            print("\n" + "=" * 90)
            print("[ERROR] Exception during buildup calc")
            print(f"run_id={run_id} fuel={code}")
            print(f"Exception: {type(e).__name__}: {e}")
            print("-" * 90)
            traceback.print_exc()
            print("=" * 90 + "\n")
            return 1

    print("[DEBUG] SUCCESS: debug build completed fully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

