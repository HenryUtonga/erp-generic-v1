from pathlib import Path
import re

p = Path("views.py")
s = p.read_text()

# 1️⃣ Ensure NegotiationSet + RouteNegotiatedValue are imported
if "NegotiationSet" not in s:
    s = re.sub(
        r"(from \.models import \(\n)",
        r"\1    NegotiationSet,\n    RouteNegotiatedValue,\n",
        s,
        count=1,
    )

# 2️⃣ Add NegotiationSetForm if missing
if "class NegotiationSetForm" not in s:
    form_code = """
class NegotiationSetForm(forms.ModelForm):
    class Meta:
        model = NegotiationSet
        fields = ["name", "valid_from", "valid_to", "is_active"]
        widgets = {
            "valid_from": forms.DateInput(attrs={"type": "date"}),
            "valid_to": forms.DateInput(attrs={"type": "date"}),
        }
"""
    # Insert before PricingRunForm if exists
    idx = s.find("class PricingRunForm")
    if idx != -1:
        s = s[:idx] + form_code + "\n\n" + s[idx:]
    else:
        s += "\n\n" + form_code

# 3️⃣ Add negotiation_set_list view if missing
if "def negotiation_set_list" not in s:
    view_code = """
@login_required
def negotiation_set_list(request):
    qs = NegotiationSet.objects.all().order_by("-valid_from", "-created_at")

    edit_id = request.GET.get("edit")
    obj = None
    if edit_id:
        try:
            obj = NegotiationSet.objects.get(pk=int(edit_id))
        except Exception:
            obj = None

    if request.method == "POST":
        post_id = request.POST.get("id")
        if post_id:
            obj2 = NegotiationSet.objects.get(pk=int(post_id))
            form = NegotiationSetForm(request.POST, instance=obj2)
        else:
            form = NegotiationSetForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, "Negotiation Set saved.")
            return redirect("er_pricing:negotiation_set_list")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = NegotiationSetForm(instance=obj)

    return render(request, "er_pricing/negotiation_set_list.html", {
        "items": qs,
        "form": form,
        "edit_obj": obj,
    })
"""
    # Insert after system_admin_home
    match = re.search(r"def system_admin_home\(request\):.*?\n\n", s, re.S)
    if match:
        insert_pos = match.end()
        s = s[:insert_pos] + view_code + "\n" + s[insert_pos:]
    else:
        s += "\n\n" + view_code

p.write_text(s)
print("OK: views.py updated")