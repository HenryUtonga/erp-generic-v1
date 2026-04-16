from pathlib import Path

p = Path("views.py")
s = p.read_text()

# We will store negotiated terms as key/value pairs (RouteNegotiatedValue).
# This view edits a fixed list of keys that map to RoutePricingInput defaults.

TERM_KEYS = [
    ("ROUTE_SHARE_PCT", "Route Share (%)"),
    ("RAILAGE_TPL", "Railage (TPL)"),
    ("ROAD_FREIGHT_TPL", "Road Freight (TPL)"),
    ("CLEARING_HANDLING_TPL", "Clearing & Handling (TPL)"),
    ("BROKERS_COMMISSION_TPL", "Brokers Commission (TPL)"),
    ("GIT_INSURANCE_TPL", "GIT Insurance (TPL)"),
    ("LOSSES_TPL", "Losses (TPL)"),
    ("MARGINS_TPL", "Margins (TPL)"),
]

if "def route_terms_edit" not in s:
    insert = """

@login_required
def route_terms_edit(request, route_id: int):
    route = get_object_or_404(Route, pk=route_id)

    # Active negotiation set: prefer active, else latest by valid_from
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from").first()

    if ns is None:
        messages.error(request, "No Negotiation Set exists. Create one first.")
        return redirect("er_pricing:negotiation_set_list")

    # Load existing values into dict
    existing = {
        x.key: x
        for x in RouteNegotiatedValue.objects.filter(negotiation_set=ns, route=route)
    }

    if request.method == "POST":
        # Save each key (create/update)
        for key, _label in TERM_KEYS:
            raw = (request.POST.get(key) or "").strip()
            # blank means 0
            if raw == "":
                raw = "0"
            try:
                val = Decimal(str(raw))
            except Exception:
                val = Decimal("0")

            obj = existing.get(key)
            if obj is None:
                RouteNegotiatedValue.objects.create(
                    negotiation_set=ns, route=route, key=key, value=val
                )
            else:
                obj.value = val
                obj.save(update_fields=["value"])

        messages.success(request, f"Negotiated terms saved for: {route.route_name} ({ns.name})")
        return redirect("er_pricing:route_terms_edit", route_id=route.id)

    # Prepare rows for template
    rows = []
    for key, label in TERM_KEYS:
        obj = existing.get(key)
        rows.append({
            "key": key,
            "label": label,
            "value": obj.value if obj else Decimal("0"),
        })

    return render(request, "er_pricing/route_terms_edit.html", {
        "route": route,
        "negotiation_set": ns,
        "rows": rows,
        "term_keys": TERM_KEYS,
    })
"""
    # Append at end (safe)
    s = s + insert

p.write_text(s)
print("OK: route_terms_edit added")
