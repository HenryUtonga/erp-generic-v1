import re, collections, pathlib

base = pathlib.Path("/app/er_pricing")

paths = [p for p in base.rglob("*.py") if p.is_file()]

pat = re.compile(r"\b(?:rpi|input|obj|row|route_input|RoutePricingInput)\.(\w+)\b")
hits = collections.Counter()
by_file = collections.defaultdict(collections.Counter)

for p in paths:
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        continue
    for m in pat.finditer(txt):
        fld = m.group(1)
        hits[fld] += 1
        by_file[str(p)][fld] += 1

print("FIELD USAGE (approx) - RoutePricingInput attribute references")
print("Files scanned:", len(paths))

print("\nTop 60 fields by reference count:\n")
for fld, c in hits.most_common(60):
    print(f"{fld:30} {c}")

print("\nPer-file highlights (only fields with >=3 refs in a file):\n")
for f in sorted(by_file):
    heavy = [(k, v) for k, v in by_file[f].items() if v >= 3]
    if not heavy:
        continue
    print("==", f)
    for k, v in sorted(heavy, key=lambda x: -x[1]):
        print(" ", f"{k:28} {v}")
