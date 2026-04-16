import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from er_pricing.models import (
    PricingRun, FuelProduct, FuelGlobalSettings, ERGlobalSettings,
    BuildUpUserInput, RoutePricingInput
)
from er_pricing.views import apply_negotiated_defaults

RUN_ID = 2  # change if needed

def main():
    run = PricingRun.objects.get(id=RUN_ID)
    fuels = list(FuelProduct.objects.all().order_by("name"))

    g = ERGlobalSettings.objects.first()
    rate = g.exchange_rate_usd_mwk if g else None
    print("RUN =", run.id)
    print("GLOBAL exchange_rate_usd_mwk =", rate)

    # ---- 1) Levies snapshot + 2) Core defaults snapshot
    for fx in fuels:
        fg = FuelGlobalSettings.objects.filter(fuel=fx).first()
        if not fg:
            print("SKIP fuel (no FuelGlobalSettings):", fx.code)
            continue

        print("\nFUEL", fx.code, "-> applying FG + levies")

        ui, created = BuildUpUserInput.objects.get_or_create(run=run, fuel=fx)
        print("  BuildUpUserInput:", "created" if created else "existing", "id=", ui.id)

        levy_fields = ["ac19","ac20","ac21","ac22","ac23","ac24","ac25","ac26","ac27"]
        for f in levy_fields:
            if not hasattr(ui, f):
                raise Exception(f"BuildUpUserInput missing field: {f}")
            if not hasattr(fg, f):
                raise Exception(f"FuelGlobalSettings missing field: {f}")
            setattr(ui, f, getattr(fg, f))

        ui.save(update_fields=levy_fields)
        print("  Levies saved OK")

        qs = RoutePricingInput.objects.filter(run=run, fuel=fx)
        update_kwargs = {
            "density": fg.density,
            "platts_fob_usd_mt": fg.platts_fob_usd_mt,
        }
        if rate is not None:
            update_kwargs["usd_mwk_rate"] = rate

        cnt = qs.count()
        updated = qs.update(**update_kwargs)
        print(f"  RoutePricingInput rows: {cnt}, updated: {updated}, kwargs: {update_kwargs}")

    # ---- 3) Negotiated defaults
    print("\nApplying negotiated defaults...")
    negotiated_total = 0
    for fx in fuels:
        try:
            n = apply_negotiated_defaults(run, fx)
            print("  negotiated", fx.code, "->", n)
            negotiated_total += n
        except Exception as e:
            print("  FAILED on fuel", fx.code)
            raise

    print("\nDONE. negotiated_total =", negotiated_total)

if __name__ == "__main__":
    main()
