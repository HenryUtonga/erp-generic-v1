from pathlib import Path

p = Path("/app/er_pricing/views.py")
s = p.read_text(encoding="utf-8", errors="ignore")

marker = '    # Mark run as Built'

if marker not in s:
    print("ERROR: Could not find BUILT status block. Aborting.")
    raise SystemExit(1)

start = s.index(marker)

# Find the end of that block (the redirect line)
end_marker = 'return redirect("er_pricing:run_detail", run_id=run.id)'
end = s.index(end_marker, start)
end = s.index("\n", end) + 1

old_block = s[start:end]

new_block = """
    # After route-level outputs, compute weighted IBLC + full price build-up outputs.
    from er_pricing.engine_buildup import build_weighted_iblc_only_for_run, BuildUpInputs, compute_buildup_ac_chain
    from er_pricing.models import PriceBuildUpResult

    for fuel in fuels:
        # 1) Weighted IBLC (AC14)
        fwr = build_weighted_iblc_only_for_run(run, fuel)

        # 2) User inputs
        bui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

        bi = BuildUpInputs(
            actual_iblc=fwr.wiblc_tpl,
            deemed_iblc=fwr.diblc_tpl,
            ac19=bui.ac19, ac20=bui.ac20, ac21=bui.ac21, ac22=bui.ac22, ac23=bui.ac23,
            ac24=bui.ac24, ac25=bui.ac25, ac26=bui.ac26, ac27=bui.ac27,
            ac36=bui.ac36, ac38=bui.ac38, ac39=bui.ac39, ac40=bui.ac40, ac42=bui.ac42,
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
        pbr.distribution_margin_tpl = bui.ac24
        pbr.iblc_loss_recovery_tpl = bui.ac26
        pbr.import_margin_tpl = bui.ac36
        pbr.retail_margin_tpl = bui.ac42
        pbr.gross_margin_tpl = bui.ac38 + bui.ac39 + bui.ac40

        pbr.duty_free_price_tpl = out.duty_free_price
        pbr.duty_tpl = out.duty
        pbr.excise_duty_tpl = out.excise
        pbr.duty_paid_price_tpl = out.duty_paid_price
        pbr.importers_price_tpl = out.importers_price
        pbr.wholesale_price_tpl = out.wholesale_price
        pbr.pump_price_tpl = out.pump_price
        pbr.kwacha_per_litre = out.kwacha_per_litre

        pbr.save()

    messages.success(request, "RUN completed: route-level + weighted IBLC + price build-up calculated and saved.")
    logger.info("RUN completed for run_id=%s status=%s", run_id, run.status)

    return redirect("er_pricing:run_detail", run_id=run.id)
"""

s = s.replace(old_block, new_block)
p.write_text(s, encoding="utf-8")

print("SUCCESS: run_build patched correctly.")
