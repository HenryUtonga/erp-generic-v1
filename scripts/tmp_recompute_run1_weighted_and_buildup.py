from decimal import Decimal
from django.db import transaction

from er_pricing.models import (
    PricingRun, FuelProduct,
    BuildUpUserInput, PriceBuildUpResult
)
from er_pricing.engine_buildup import (
    build_weighted_iblc_only_for_run,
    BuildUpInputs, compute_buildup_ac_chain
)

RUN_ID = 1

@transaction.atomic
def main():
    run = PricingRun.objects.get(id=RUN_ID)
    fuels = FuelProduct.objects.filter(code__in=['PETROL','GASOIL','KEROSENE']).order_by('code')

    print('RECOMPUTE weighted IBLC + full build-up -> FuelWeightedResult + PriceBuildUpResult')
    print('RUN:', run.id, run.run_date, run.status)
    print()

    for fuel in fuels:
        # 1) Weighted IBLC (uses RoutePricingResult + RoutePricingInput weights)
        fwr = build_weighted_iblc_only_for_run(run, fuel)

        # 2) User inputs (levies/margins)
        bui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

        # 3) Compute AC chain (AC31..AC44) from weighted IBLC + user inputs
        bi = BuildUpInputs(
            actual_iblc=fwr.wiblc_tpl,
            deemed_iblc=fwr.diblc_tpl,
            ac19=bui.ac19, ac20=bui.ac20, ac21=bui.ac21, ac22=bui.ac22, ac23=bui.ac23,
            ac24=bui.ac24, ac25=bui.ac25, ac26=bui.ac26, ac27=bui.ac27,
            ac36=bui.ac36, ac38=bui.ac38, ac39=bui.ac39, ac40=bui.ac40, ac42=bui.ac42,
        )
        out = compute_buildup_ac_chain(bi)

        # 4) Persist PriceBuildUpResult
        pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)

        # Weighted IBLC rollups
        pbr.wiblc_tpl = fwr.wiblc_tpl
        pbr.diblc_tpl = fwr.diblc_tpl

        # AC31..AC44 outputs
        pbr.duty_free_price_tpl = out.duty_free_price
        pbr.duty_tpl = out.duty
        pbr.excise_duty_tpl = out.excise
        pbr.duty_paid_price_tpl = out.duty_paid_price
        pbr.importers_price_tpl = out.importers_price
        pbr.wholesale_price_tpl = out.wholesale_price
        pbr.pump_price_tpl = out.pump_price
        pbr.kwacha_per_litre = out.kwacha_per_litre

        # Copy user-input lines into PBR where fields exist
        pbr.energy_reg_levy_tpl = bui.ac19
        pbr.road_levy_tpl = bui.ac20
        pbr.mbs_cess_tpl = bui.ac21
        pbr.rural_electrification_levy_tpl = bui.ac22

        # NOTE: project field name is storage_levy_tpl, UI label is SFR Levy
        pbr.storage_levy_tpl = bui.ac23

        # NOTE: project field name is distribution_margin_tpl, UI label is Distribution Fund
        pbr.distribution_margin_tpl = bui.ac24

        # IBLC Recovery (user input)
        pbr.iblc_loss_recovery_tpl = bui.ac26

        # Import margin
        pbr.import_margin_tpl = bui.ac36

        # Gross margin = AC38+AC39+AC40 (you set AC40=8067, others can remain 0)
        pbr.gross_margin_tpl = (bui.ac38 + bui.ac39 + bui.ac40)

        # Retail margin
        pbr.retail_margin_tpl = bui.ac42

        pbr.save()

        print('---', fuel.code, '---')
        print('FuelWeightedResult wiblc_tpl=', fwr.wiblc_tpl, 'diblc_tpl=', fwr.diblc_tpl)
        print('PriceBuildUpResult duty_free_price_tpl=', pbr.duty_free_price_tpl, 'pump_price_tpl=', pbr.pump_price_tpl, 'kwacha_per_litre=', pbr.kwacha_per_litre)
        print()

    print('DONE.')

if __name__ == '__main__':
    main()
