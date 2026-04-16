# run2_gasoil_inspect_missing_keys.py
# Purpose: For each STILL_MISSING key, show what DB rows exist that are "closest",
# so we can decide the exact fix (supplier rename, route_name tweak, subport assignment).

import re
from collections import defaultdict

from er_pricing.models import PricingRun, RoutePricingInput, Route, Supplier, FuelProduct

RUN_ID = 2
FUEL_CODE = "GASOIL"

MISSING_KEYS = [
    ("CAMEL", "DARLLW", ""),
    ("CHPKLLW", "DARCHILCHPKLLW", "CHPKLLW"),
    ("LAKEOIL", "DARMZUZU", "MZUZU"),
    ("OILCOMDAR", "DARMZUZU", "MZUZU"),
    ("OILCOMMCCL", "DARMZUZU", "MZUZU"),
]

def compact(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip().upper()
    s = re.sub(r"\s+", "", s)
    s = s.replace("-", "")
    s = s.replace("_", "")
    s = s.replace("/", "")
    return s

def db_key(inp: RoutePricingInput):
    r = inp.route
    sup = compact(r.supplier.name if r.supplier else "")
    rn = compact(r.route_name)
    sp = compact(getattr(r.subport, "code", "") if getattr(r, "subport_id", None) else "")
    return (sup, rn, sp)

def show_route(inp: RoutePricingInput) -> str:
    r = inp.route
    return (
        f"inp_id={inp.id} route_id={r.id} "
        f"sup='{r.supplier.name}' route_name='{r.route_name}' "
        f"excel='{r.excel_column}' active={inp.is_active} "
        f"port='{getattr(r.port,'code',None)}' subport='{getattr(r.subport,'code',None)}' "
        f"transport='{getattr(r,'transport_mode',None)}'"
    )

def main():
    run = PricingRun.objects.get(id=RUN_ID)
    fuel = FuelProduct.objects.get(code=FUEL_CODE)

    qs = (
        RoutePricingInput.objects
        .filter(run=run, route__fuel=fuel)
        .select_related("route", "route__supplier", "route__port", "route__subport")
        .order_by("id")
    )
    rows = list(qs)
    print(f"RUN={RUN_ID} FUEL={FUEL_CODE} DB rows={len(rows)}")

    # index rows by compact supplier and compact route_name
    by_sup = defaultdict(list)
    by_rn = defaultdict(list)
    for inp in rows:
        k = db_key(inp)
        by_sup[k[0]].append(inp)
        by_rn[k[1]].append(inp)

    print("\n=== STILL_MISSING INVESTIGATION ===")
    for want in MISSING_KEYS:
        w_sup, w_rn, w_sp = want
        ws, wr, wsp = compact(w_sup), compact(w_rn), compact(w_sp)

        print("\n--- WANT:", want, "=> compact:", (ws, wr, wsp), "---")

        # 1) exact match attempt
        exact = [inp for inp in rows if db_key(inp) == (ws, wr, wsp)]
        print("Exact matches:", len(exact))
        for inp in exact[:10]:
            print("  ", show_route(inp))

        # 2) same supplier, any route
        cand_sup = by_sup.get(ws, [])
        print(f"Same supplier '{w_sup}' candidates:", len(cand_sup))
        for inp in cand_sup[:10]:
            print("  ", show_route(inp))

        # 3) same route_name, any supplier
        cand_rn = by_rn.get(wr, [])
        print(f"Same route_name '{w_rn}' candidates:", len(cand_rn))
        for inp in cand_rn[:10]:
            print("  ", show_route(inp))

        # 4) fuzzy: any route_name containing pieces (LLW/MZUZU/CHIL etc.)
        tokens = []
        for t in ["LLW", "MZ", "MZUZU", "CHIL", "CHPK", "DAR", "BEI", "NAC", "BT"]:
            if t in wr:
                tokens.append(t)
        if tokens:
            print("Fuzzy tokens:", tokens)
            fuzzy = []
            for inp in rows:
                rn = compact(inp.route.route_name)
                if all(tok in rn for tok in tokens):
                    fuzzy.append(inp)
            print("Fuzzy matches:", len(fuzzy))
            for inp in fuzzy[:12]:
                print("  ", show_route(inp))

if __name__ == "__main__":
    main()
