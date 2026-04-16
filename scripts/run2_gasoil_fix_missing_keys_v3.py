import csv
import re
from collections import Counter

from django.apps import apps
from django.db import transaction

# ===== CONFIG =====
CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"
RUN_ID = 2
FUEL_CODE = "GASOIL"

# ===== HELPERS =====
def compact(s):
    s = (s or "").strip().upper()
    s = re.sub(r"\s+", "", s)
    s = s.replace("-", "").replace("_", "")
    return s

def norm_supplier(name):
    s = (name or "").strip().upper()
    s = re.sub(r"\s+", " ", s)
    # unify common NOCMA suffix styles
    s = s.replace("AUGUSTA-NOCMA", "AUGUSTA")
    s = s.replace("AUGUSTA NOCMA", "AUGUSTA")
    s = s.replace("LAKEOIL-NOCMA", "LAKEOIL")
    s = s.replace("LAKEOIL NOCMA", "LAKEOIL")
    s = s.replace("OILCOM MCCL", "OILCOM-MCCL")
    s = s.replace("OILCOM DAR", "OILCOM-DAR")
    return s

def pick_key_field(Model):
    fields = [f.name for f in Model._meta.fields]
    if "code" in fields:
        return "code"
    if "name" in fields:
        return "name"
    for f in Model._meta.fields:
        if f.get_internal_type() in ("CharField", "TextField"):
            return f.name
    raise RuntimeError(f"Cannot find usable key field for {Model.__name__}")

def get_or_make(Model, value):
    key_field = pick_key_field(Model)
    obj, _ = Model.objects.get_or_create(**{key_field: value})
    return obj

def desired_key(supplier, route_main, route_sub):
    sup = compact(norm_supplier(supplier))
    rm = compact(route_main)
    sp = compact(route_sub)
    return (sup, rm, sp)

# ===== MODELS =====
Supplier = apps.get_model("er_pricing", "Supplier")
Route = apps.get_model("er_pricing", "Route")
FuelProduct = apps.get_model("er_pricing", "FuelProduct")
PricingRun = apps.get_model("er_pricing", "PricingRun")
RoutePricingInput = apps.get_model("er_pricing", "RoutePricingInput")

SubPort = apps.get_model("er_pricing", "SubPort")

# ===== LOAD CSV DESIRED KEYS =====
desired = set()
csv_rows = 0

with open(CSV_PATH, newline="") as f:
    r = csv.DictReader(f)
    for row in r:
        if compact(row.get("fuel_code")) != FUEL_CODE:
            continue
        sup = row.get("supplier") or ""
        rm = row.get("route_main") or ""
        rs = row.get("route_sub") or ""
        if not sup or not rm:
            continue
        desired.add(desired_key(sup, rm, rs))
        csv_rows += 1

print("Reading CSV:", CSV_PATH)
print("CSV GASOIL rows processed:", csv_rows)
print("CSV desired unique keys:", len(desired))

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

qs_inp = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related(
    "route", "route__supplier", "route__subport"
)
print("DB total rows (run=2, fuel=GASOIL):", qs_inp.count())

# Build DB key index
db_index = {}
dupes = []
for inp in qs_inp:
    rt = inp.route
    sup = compact(rt.supplier.name if rt.supplier_id else "")
    rm = compact(rt.route_name)
    sp = compact(getattr(rt.subport, pick_key_field(SubPort)) if rt.subport_id else "")
    k = (sup, rm, sp)
    if k in db_index:
        dupes.append((k, db_index[k].id, inp.id))
    else:
        db_index[k] = inp

if dupes:
    print("\nWARNING: Duplicate DB keys detected (showing up to 10):")
    for d in dupes[:10]:
        print("  key=", d[0], " inp_id_a=", d[1], " inp_id_b=", d[2])

missing = [k for k in desired if k not in db_index]
print("\nCSV keys missing in DB before fixes:", len(missing))
if missing:
    print("MISSING sample (up to 20):")
    for k in missing[:20]:
        print(" ", k)

@transaction.atomic
def apply_fixes():
    supplier_fixes = 0
    subport_fixes = 0

    supplier_aliases = {
        "TOTSA": "Totsa",
        "GLENCORE": "Glencore",
        "LAKEOIL": "LakeOil",
        "OILCOMDAR": "Oilcom-DAR",
        "OILCOMMCCL": "Oilcom-MCCL",
        "OILCOMMCCLMBEYA": "Oilcom-MCCL MBEYA",
        "CHPKLLW": "Chpk-LLW",
        "ALFA": "Alfa",
    }

    # Only fix: supplier + subport (IMPORTANT: subport uses SubPort model)
    for (sup_c, rm_c, sp_c) in list(missing):
        # candidate matching by route_name only
        candidates = []
        for inp in qs_inp:
            rt = inp.route
            if compact(rt.route_name) == rm_c:
                candidates.append(inp)

        chosen = None
        for inp in candidates:
            rt = inp.route
            if rt.supplier and compact(rt.supplier.name) == "UNKNOWN":
                chosen = inp
                break
        if not chosen and candidates:
            chosen = candidates[0]
        if not chosen:
            continue

        rt = chosen.route

        # supplier fix
        target_sup_name = supplier_aliases.get(sup_c)
        if target_sup_name:
            sup_obj, _ = Supplier.objects.get_or_create(name=target_sup_name)
            if rt.supplier_id != sup_obj.id:
                rt.supplier = sup_obj
                supplier_fixes += 1

        # subport fix (SubPort, not Port)
        if sp_c:
            sp_readable = sp_c
            if sp_readable == "CHPKLLW":
                sp_readable = "CHPK-LLW"
            sp_obj = get_or_make(SubPort, sp_readable)
            if rt.subport_id != sp_obj.id:
                rt.subport = sp_obj
                subport_fixes += 1

        rt.save()

    print("\nFixes applied:")
    print("  supplier_fixes =", supplier_fixes)
    print("  subport_fixes  =", subport_fixes)

apply_fixes()

# Re-evaluate missing after fixes
qs_inp2 = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related(
    "route", "route__supplier", "route__subport"
)
db_index2 = {}
for inp in qs_inp2:
    rt = inp.route
    sup = compact(rt.supplier.name if rt.supplier_id else "")
    rm = compact(rt.route_name)
    sp = compact(getattr(rt.subport, pick_key_field(SubPort)) if rt.subport_id else "")
    db_index2[(sup, rm, sp)] = inp

missing2 = [k for k in desired if k not in db_index2]
print("\nCSV keys missing in DB after fixes:", len(missing2))
if missing2:
    print("STILL_MISSING sample (up to 20):")
    for k in missing2[:20]:
        print(" ", k)

print("\nDONE (this script only fixes mapping; activation comes next).")
