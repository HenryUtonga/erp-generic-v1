from django.db.models import Count
from er_pricing.models import Route, RoutePricingInput, RoutePricingResult, RouteNegotiatedValue

KEEP = [
    # B..M (12)
    "B","C","D","E","F","G","H","I","J","K","L","M",
    # S..Z (8)
    "S","T","U","V","W","X","Y","Z",
    # AA..AT (20)
    "AA","AB","AC","AD","AE","AF","AG","AH","AI","AJ","AK","AL","AM","AN","AO","AP","AQ","AR","AS","AT",
]

qs = Route.objects.filter(fuel__code="PETROL").select_related("supplier","port","subport")

print("=== PETROL ROUTE MASTER COUNT ===")
print("Total PETROL Route rows:", qs.count())

print("\n=== DUPLICATE excel_column CHECK (should be 0 ideally) ===")
dups = (qs.values("excel_column")
          .annotate(n=Count("id"))
          .filter(n__gt=1)
          .order_by("-n","excel_column"))
print("Duplicate excel_column rows:", dups.count())
for d in dups[:200]:
    print("excel_column=", d["excel_column"], "count=", d["n"])

print("\n=== EXPECTED 'REAL 40' SET CHECK ===")
existing = set(qs.values_list("excel_column", flat=True))
missing = [c for c in KEEP if c not in existing]
extra_cols = sorted([c for c in existing if c not in set(KEEP)])
print("Missing from KEEP list:", missing)
print("Extra excel_columns not in KEEP:", extra_cols)
print("Extra count:", len(extra_cols))

extra_routes = qs.exclude(excel_column__in=KEEP).order_by("excel_column","id")

print("\n=== EXTRA ROUTES: USAGE COUNTS (these are deletion candidates) ===")
print("excel_column | route_id | supplier | port | route_name | RPI_count | RPR_count | Negotiated_count")

for r in extra_routes:
    rpi = RoutePricingInput.objects.filter(route=r).count()
    rpr = RoutePricingResult.objects.filter(route=r).count()
    rnv = RouteNegotiatedValue.objects.filter(route=r).count()
    print(f"{r.excel_column:>4} | {r.id:>6} | {r.supplier.name} | {r.port.name} | {r.route_name} | {rpi:>8} | {rpr:>8} | {rnv:>14}")

print("\n=== SUMMARY ===")
print("Extra Route rows:", extra_routes.count())
print("If any extra route has RPI_count>0 or RPR_count>0, it is PROTECTED and must be cleaned from runs first before deleting the Route.")
