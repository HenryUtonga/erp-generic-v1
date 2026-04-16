from decimal import Decimal
import sys
import traceback

from django.core.management.base import BaseCommand
from django.db import transaction

from er_pricing.models import (
    PricingRun,
    FuelProduct,
    Route,
    RoutePricingInput,
    RoutePricingResult,
)
from er_pricing.views import seed_route_inputs_for_run, copy_deemed_iblc_from_previous_run
from er_pricing.engine_petrol import (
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
from er_pricing.engine_gasoil import (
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
from er_pricing.engine_kerosene import (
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

def _d(x):
    if x is None:
        return Decimal("0")
    if isinstance(x, Decimal):
        return x
    try:
        return Decimal(str(x))
    except Exception:
        return Decimal("0")


@transaction.atomic
def upsert_result(run_obj, fuel_obj, route_obj, vals: dict):
    obj, _ = RoutePricingResult.objects.get_or_create(run=run_obj, fuel=fuel_obj, route=route_obj)
    for k, v in vals.items():
        setattr(obj, k, _d(v))
    obj.save()


def main(run_id: int):
    run = PricingRun.objects.get(id=run_id)

    # self-heal input rows + deemed map (same as run_build)
    seed_route_inputs_for_run(run)
    copy_deemed_iblc_from_previous_run(run)

    fuels = FuelProduct.objects.all().order_by("code")
    print(f"[INFO] Rebuilding RoutePricingResult for run_id={run.id} status={run.status} date={run.run_date}")

    for fuel in fuels:
        code = (fuel.code or "").upper()
        routes = Route.objects.filter(fuel=fuel, active=True).order_by("excel_column")
        print(f"[INFO] fuel={code} active_routes={routes.count()}")

        for r in routes:
            try:
                inp = RoutePricingInput.objects.get(run=run, fuel=fuel, route=r)
            except RoutePricingInput.DoesNotExist:
                continue

            try:
                if code == "PETROL":
                    iblc = petrol_AA44_iblc_llw_tpl_partial(inp)
                    psf = petrol_AA47_psf_revenue_tpl(inp)
                    upsert_result(run, fuel, r, {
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
                    })

                elif code == "GASOIL":
                    iblc = gasoil_AA44_iblc_llw_tpl_partial(inp)
                    psf = gasoil_AA47_psf_revenue_tpl(inp)
                    upsert_result(run, fuel, r, {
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
                    })

                elif code == "KEROSENE":
                    iblc = kerosene_AA44_iblc_llw_tpl(inp)
                    psf = kerosene_AA47_psf_revenue_tpl(inp)
                    upsert_result(run, fuel, r, {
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
                    })

            except Exception:
                print("\n" + "=" * 90)
                print("[ERROR] Failed on route")
                print(f"run_id={run_id} fuel={code} route_id={r.id} excel={r.excel_column} name={r.route_name}")
                traceback.print_exc()
                print("=" * 90 + "\n")
                raise

    print("[OK] RoutePricingResult rebuild completed.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python rebuild_route_results.py <run_id>")
        sys.exit(2)
    main(int(sys.argv[1]))

