from pathlib import Path
import re

p = Path("views.py")
s = p.read_text()

# We will add a helper function: apply_negotiated_defaults(run, fuel)
# and call it at the top of inputs_edit() before rendering the form.

if "def apply_negotiated_defaults(" not in s:
    helper = """
def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    \"\"\"Fill missing/zero negotiated fields in RoutePricingInput from RouteNegotiatedValue.
    Returns count of rows updated.
    \"\"\"
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from").first()
    if ns is None:
        return 0

    # Build dict: {route_id: {key: value}}
    vals = {}
    for v in RouteNegotiatedValue.objects.filter(negotiation_set=ns, route__fuel=fuel):
        vals.setdefault(v.route_id, {})[v.key] = v.value

    updated = 0

    # Only these are negotiated per supplier-route:
    negotiated_fields = [k for (k, _lbl) in TERM_KEYS]

    qs = RoutePricingInput.objects.select_related("route").filter(run=run, fuel=fuel)
    for row in qs:
        route_map = vals.get(row.route_id) or {}
        dirty = []
        for fname in negotiated_fields:
            if not hasattr(row, fname):
                continue
            cur = getattr(row, fname, None)
            try:
                cur_val = Decimal(str(cur)) if cur is not None else Decimal("0")
            except Exception:
                cur_val = Decimal("0")

            # Fill only if zero/blank
            if cur is None or cur_val == Decimal("0"):
                if fname in route_map:
                    setattr(row, fname, route_map[fname])
                    dirty.append(fname)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated
"""
    # insert helper just before inputs_edit definition
    idx = s.find("def inputs_edit(")
    if idx == -1:
        raise SystemExit("FAILED: cannot find def inputs_edit(")
    s = s[:idx] + helper + "\n\n" + s[idx:]

# Now inject call inside inputs_edit (only once)
if "apply_negotiated_defaults(run, fuel)" not in s:
    # Find the start of inputs_edit and insert right after we resolve run + fuel
    # We'll insert after the first get_object_or_404(PricingRun...) and fuel lookup blocks.
    pat = r"(def inputs_edit\(request, run_id: int, fuel_code: str\):[\s\S]*?\n)(\s*run\s*=\s*get_object_or_404\(PricingRun,[^\n]*\)\n)"
    m = re.search(pat, s)
    if not m:
        raise SystemExit("FAILED: could not locate inputs_edit run assignment")
    insert_at = m.end(2)

    inject = "    # Load annual negotiated defaults (if run inputs are blank/zero)\n    apply_negotiated_defaults(run, fuel)\n\n"
    # We need to ensure 'fuel' exists before calling. If fuel is set later, we must move injection after fuel resolution.
    # So instead: insert after fuel = get_object_or_404(FuelProduct...)
    pat2 = r"(fuel\s*=\s*get_object_or_404\(FuelProduct,[^\n]*\)\n)"
    m2 = re.search(pat2, s[m.start():])
    if not m2:
        raise SystemExit("FAILED: could not locate fuel assignment in inputs_edit")
    abs_insert = m.start() + m2.end(1)

    s = s[:abs_insert] + "\n" + inject + s[abs_insert:]

p.write_text(s)
print("OK: inputs_edit patched to apply negotiated defaults")
