from pathlib import Path
import re

p = Path("views.py")
s = p.read_text()

# Add a Route admin form if missing
if "class RouteAdminForm" not in s:
    form_code = """
class RouteAdminForm(forms.ModelForm):
    \"\"\"System Admin form for supplier-routes (Route == supplier-route).\"\"\"
    class Meta:
        model = Route
        fields = [
            "route_name",
            "fuel",
            "port",
            "subport",
            "transport_mode",
            "excel_column",
            "active",
            "supplier",
        ]
"""
    idx = s.find("class PricingRunForm")
    if idx != -1:
        s = s[:idx] + form_code + "\n\n" + s[idx:]
    else:
        s += "\n\n" + form_code

# Add system_admin_routes view if missing
if "def system_admin_routes" not in s:
    view_code = """
@login_required
def system_admin_routes(request):
    qs = Route.objects.select_related("fuel", "port", "subport", "supplier").order_by("route_name")

    edit_id = request.GET.get("edit")
    obj = None
    if edit_id:
        try:
            obj = Route.objects.get(pk=int(edit_id))
        except Exception:
            obj = None

    # Deactivate (soft delete)
    if request.method == "POST" and request.POST.get("action") == "deactivate":
        rid = request.POST.get("id")
        if rid:
            try:
                r = Route.objects.get(pk=int(rid))
                r.active = False
                r.save(update_fields=["active"])
                messages.success(request, "Route deactivated.")
            except Exception:
                messages.error(request, "Failed to deactivate route.")
        return redirect("er_pricing:system_admin_routes")

    if request.method == "POST" and request.POST.get("action") != "deactivate":
        post_id = request.POST.get("id")
        if post_id:
            obj2 = Route.objects.get(pk=int(post_id))
            form = RouteAdminForm(request.POST, instance=obj2)
        else:
            form = RouteAdminForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, "Route saved.")
            return redirect("er_pricing:system_admin_routes")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = RouteAdminForm(instance=obj)

    return render(request, "er_pricing/system_admin_routes.html", {
        "items": qs,
        "form": form,
        "edit_obj": obj,
    })
"""
    s += "\n\n" + view_code

p.write_text(s)
print("OK: views.py updated with system_admin_routes")
