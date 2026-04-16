from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
text = path.read_text()

old = """    fwr.road_freight_tpl = _route_sum(run, fuel, lambda r: r.road_tpl)
    fwr.clearing_handling_tpl = _route_sum(run, fuel, lambda r: r.clearing_handling_tpl)
    fwr.broker_commission_tpl = _route_sum(run, fuel, lambda r: r.broker_commission_tpl)
    fwr.git_insurance_tpl = _route_sum(run, fuel, lambda r: r.git_ins_tpl)
"""

new = """    fwr.road_freight_tpl = _route_sum(run, fuel, lambda r: r.road_tpl)

    # Business rule:
    # CLEARING AND HANDLING CHARGES line must display:
    # clearing_handling + broker_commission + git_insurance
    _clearing_only = _route_sum(run, fuel, lambda r: r.clearing_handling_tpl)
    _broker_only = _route_sum(run, fuel, lambda r: r.broker_commission_tpl)
    _git_only = _route_sum(run, fuel, lambda r: r.git_ins_tpl)

    fwr.clearing_handling_tpl = _clearing_only + _broker_only + _git_only
    fwr.broker_commission_tpl = _broker_only
    fwr.git_insurance_tpl = _git_only
"""

if old not in text:
    raise SystemExit("Target handling block not found. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
