#!/usr/bin/env python3
"""
Patch Inputs page to support per-run route activation toggle.

Changes:
1) inputs_edit() uses RoutePricingInput rows directly (run+fuel scoped),
   and always excludes globally-inactive Route.active=False routes.
2) Adds POST action=toggle to flip RoutePricingInput.is_active for a single row.
3) Adds "Show all (incl inactive)" vs "Show active only" UI + a Toggle button per row.

Targets:
- /app/er_pricing/views.py
- /app/er_pricing/templates/er_pricing/inputs_edit.html
"""

from pathlib import Path
import re
import sys

VIEWS = Path("/app/er_pricing/views.py")
TPL   = Path("/app/er_pricing/templates/er_pricing/inputs_edit.html")

def die(msg: str):
    print(f"[ERROR] {msg}")
    sys.exit(1)

def ok(msg: str):
    print(f"[OK] {msg}")

def patch_views():
    if not VIEWS.exists():
        die(f"Missing {VIEWS}")

    txt = VIEWS.read_text(encoding="utf-8")

    # 1) Replace the "routes = Route.objects.filter(...is_active=True)" block
    # with a RoutePricingInput queryset block that supports show=all and Route.active filter.
    # We anchor on the comment line + the routes assignment that follows.
    pattern_routes = re.compile(
        r"""
        \#\s*Show\s+only\s+run-scoped\s+active\s+routes\s*\(do\s+NOT\s+use\s+Route\.active\s+here\)\s*\n
        \s*routes\s*=\s*\(\s*\n
        (?:.|\n)*?
        \)\s*\n
        """,
        re.VERBOSE,
    )

    replacement_routes = (
        "# Show run-scoped RoutePricingInput rows; always respect global Route.active\n"
        "    show_all = (request.GET.get(\"show\") == \"all\")\n"
        "    inps_qs = (\n"
        "        RoutePricingInput.objects\n"
        "        .select_related(\"route\", \"route__supplier\")\n"
        "        .filter(run=run, fuel=fuel, route__active=True)\n"
        "        .order_by(\"route__excel_column\")\n"
        "    )\n"
        "    if not show_all:\n"
        "        inps_qs = inps_qs.filter(is_active=True)\n"
    )

    m = pattern_routes.search(txt)
    if not m:
        die("Could not find the existing routes=... block in inputs_edit(). File formatting differs.")
    txt = txt[:m.start()] + replacement_routes + txt[m.end():]
    ok("Patched inputs_edit(): replaced routes queryset with RoutePricingInput queryset + show_all support")

    # 2) Insert toggle handling inside POST block (before check/save loop)
    # Find: if request.method == "POST":  then right after action=... line.
    pattern_post = re.compile(
        r"""
        if\s+request\.method\s*==\s*\"POST\"\s*:\s*\n
        \s*action\s*=\s*\(request\.POST\.get\(\"action\"\)\s*or\s*\"save\"\)\.strip\(\)\.lower\(\)\s*\n
        """,
        re.VERBOSE,
    )
    m2 = pattern_post.search(txt)
    if not m2:
        die("Could not locate POST action parsing in inputs_edit().")

    insert_toggle = (
        '    # Toggle a single route on/off for this run+fuel\n'
        '        if action == "toggle":\n'
        '            toggle_id = request.POST.get("toggle_inp_id") or request.POST.get("inp_id")\n'
        '            try:\n'
        '                toggle_id = int(toggle_id)\n'
        '            except Exception:\n'
        '                messages.error(request, "Invalid toggle request (missing row id).")\n'
        '                return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)\n'
        '\n'
        '            inp_row = RoutePricingInput.objects.select_related("route").filter(\n'
        '                id=toggle_id, run=run, fuel=fuel\n'
        '            ).first()\n'
        '            if not inp_row:\n'
        '                messages.error(request, "Route row not found for this run/fuel.")\n'
        '                return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)\n'
        '\n'
        '            # Respect global Route.active: if route inactive globally, force is_active False\n'
        '            if not getattr(inp_row.route, "active", True):\n'
        '                inp_row.is_active = False\n'
        '                inp_row.save(update_fields=["is_active"])\n'
        '                messages.warning(request, "This route is inactive globally and cannot be activated in runs.")\n'
        '            else:\n'
        '                inp_row.is_active = not bool(inp_row.is_active)\n'
        '                inp_row.save(update_fields=["is_active"])\n'
        '                messages.success(request, f"Toggled route {inp_row.route.excel_column} to " + ("ACTIVE" if inp_row.is_active else "INACTIVE"))\n'
        '\n'
        '            # Preserve current filter (show_all)\n'
        '            if request.GET.get("show") == "all":\n'
        '                return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code) + "?show=all"\n'
        '            return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)\n'
        '\n'
    )

    # Insert right after the action=... line
    txt = txt[:m2.end()] + insert_toggle + txt[m2.end():]
    ok("Patched inputs_edit(): added POST action=toggle handler")

    # 3) Replace loops that iterate "for r in routes:" with "for inp in inps_qs:"
    # There are TWO places: POST save/check loop and GET rows loop.
    # We'll patch both using conservative replacements.

    # a) POST loop header + lookup lines
    txt_before = txt
    txt = txt.replace(
        "        for r in routes:\n"
        "            inp = RoutePricingInput.objects.get(run=run, fuel=fuel, route=r)\n",
        "        for inp in inps_qs:\n"
        "            r = inp.route\n",
        1
    )
    if txt == txt_before:
        die("Could not patch POST loop to iterate inps_qs (pattern not found).")
    ok("Patched inputs_edit(): POST loop now iterates RoutePricingInput rows directly")

    # b) GET rows loop
    txt_before = txt
    txt = txt.replace(
        "    rows = []\n"
        "    for r in routes:\n"
        "        inp = RoutePricingInput.objects.get(run=run, fuel=fuel, route=r)\n"
        "        rows.append({\"route\": r, \"inp\": inp})\n",
        "    rows = []\n"
        "    for inp in inps_qs:\n"
        "        r = inp.route\n"
        "        rows.append({\"route\": r, \"inp\": inp})\n",
        1
    )
    if txt == txt_before:
        die("Could not patch GET rows loop (pattern not found).")
    ok("Patched inputs_edit(): GET loop now iterates RoutePricingInput rows directly")

    # 4) Ensure we pass show_all to template context (both render paths)
    # Insert "show_all": show_all into both context dicts.
    def add_show_all_to_context(block: str) -> str:
        if '"show_all": show_all' in block or "'show_all': show_all" in block:
            return block
        # Add after fuel key if present, else near run key
        block = re.sub(
            r'("fuel"\s*:\s*fuel,?\n)',
            r'\1                    "show_all": show_all,\n',
            block
        )
        block = re.sub(
            r'("fuel"\s*:\s*fuel,?\n)',
            r'\1            "show_all": show_all,\n',
            block
        )
        return block

    # Patch the preview render context
    txt = re.sub(
        r'return render\(request,\s*"er_pricing/inputs_edit\.html",\s*\{\n(?:.|\n)*?\n\s*\}\)',
        lambda mm: add_show_all_to_context(mm.group(0)),
        txt,
        count=1
    )
    # Patch the final render context
    txt = re.sub(
        r"return render\(\s*\n\s*request,\s*\n\s*\"er_pricing/inputs_edit\.html\",\s*\n\s*\{\n(?:.|\n)*?\n\s*\},\s*\n\s*\)",
        lambda mm: add_show_all_to_context(mm.group(0)),
        txt,
        count=1
    )
    ok("Patched inputs_edit(): added show_all into template context (best-effort)")

    VIEWS.write_text(txt, encoding="utf-8")
    ok(f"Saved {VIEWS}")

def patch_template():
    if not TPL.exists():
        die(f"Missing {TPL}")

    txt = TPL.read_text(encoding="utf-8")

    # Add filter toggle links under the heading area (near the Back button area).
    # We'll insert after line containing: Run: <b>{{ run.run_date }}</b>
    if "show=all" not in txt:
        txt = txt.replace(
            '        Run: <b>{{ run.run_date }}</b>\n',
            '        Run: <b>{{ run.run_date }}</b>\n'
            '        <div style="margin-top:6px; font-size:13px; opacity:.85;">\n'
            '          {% if show_all %}\n'
            '            Showing: <b>ALL routes</b> (active + inactive) · <a href="?">Show active only</a>\n'
            '          {% else %}\n'
            '            Showing: <b>ACTIVE routes only</b> · <a href="?show=all">Show all (incl inactive)</a>\n'
            '          {% endif %}\n'
            '        </div>\n'
        )
        ok("Patched template: added Show all / Show active toggle links")
    else:
        ok("Template already has show=all UI (skipped)")

    # Add an extra header column for status/toggle.
    # Insert after Supplier header.
    if ">Run Active?<" not in txt:
        txt = txt.replace(
            '              <th style="text-align:left; padding:10px;">Supplier</th>\n',
            '              <th style="text-align:left; padding:10px;">Supplier</th>\n'
            '              <th style="text-align:left; padding:10px;">Run Active?</th>\n'
            '              <th style="text-align:left; padding:10px;">Toggle</th>\n'
        )
        ok("Patched template: added Run Active + Toggle header columns")
    else:
        ok("Template header already patched (skipped)")

    # Add per-row status + toggle button cells after supplier cell line.
    marker = '              <td style="padding:10px;">{{ row.route.supplier.name }}</td>\n'
    if 'toggle_inp_id' not in txt:
        txt = txt.replace(
            marker,
            marker
            '              <td style="padding:10px;">\n'
            '                {% if row.inp.is_active %}\n'
            '                  <span style="padding:2px 8px; border-radius:999px; background:#e7f5ff; border:1px solid #cfe8ff; font-size:12px;">ACTIVE</span>\n'
            '                {% else %}\n'
            '                  <span style="padding:2px 8px; border-radius:999px; background:#f3f4f6; border:1px solid #e5e7eb; font-size:12px;">INACTIVE</span>\n'
            '                {% endif %}\n'
            '              </td>\n'
            '              <td style="padding:10px;">\n'
            '                <button class="btn btn-light" type="submit" name="action" value="toggle"\n'
            '                        name="action" value="toggle"\n'
            '                        formaction=""\n'
            '                        style="padding:4px 10px; font-size:12px;">\n'
            '                  {% if row.inp.is_active %}Deactivate{% else %}Activate{% endif %}\n'
            '                </button>\n'
            '                <input type="hidden" name="toggle_inp_id" value="{{ row.inp.id }}" />\n'
            '              </td>\n'
        )
        ok("Patched template: added status badge + toggle button per row")
    else:
        ok("Template row toggle already present (skipped)")

    # NOTE: That hidden input repeats per row; browsers submit all values.
    # Django will read the LAST one unless we design differently.
    # To fix, we instead encode id into button value (more reliable).
    # Let's do that now: replace hidden+button with button value only.
    # (Idempotent best-effort.)
    txt = txt.replace(
        '<button class="btn btn-light" type="submit" name="action" value="toggle"\n'
        '                        name="action" value="toggle"\n'
        '                        formaction=""\n'
        '                        style="padding:4px 10px; font-size:12px;">\n'
        '                  {% if row.inp.is_active %}Deactivate{% else %}Activate{% endif %}\n'
        '                </button>\n'
        '                <input type="hidden" name="toggle_inp_id" value="{{ row.inp.id }}" />\n',
        '<button class="btn btn-light" type="submit" name="action" value="toggle"\n'
        '                        style="padding:4px 10px; font-size:12px;">\n'
        '                  {% if row.inp.is_active %}Deactivate{% else %}Activate{% endif %}\n'
        '                </button>\n'
        '                <button type="submit" name="toggle_inp_id" value="{{ row.inp.id }}" style="display:none;"></button>\n'
    )

    # Improve: grey out inactive rows visually (optional; quick patch)
    if "data-inp-active" not in txt:
        txt = txt.replace(
            '<tr style="border-top:1px solid #e6e8eb;">',
            '<tr style="border-top:1px solid #e6e8eb; {% if not row.inp.is_active %}opacity:.55;{% endif %}">'
        )
        ok("Patched template: dims inactive rows")
    else:
        ok("Template dimming already present (skipped)")

    TPL.write_text(txt, encoding="utf-8")
    ok(f"Saved {TPL}")

def main():
    patch_views()
    patch_template()
    print("\nDONE. Next: restart web container (or at least reload) and test Inputs page toggle.\n")

if __name__ == "__main__":
    main()
