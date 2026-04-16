import logging
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import models
from django.db.models import Exists, OuterRef
from django.utils import timezone
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django import forms
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from er_pricing.engine_buildup import BuildUpInputs, compute_buildup_ac_chain
from .models import (
    ERGlobalSettings,
    NegotiationSet,
    RouteNegotiatedValue,
    FuelProduct,
    PricingRun,
    Route,
    RoutePricingInput,
    RoutePricingResult,
    PriceBuildUpResult,
    BuildUpUserInput,
    FuelGlobalSettings,
)
logger = logging.getLogger(__name__)


@login_required
def system_admin_home(request):
    return render(request, "er_pricing/system_admin_home.html")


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

# UI Labels: show Excel wording while keeping DB field names stable
FIELD_LABELS = {
    "ex_tank_margin_usd_mt": "Ex-Tank Margin (US$/MT)",
    "platts_fob_usd_mt": "Platt's (FOB) (US$/MT)",
    "usd_mwk_rate": "X-change Rate (US$)",
    "finance_factor": "Finance charge & Com.",
    "density": "Density",
    "storage_loss_mbeya_pct": "Storage Loss (%) - Mbeya",
    "storage_loss_pct": "Storage Loss (%) - Other",
    "handling_usd_m3": "Handling (US$/M3) - Mbeya",
    "handling_other_usd_m3": "Handling (US$/M3) - Other",
    "rail_usd_tonne": "RAIL US$ Tonne",
    "railage_chil_chpk_tpl": "Railage (Chil-Chpk) (TPL)",
    "railage_bt_ll_mk_tonne": "Railage (Chpk-LL) (MK/tonne)",
    "road_forex_usd_m3": "Road Forex (US$/m³)",
    "road_tpl": "Road Freight (TPL)",
    "clearing_handling_tpl": "Clearing & Handling (TPL)",
    "rail_loss_pct": "Rail loss (%)",
    "road_loss_pct": "Road loss (%)",
    "git_pct_main": "GIT Ins(tpl) %age 1",
    "git_pct_tax":  "GIT Ins(tpl) %age 2", 
    "route_share_pct": "ROUTE SHARE (%)",
    "deemed_iblc_tpl": "DEEMED IBLC LILONGWE (TPL)",

    # Added (safe, non-breaking)
    "s23_tpl": "(Legacy) FOB (Port of Discharge) (TPL)",
    "s24_usd_tonne": "(Legacy) Railage (Chpk-LL) (MK/tonne)",
    "aa30_usd_m3": "(Legacy) Road (forex) US$/M3",
    "aa41_tpl": "(Legacy) DUTY (TPL)",
    "aa42_tpl": "(Legacy) EXCISE DUTY (TPL)",
    "z28_pct": "(Legacy) Road loss (%)",

}





class NegotiationSetForm(forms.ModelForm):
    class Meta:
        model = NegotiationSet
        fields = ["name", "valid_from", "valid_to", "is_active"]
        widgets = {
            "valid_from": forms.DateInput(attrs={"type": "date"}),
            "valid_to": forms.DateInput(attrs={"type": "date"}),
        }



class RouteAdminForm(forms.ModelForm):
    """System Admin form for supplier-routes (Route == supplier)."""

    def clean(self):
        cleaned = super().clean()
        fuel = cleaned.get("fuel")
        excel_column = (cleaned.get("excel_column") or "").strip().upper()

        # Auto-fill before uniqueness validation becomes a problem.
        if fuel and not excel_column:
            instance = self.instance or Route()
            instance.fuel = fuel
            cleaned["excel_column"] = instance._next_available_excel_column()

        return cleaned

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


class PricingRunForm(forms.ModelForm):
    class Meta:
        model = PricingRun
        fields = ["run_name", "run_date", "notes"]
        widgets = {"run_date": forms.DateInput(attrs={"type": "date"})}


def _d(x) -> Decimal:
    """Safe Decimal coercion."""
    if x is None:
        return Decimal("0")
    if isinstance(x, Decimal):
        return x
    try:
        return Decimal(str(x))
    except Exception:
        return Decimal("0")


def get_previous_run(run: PricingRun):
    return (
        PricingRun.objects.filter(run_date__lt=run.run_date)
        .order_by("-run_date")
        .first()
    )



def seed_route_inputs_for_run(run: PricingRun) -> int:
    """
    Ensure RoutePricingInput exists for all (fuel, active route) pairs for this run.
    Returns number of newly created rows.
    This is a safety net: run_create should seed, but run_build must self-heal.

    Important:
    Route seeding must NOT depend on excel_column being present.
    excel_column is spreadsheet metadata, not business identity.
    """
    created_rows = 0

    fuels = FuelProduct.objects.all().order_by("code")
    for f in fuels:
        routes = Route.objects.filter(fuel=f, active=True)
        for r in routes:
            _obj, created = RoutePricingInput.objects.get_or_create(
                run=run,
                fuel=f,
                route=r,
                defaults={
                    "usd_mwk_rate": Decimal("1.0000"),
                    "is_active": True,
                },
            )
            if created:
                created_rows += 1

    logger.info("Seeded RoutePricingInput for run_id=%s created=%s", run.id, created_rows)
    return created_rows



def compute_build_for_run(run: PricingRun) -> dict:
    """
    Build dict for run_detail.html table.
    Template expects:
      build.petrol_deemed.FOB, build.petrol_actual.FOB, etc.

    Approach:
    - ACTUAL: weighted sums from current run RoutePricingResult (per route) using
      current run RoutePricingInput.route_share_pct as weights.
    - DEEMED: weighted sums from PREVIOUS run RoutePricingResult using the SAME weights
      (i.e., this month's route share weighting, which matches the "deemed = last actual" concept).
    """
    prev_run = get_previous_run(run)

    # Pull current run shares (fuel_id, route_id) -> weight fraction# Pull CURRENT run shares (fuel_id, route_id) -> weight fraction
    shares_current = {}
    for row in RoutePricingInput.objects.filter(run=run, is_active=True, route__active=True).values("fuel_id", "route_id", "route_share_pct"):
        pct = _d(row["route_share_pct"])
        w = pct / Decimal("100") if pct else Decimal("0")
        shares_current[(row["fuel_id"], row["route_id"])] = w

    # Pull PREVIOUS run shares (deemed should follow last run's weights, not this run's)
    shares_prev = {}
    if prev_run:
        for row in RoutePricingInput.objects.filter(run=prev_run, is_active=True, route__active=True).values("fuel_id", "route_id", "route_share_pct"):
            pct = _d(row["route_share_pct"])
            w = pct / Decimal("100") if pct else Decimal("0")
            shares_prev[(row["fuel_id"], row["route_id"])] = w

    def weighted_rollup(run_obj: PricingRun, shares_map: dict, ignore_shares: bool = False) -> dict:
        """
        Returns:
          { fuel_code: {KEY: Decimal(...) , ... } }
        """
        out = {}
        if not run_obj:
            return out
        active_rpi = RoutePricingInput.objects.filter(
            run=run_obj,
            is_active=True,
            route__active=True,
            fuel_id=OuterRef("fuel_id"),
            route_id=OuterRef("route_id"),
        )

        qs = (
            RoutePricingResult.objects
            .filter(run=run_obj, route__active=True)
            .annotate(_is_active_in_run=Exists(active_rpi))
            .filter(_is_active_in_run=True)
            .values(
                "fuel__code",
                "fuel_id",
                "route_id",
                "fob_tpl",
                "storage_loss_tpl",
                "handling_tpl",
                "clearing_handling_tpl",
                "rail_tpl",
                "rail_loss_tpl",
                "rail_storage_loss_tpl",
                "railage_bt_ll_tpl",
                "road_tpl",
                "broker_commission_tpl",
                "git_ins_tpl",
                "road_loss_tpl",
                "iblc_llw_tpl",
            )
        )

        for r in qs:

            code = (r["fuel__code"] or "").upper()
            key = (r["fuel_id"], r["route_id"])
            w = Decimal("1") if ignore_shares else shares_map.get(key, Decimal("0"))

            if code not in out:
                out[code] = {
                    "FOB": Decimal("0"),
                    "RAILAGE": Decimal("0"),
                    "ROAD_FREIGHT": Decimal("0"),
                    "CLEARING_AND_HANDLING_CHARGES": Decimal("0"),
                    "BROKERS_COMMISSION": Decimal("0"),
                    "GIT_INSURANCE": Decimal("0"),
                    "FINANCE_CHARGE": Decimal("0"),
                    "LOSSES": Decimal("0"),
                    "IBLC_BT_LL": Decimal("0"),
                    "CHANGE": Decimal("0"),
                    "PERCENTAGE_CHANGE": Decimal("0"),
                }

            # Map result fields into table lines (best-effort mapping)
            out[code]["FOB"] += _d(r["fob_tpl"]) * w
            out[code]["RAILAGE"] += _d(r["rail_tpl"]) * w

            # Not yet modeled separately in RoutePricingResult; leave 0 for now
            out[code]["ROAD_FREIGHT"] += _d(r["road_tpl"]) * w

            out[code]["CLEARING_AND_HANDLING_CHARGES"] += _d(r["clearing_handling_tpl"]) * w
            out[code]["BROKERS_COMMISSION"] += _d(r["broker_commission_tpl"]) * w
            out[code]["GIT_INSURANCE"] += _d(r["git_ins_tpl"]) * w

            # Finance Charge/Com.: derive from the route input finance factor.
            # Excel-style seed view expectation for historical seeded run:
            # ((finance_factor - 1) * usd_mwk_rate * platts_fob_usd_mt / density) weighted by share
            ff = _d(r.get("finance_factor"))
            usd = _d(r.get("usd_mwk_rate"))
            fob_usd_mt = _d(r.get("platts_fob_usd_mt"))
            density = _d(r.get("density"))
            finance_charge = Decimal("0")
            if density not in (None, Decimal("0")) and ff not in (None, Decimal("0")):
                finance_charge = ((ff - Decimal("1")) * usd * fob_usd_mt) / density
            out[code]["FINANCE_CHARGE"] += finance_charge * w

            losses = (
                _d(r["storage_loss_tpl"]) +
                _d(r["rail_loss_tpl"]) +
                _d(r["rail_storage_loss_tpl"]) +
                _d(r["road_loss_tpl"])
            )
            out[code]["LOSSES"] += losses * w

            # Best-fit for "IBLC (BT/LL)" line in template:
            out[code]["IBLC_BT_LL"] += _d(r["iblc_llw_tpl"]) * w

        return out

    # DEEMED: use previous run ACTUAL weighted with previous run shares (deemed = last actual)
    deemed_roll = weighted_rollup(prev_run, shares_prev, ignore_shares=(not bool(shares_prev))) if prev_run else {}
    # ACTUAL: keep weighting by current run route_share_pct
    actual_roll = weighted_rollup(run, shares_current)

    # Prefer persisted weighted summary values from FuelWeightedResult when available.
    from er_pricing.models import PriceBuildUpResult, FuelWeightedResult

    def _attach_fwr_rollup(block: dict, fwr):
        if not fwr:
            return
        block["FOB"] = _d(getattr(fwr, "fob_tpl", 0))
        block["RAILAGE"] = _d(getattr(fwr, "railage_tpl", 0))
        block["ROAD_FREIGHT"] = _d(getattr(fwr, "road_freight_tpl", 0))
        block["CLEARING_AND_HANDLING_CHARGES"] = _d(getattr(fwr, "clearing_handling_tpl", 0))
        block["BROKERS_COMMISSION"] = _d(getattr(fwr, "broker_commission_tpl", 0))
        block["GIT_INSURANCE"] = _d(getattr(fwr, "git_insurance_tpl", 0))
        block["FINANCE_CHARGE"] = _d(getattr(fwr, "finance_charge_tpl", 0))
        block["LOSSES"] = _d(getattr(fwr, "losses_tpl", 0))
        block["IBLC_BT_LL"] = _d(getattr(fwr, "wiblc_tpl", 0))

    def _ensure_block(dct, code):
        if code not in dct:
            dct[code] = {
                'FOB': Decimal('0'), 'RAILAGE': Decimal('0'), 'ROAD_FREIGHT': Decimal('0'),
                'CLEARING_AND_HANDLING_CHARGES': Decimal('0'), 'BROKERS_COMMISSION': Decimal('0'),
                'GIT_INSURANCE': Decimal('0'), 'FINANCE_CHARGE': Decimal('0'), 'LOSSES': Decimal('0'),
                'IBLC_BT_LL': Decimal('0'), 'CHANGE': Decimal('0'), 'PERCENTAGE_CHANGE': Decimal('0'),
            }
        return dct[code]

    def _attach_pbr(block: dict, pbr):
        if not pbr:
            return
        # LEVIES / FUNDS (safe getattr: some fields may not exist yet)
        block['ENERGY_REGULATORY_LEVY'] = _d(getattr(pbr, 'energy_reg_levy_tpl', 0))
        block['ROAD_LEVY'] = _d(getattr(pbr, 'road_levy_tpl', 0))
        block['MBS_CESS'] = _d(getattr(pbr, 'mbs_cess_tpl', 0))
        block['RURAL_ELECTRIFICATION_LEVY'] = _d(getattr(pbr, 'rural_electrification_levy_tpl', 0))
        # In your model/run_build code, AC23 is stored as storage_levy_tpl (labelled SFR Levy on screen)
        block['SFR_LEVY'] = _d(getattr(pbr, 'storage_levy_tpl', 0))
        block['DISTRIBUTION_FUND'] = _d(getattr(pbr, 'distribution_margin_tpl', 0))
        block['CARBON_LEVY'] = _d(getattr(pbr, 'carbon_levy_tpl', 0))  # if field exists
        block['IBLC_RECOVERY'] = _d(getattr(pbr, 'iblc_loss_recovery_tpl', 0))
        block['UNDER_RECOVERY'] = _d(getattr(pbr, 'under_recovery_tpl', 0))  # if field exists
        block['PRICE_STABILIZATION_FUND'] = _d(getattr(pbr, 'psf_fund_tpl', 0))


        # DUTY BLOCK
        block['DUTY_FREE_PRICE'] = _d(getattr(pbr, 'duty_free_price_tpl', 0))
        block['DUTY'] = _d(getattr(pbr, 'duty_tpl', 0))
        block['EXCISE_DUTY'] = _d(getattr(pbr, 'excise_duty_tpl', 0))
        block['DUTY_PAID_PRICE'] = _d(getattr(pbr, 'duty_paid_price_tpl', 0))

        # IMPORT / MARGINS
        block['IMPORT_MARGIN'] = _d(getattr(pbr, 'import_margin_tpl', 0))
        block['IMPORTERS_PRICE'] = _d(getattr(pbr, 'importers_price_tpl', 0))
        block['GROSS_MARGIN'] = _d(getattr(pbr, 'gross_margin_tpl', 0))
        block['WHOLESALE_PRICE'] = _d(getattr(pbr, 'wholesale_price_tpl', 0))
        block['RETAIL_MARGIN'] = _d(getattr(pbr, 'retail_margin_tpl', 0))
        block['PUMP_PRICE'] = _d(getattr(pbr, 'pump_price_tpl', 0))
        block['KWACHA_PER_LITRE'] = _d(getattr(pbr, 'kwacha_per_litre', 0))
        pct = _d(getattr(pbr, 'pct_change_pump', 0))
        block['PCT_CHANGE_PUMP'] = pct * Decimal('100')


    # Attach for each fuel
    fuels = FuelProduct.objects.all()
    for fuel in fuels:
        code = (fuel.code or '').upper()
        a_block = _ensure_block(actual_roll, code)
        d_block = _ensure_block(deemed_roll, code)

        # Prefer persisted weighted actual summary from FuelWeightedResult
        fwr_actual = FuelWeightedResult.objects.filter(run=run, fuel=fuel).first()
        _attach_fwr_rollup(a_block, fwr_actual)

        # Deemed weighted summary comes from previous run according to the same carry-forward chain
        fwr_deemed = FuelWeightedResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None
        _attach_fwr_rollup(d_block, fwr_deemed)

        # DEEMED IBLC should come from the stored build result logic,
        pbr_actual = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
        _attach_pbr(a_block, pbr_actual)

        pbr_deemed = PriceBuildUpResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None
        _attach_pbr(d_block, pbr_deemed)


    def compute_change_lines(code: str, deemed: dict, actual: dict):
        # UI/Excel expectation:
        # - "Change" row should be blank
        # - "Percentage Change" row should show ((Actual - Deemed) / Deemed) * 100 in ACTUAL only
        d_iblc = _d(deemed.get("IBLC_BT_LL"))
        a_iblc = _d(actual.get("IBLC_BT_LL"))
        pct = ((a_iblc - d_iblc) / d_iblc * Decimal("100")) if d_iblc not in (None, Decimal("0")) else Decimal("0")

        deemed["CHANGE"] = ""
        actual["CHANGE"] = ""
        deemed["PERCENTAGE_CHANGE"] = ""
        actual["PERCENTAGE_CHANGE"] = pct

    def apply_price_stabilization(block: dict):
        iblc = _d(block.get("IBLC_BT_LL"))
        if not _d(block.get("PRICE_STABILIZATION_FUND")):

            block["PRICE_STABILIZATION_FUND"] = (iblc * Decimal("0.05")) if iblc else Decimal("0")



    # Ensure all fuels exist with empty dicts so template doesn't break
    def empty_block():
        return {
            "FOB": "",
            "RAILAGE": "",
            "ROAD_FREIGHT": "",
            "CLEARING_AND_HANDLING_CHARGES": "",
            "BROKERS_COMMISSION": "",
            "GIT_INSURANCE": "",
            "FINANCE_CHARGE": "",
            "LOSSES": "",
            "IBLC_BT_LL": "",
            "CHANGE": "",
            "PERCENTAGE_CHANGE": "",
            # Downstream lines exist in template; we leave blank until those engines are implemented
            "ENERGY_REGULATORY_LEVY": "",
            "ROAD_LEVY": "",
            "MBS_CESS": "",
            "RURAL_ELECTRIFICATION_LEVY": "",
            "SFR_LEVY": "",
            "DISTRIBUTION_FUND": "",
            "CARBON_LEVY": "",
            "IBLC_RECOVERY": "",
            "UNDER_RECOVERY": "",
            "PRICE_STABILIZATION_FUND": "",
            "DUTY_FREE_PRICE": "",
            "DUTY": "",
            "EXCISE_DUTY": "",
            "DUTY_PAID_PRICE": "",
            "IMPORT_MARGIN": "",
            "IMPORTERS_PRICE": "",
            "GROSS_MARGIN": "",
            "WHOLESALE_PRICE": "",
            "RETAIL_MARGIN": "",
            "PUMP_PRICE": "",
            "KWACHA_PER_LITRE": "",
            "PCT_CHANGE_PUMP": "",
        }

    def to_template_dict(block: dict) -> dict:
        """
        Convert Decimal values to string for template display; keep blanks where unknown.
        """
        out = empty_block()
        for k, v in block.items():
            if isinstance(v, Decimal):
                out[k] = str(v)
            else:
                out[k] = v
        return out

    # Prepare final per-fuel blocks
    def get_block(code: str, roll: dict) -> dict:
        return roll.get(code, {})

    petrol_deemed = get_block("PETROL", deemed_roll)
    petrol_actual = get_block("PETROL", actual_roll)
    diesel_deemed = get_block("GASOIL", deemed_roll)
    diesel_actual = get_block("GASOIL", actual_roll)
    paraffin_deemed = get_block("KEROSENE", deemed_roll)
    paraffin_actual = get_block("KEROSENE", actual_roll)

    def apply_buildup_from_pbr(run_obj: PricingRun, fuel_code: str, block: dict):
        """Overlay downstream BuildUp lines from PriceBuildUpResult onto the rollup block."""
        if not run_obj:
            return
        try:
            pbr = PriceBuildUpResult.objects.get(run=run_obj, fuel__code=fuel_code)
        except PriceBuildUpResult.DoesNotExist:
            return
        block["IBLC_BT_LL"]        = _d(getattr(pbr, "wiblc_tpl", None))
        block["DEEMED_IBLC_BT_LL"] = _d(getattr(pbr, "diblc_tpl", None))
        block["DUTY_FREE_PRICE"]    = _d(getattr(pbr, "duty_free_price_tpl", None))     # AC31
        block["DUTY"]               = _d(getattr(pbr, "duty_tpl", None))                # AC32
        block["EXCISE_DUTY"]        = _d(getattr(pbr, "excise_duty_tpl", None))         # AC33
        block["DUTY_PAID_PRICE"]    = _d(getattr(pbr, "duty_paid_price_tpl", None))     # AC34
        block["IMPORTERS_PRICE"]    = _d(getattr(pbr, "importers_price_tpl", None))     # AC37
        block["WHOLESALE_PRICE"]    = _d(getattr(pbr, "wholesale_price_tpl", None))     # AC41
        block["PUMP_PRICE"]              = _d(getattr(pbr, "pump_price_tpl", None))               # AC43
        block["KWACHA_PER_LITRE"]        = _d(getattr(pbr, "kwacha_per_litre", None))             # AC44
        block["PUMP_PRICE_MWK_L"]        = _d(getattr(pbr, "pump_price_mwk_l", None))
        block["DEEMED_PUMP_PRICE_MWK_L"] = _d(getattr(pbr, "deemed_pump_price_mwk_l", None))
        block["PCT_CHANGE_PUMP"]         = _d(getattr(pbr, "pct_change_pump", 0))


    
    def apply_user_inputs_from_bui(run_obj: PricingRun, fuel_code: str, block: dict):
        if not run_obj:
            return
        try:
            bui = BuildUpUserInput.objects.get(run=run_obj, fuel__code=fuel_code)
        except BuildUpUserInput.DoesNotExist:
            return

        field_map = {
            "ac19": "ENERGY_REGULATORY_LEVY",
            "ac20": "ROAD_LEVY",
            "ac21": "MBS_CESS",
            "ac22": "RURAL_ELECTRIFICATION_LEVY",
            "ac23": "SFR_LEVY",
            "ac24": "DISTRIBUTION_FUND",
            "ac25": "CARBON_LEVY",
            "ac26": "IBLC_RECOVERY",
            "ac27": "UNDER_RECOVERY",
            "ac36": "IMPORT_MARGIN",
            # AC38 is the Gross Margin (single-field)
            "ac38": "GROSS_MARGIN",            # Retail margin is ONLY AC42
            "ac42": "RETAIL_MARGIN",
        }

        for src, dst in field_map.items():
            val = getattr(bui, src, None)
            if val is not None:
                block[dst] = _d(val)

        # Gross Margin (single-field)
        gross = _d(getattr(bui, "ac38", None))
        if gross:
            block["GROSS_MARGIN"] = gross

# Compute change lines (based on IBLC_BT_LL)
  # Overlay ACTUAL build-up (from PriceBuildUpResult) so run_detail shows non-zero downstream lines
    apply_buildup_from_pbr(run, "PETROL", petrol_actual)
    apply_buildup_from_pbr(run, "GASOIL", diesel_actual)
    apply_buildup_from_pbr(run, "KEROSENE", paraffin_actual)

    apply_user_inputs_from_bui(run, "PETROL", petrol_actual)

    apply_user_inputs_from_bui(run, "GASOIL", diesel_actual)

    apply_user_inputs_from_bui(run, "KEROSENE", paraffin_actual)

    compute_change_lines("PETROL", petrol_deemed, petrol_actual)
    compute_change_lines("GASOIL", diesel_deemed, diesel_actual)
    compute_change_lines("KEROSENE", paraffin_deemed, paraffin_actual)

    apply_price_stabilization(petrol_deemed)
    apply_price_stabilization(petrol_actual)
    apply_price_stabilization(diesel_deemed)
    apply_price_stabilization(diesel_actual)
    apply_price_stabilization(paraffin_deemed)
    apply_price_stabilization(paraffin_actual)

    return {
        "petrol_deemed": to_template_dict(petrol_deemed),
        "petrol_actual": to_template_dict(petrol_actual),
        "diesel_deemed": to_template_dict(diesel_deemed),
        "diesel_actual": to_template_dict(diesel_actual),
        "paraffin_deemed": to_template_dict(paraffin_deemed),
        "paraffin_actual": to_template_dict(paraffin_actual),
        "prev_run": prev_run,
    }


@login_required
def home(request):
    # DEBUG_WHOAMI
    print("WHOAMI /er-pricing/ user=", getattr(request.user,"username",None), "auth=", getattr(request.user,"is_authenticated",None))
    return render(request, "er_pricing/home.html")


@login_required
def run_list(request):
    runs = PricingRun.objects.all().order_by("-run_date")
    return render(request, "er_pricing/run_list.html", {"runs": runs})


@login_required
def run_create(request):
    # Two-step flow:
    #  1) Create run + seed RoutePricingInput (all globally-active routes, is_active=True)
    #  2) Show selection UI to deactivate unwanted routes for this run (run-scoped)
    if request.method == "POST":
        action = (request.POST.get("action") or "create").strip().lower()

        # Step 2 submit: set active routes for this run
        if action == "set_routes":
            run_id = (request.POST.get("run_id") or "").strip()
            if not run_id.isdigit():
                messages.error(request, "Invalid run id.")
                return redirect("er_pricing:run_list")

            run = get_object_or_404(PricingRun, id=int(run_id))

            selected = request.POST.getlist("active_inp_ids")
            selected_ids = set()
            for x in selected:
                x = (x or "").strip()
                if x.isdigit():
                    selected_ids.add(int(x))

            # Only affect rows whose underlying Route is globally active
            qs_all = RoutePricingInput.objects.filter(run=run, route__active=True)

            # Default everything OFF, then ON for selected IDs
            qs_all.update(is_active=False)
            if selected_ids:
                qs_all.filter(id__in=list(selected_ids)).update(is_active=True)

            messages.success(request, f"Route selection saved for run {run.run_date}.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        # Step 1 submit: create run
        form = PricingRunForm(request.POST)
        if form.is_valid():
            run = form.save(commit=False)
            run.created_by = request.user
            run.status = "DRAFT"
            run.save()

            # Seed inputs using the canonical helper (sets is_active=True)
            created_rows = seed_route_inputs_for_run(run)
            messages.info(request, f"Inputs seeded: {created_rows} new rows.")

            # Build grouped data for selection UI (Fuel -> list of {route, inp})
            grouped = {"PETROL": [], "GASOIL": [], "KEROSENE": []}
            qs = (
                RoutePricingInput.objects
                .filter(run=run, route__active=True)
                .select_related("fuel", "route", "route__supplier")
                .order_by(
                    "fuel__code",
                    "route__supplier__name",
                    "route__route_name",
                    "route__port__name",
                    "route__subport__name",
                    "route__transport_mode",
                    "route__excel_column"
                )
            )
            for inp in qs:
                code = (inp.fuel.code or "").upper()
                grouped.setdefault(code, []).append({"route": inp.route, "inp": inp})

            return render(request, "er_pricing/run_route_select.html", {"run": run, "grouped": grouped})

    # GET
    form = PricingRunForm()
    return render(request, "er_pricing/run_create.html", {"form": form})

@login_required



@login_required
def buildup_inputs_all(request, run_id: int):
    """
    Reload Defaults (GLOBALS SNAPSHOT INTO RUN):

    POST does:
      1) Levies: FuelGlobalSettings.ac19-ac27 -> BuildUpUserInput.ac19-ac27 (per run+fuel)
      2) Core defaults into run snapshot:
         - ERGlobalSettings.exchange_rate_usd_mwk -> RoutePricingInput.usd_mwk_rate (all rows for run)
         - FuelGlobalSettings.density -> RoutePricingInput.density (all rows for run+fuel)
         - FuelGlobalSettings.platts_fob_usd_mt -> RoutePricingInput.platts_fob_usd_mt (all rows for run+fuel)

    GET:
      Redirect back to run detail (old manual inputs page is deprecated).
    """
    run = get_object_or_404(PricingRun, id=run_id)

    if request.method != "POST":
        messages.info(request, "This page is deprecated. Use Globals then click Reload Defaults.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    fuels = FuelProduct.objects.all().order_by("name")

    # globals
    g = ERGlobalSettings.objects.first()
    rate = g.exchange_rate_usd_mwk if g else None

    fuels_updated = 0
    route_rows_updated = 0

    for fuel in fuels:
        fg = FuelGlobalSettings.objects.filter(fuel=fuel).first()
        if not fg:
            continue

        # 1) Levies snapshot into BuildUpUserInput
        ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)
        ui.ac19 = fg.ac19
        ui.ac20 = fg.ac20
        ui.ac21 = fg.ac21
        ui.ac22 = fg.ac22
        ui.ac23 = fg.ac23
        ui.ac24 = fg.ac24
        ui.ac25 = fg.ac25
        ui.ac26 = fg.ac26
        ui.ac27 = fg.ac27
        ui.ac36 = fg.ac36
        ui.ac38 = fg.ac38
        ui.ac42 = fg.ac42

        ui.save(update_fields=["ac19","ac20","ac21","ac22","ac23","ac24","ac25","ac26","ac27","ac36","ac38","ac42"])

        # 2) Core defaults snapshot into RoutePricingInput for THIS run+fuel
        qs = RoutePricingInput.objects.filter(run=run, fuel=fuel)

        update_kwargs = {
            "density": fg.density,
            "platts_fob_usd_mt": fg.platts_fob_usd_mt,
        }
        if rate is not None:
            update_kwargs["usd_mwk_rate"] = rate

        route_rows_updated += qs.update(**update_kwargs)
        fuels_updated += 1

    if rate is None:
        messages.warning(
            request,
            "Reloaded fuel defaults + levies, but ERGlobalSettings exchange rate is missing (usd_mwk_rate not updated)."
        )
    messages.success(
        request,
        f"Reloaded defaults from globals: {fuels_updated} fuels updated; {route_rows_updated} route input rows updated."
    )
    return redirect("er_pricing:run_detail", run_id=run.id)

@login_required


@login_required
def run_board_approved(request, run_id):
    """
    Board decision gate:
    - Only when Board Approved is clicked do we allow this run ACTUALs to become next run DEEMED.
    - If not clicked, next run continues using the previous run DEEMED (engine_buildup.py now enforces this).
    """
    run = get_object_or_404(PricingRun, pk=run_id)

    # Only allow POST
    if request.method != "POST":
        return redirect("er_pricing:run_detail", run_id=run.id)

    # Safety rule: only after LOCKED (finalized internally)
    if getattr(run, "status", None) != "LOCKED":
        messages.error(request, "Run must be LOCKED before Board Approval can be recorded.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    run.board_approved = True
    run.board_approved_at = timezone.now()
    run.save(update_fields=["board_approved", "board_approved_at"])

    # Audit trail (action string is OK even if not in ACTION_CHOICES; stored as text)
    try:
        PricingRunReview.objects.create(
            run=run,
            action="BOARD_APPROVED",
            comment="Board approved",
            performed_by=request.user,
        )
    except Exception:
        # never block the operation due to audit logging
        pass

    messages.success(request, "Board Approved saved. Next run will use this run ACTUALs as DEEMED.")
    return redirect("er_pricing:run_detail", run_id=run.id)
def price_buildup(request, run_id: int):
    """
    Presentation-only "Price Build Up" page (Excel: 'Price Build Up' sheet).
    Uses already-computed values (rollups + BuildUpUserInput + PriceBuildUpResult overlays).
    Does NOT re-run calculations.
    """
    run = get_object_or_404(PricingRun, id=run_id)
    effective_date = request.GET.get("effective_date", "").strip()
    # Reuse the existing builder that already overlays:
    # - weighted rollups (FOB/RAILAGE/etc)
    # - user inputs (levies/margins)
    # - PSF (derived)
    # - PriceBuildUpResult (AC31..AC44)
    build = compute_build_for_run(run)

    # The "actual" blocks already contain everything we need for display
    fuels = [
        ("PETROL", build.get("petrol_actual", {})),
        ("GASOIL", build.get("diesel_actual", {})),
        ("KEROSENE", build.get("paraffin_actual", {})),
    ]

    # Row spec: label + key in the per-fuel block
    # (Values are in tambala per litre unless stated otherwise)
    sections = [
        ("Landed Cost Components", [
            ("FOB", "FOB"),
            ("RAILAGE", "RAILAGE"),
            ("ROAD FREIGHT", "ROAD_FREIGHT"),
            ("CLEARING AND HANDLING CHARGES", "CLEARING_AND_HANDLING_CHARGES"),
            ("FINANCE COST", "FINANCE_CHARGE"),
            ("ALLOWABLE IN-TRANSIT LOSSES", "LOSSES"),
            ("IBLC (BT/LL)", "IBLC_BT_LL"),
        ]),
        ("Levies / Funds", [
            ("ENERGY REGULATORY LEVY", "ENERGY_REGULATORY_LEVY"),
            ("ROAD LEVY", "ROAD_LEVY"),
            ("MBS CESS", "MBS_CESS"),
            ("RURAL ELECTRIFICATION LEVY", "RURAL_ELECTRIFICATION_LEVY"),
            ("SFR LEVY", "SFR_LEVY"),
            ("DISTRIBUTION FUND", "DISTRIBUTION_FUND"),
            ("CARBON TAX", "CARBON_LEVY"),
            ("IBLC LOSS RECOVERY", "IBLC_RECOVERY"),
            ("UNDER-RECOVERY", "UNDER_RECOVERY"),
            ("PRICE STABILIZATION FUND", "PRICE_STABILIZATION_FUND"),
        ]),
        ("Duty Paid Chain", [
            ("DUTY FREE PRICE", "DUTY_FREE_PRICE"),
            ("DUTY", "DUTY"),
            ("EXCISE DUTY", "EXCISE_DUTY"),
            ("DUTY PAID PRICE", "DUTY_PAID_PRICE"),
        ]),
        ("Margins & Pump", [
            ("IMPORT MARGIN", "IMPORT_MARGIN"),
            ("IMPORTERS PRICE", "IMPORTERS_PRICE"),
            ("GROSS MARGIN", "GROSS_MARGIN"),
            ("WHOLESALE PRICE", "WHOLESALE_PRICE"),
            ("RETAIL MARGIN", "RETAIL_MARGIN"),
            ("PUMP PRICE", "PUMP_PRICE"),
            ("Kwacha per litre", "KWACHA_PER_LITRE"),   # this is MWK/L (AC44)
            ("Percentage Change", "PCT_CHANGE_PUMP"),   # from PriceBuildUpResult if present
        ]),
    ]

    return render(
        request,
        "er_pricing/price_buildup.html",
        {
            "run": run,
            "reviews": run.reviews.all(),
            "fuels": fuels,
            "sections": sections,
            "effective_date": effective_date,
        },
    )


@login_required
def run_detail(request, run_id: int):
    run = get_object_or_404(PricingRun, id=run_id)
    status_map = {
        "DRAFT": "Created",
        "SUBMITTED": "Endorsed",
        "APPROVED": "Approved",
        "REJECTED": "Rejected",
        "LOCKED": "Final",
    }
    run_status_label = status_map.get(run.status, run.status)

    is_endorser = request.user.is_superuser or request.user.groups.filter(name="ER_PRICING_ENDORSER").exists()
    is_approver = request.user.is_superuser or request.user.groups.filter(name="ER_PRICING_APPROVER").exists()
    is_creator  = request.user.is_superuser or request.user.groups.filter(name="ER_PRICING_CREATOR").exists()


    fuels = FuelProduct.objects.all().order_by("name")

    fuel_cards = []
    for f in fuels:
        routes_count = Route.objects.filter(fuel=f, active=True).count()
        inputs_count = RoutePricingInput.objects.filter(run=run, fuel=f).count()
        fuel_cards.append(
            {"fuel": f, "routes_count": routes_count, "inputs_count": inputs_count}
        )

    build = compute_build_for_run(run)

    return render(
        request,
        "er_pricing/run_detail.html",
        {"run": run,
            "reviews": run.reviews.all(),
         "run_status_label": run_status_label,
         "is_endorser": is_endorser,
         "is_approver": is_approver,
         "is_creator": is_creator, "fuel_cards": fuel_cards, "build": build},
    )




def _preview_attach_inputs(rows, fuel):
    """
    Attach calculated preview values to each row dict (row[preview]).
    Returns a list of tuples: [(key, label), ...] used by the template.
    """
    import importlib

    fc = (getattr(fuel, "code", "") or "").upper()
    if fc in ("PMS", "PETROL"):
        kind = "petrol"
    elif fc in ("AGO", "DIESEL", "GASOIL"):
        kind = "gasoil"
    else:
        kind = "kerosene"

    mod = importlib.import_module(f"er_pricing.engine_{kind}")
    prefix = kind
    fn = {
        "fob_port_usd_mt":       ("FOB Port (USD/MT)",              f"{prefix}_AA10_fob_port_usd_mt"),
        "fob_tpl":               ("FOB (TPL)",                      f"{prefix}_AA16_fob_tpl"),

        "storage_loss_mbeya_tpl":("Storage loss (tpl)-Mbeya",       f"{prefix}_AA18_storage_loss_tpl"),
        "handling_tpl":          ("Handling (TPL) - Mbeya",         f"{prefix}_AA20_handling_tpl"),
        "rail_tpl":              ("Rail (TPL)",                     f"{prefix}_AA22_rail_tpl"),

        "railage_bt_ll_tpl":     ("Railage BT-LL (TPL)",            f"{prefix}_AA25_railage_bt_ll_tpl"),
        "rail_loss_tpl":         ("Rail Loss (TPL)",                f"{prefix}_AA27_rail_loss_tpl"),

        "storage_loss_other_tpl":("Storage loss (tpl) - Other",     f"{prefix}_AA29_storage_loss_tpl"),
        "handling_other_tpl":    ("Handling (TPL) - Other",         f"{prefix}_AA31_handling2_tpl"),

        "broker_commission_tpl": ("Broker Comm. (TPL)",             f"{prefix}_AA38_broker_commission_tpl"),
        "git_ins_tpl":           ("GIT/INS (TPL)",                  f"{prefix}_AA39_git_ins_tpl"),
        "duty_tpl_calc":         ("Duty (TPL)",                     f"{prefix}_AA41_duty_tpl_calc"),
        "excise_duty_tpl_calc":  ("Excise Duty (TPL)",              f"{prefix}_AA42_excise_duty_tpl_calc"),
        "road_loss_tpl":         ("Road Loss (TPL)",                f"{prefix}_AA43_road_loss_tpl"),
        "iblc_llw_tpl":          ("IBLC Lilongwe (TPL)",            f"{prefix}_AA44_iblc_llw_tpl"),
        "psf_revenue_tpl":       ("PSF Revenue (TPL)",              f"{prefix}_AA47_psf_revenue_tpl"),
    }

    # Fuel-specific overrides
    if kind == "petrol":
        fn["road_loss_tpl"] = ("Road Loss (TPL)", f"{prefix}_AA43_road_loss_tpl_partial")
        fn["iblc_llw_tpl"]  = ("IBLC Lilongwe (TPL)",  f"{prefix}_AA44_iblc_llw_tpl_partial")

    if kind == "gasoil":
        fn["iblc_llw_tpl"]  = ("IBLC Lilongwe (TPL)",  f"{prefix}_AA44_iblc_llw_tpl")

    if kind == "kerosene":
        fn["storage_loss_other_tpl"] = ("Storage loss (tpl) - Other", f"{prefix}_AA29_storage_loss2_tpl")

    order = [
        "fob_port_usd_mt",
        "fob_tpl",
        "storage_loss_mbeya_tpl",
        "handling_tpl",
        "rail_tpl",
        "railage_bt_ll_tpl",
        "rail_loss_tpl",
        "storage_loss_other_tpl",
        "handling_other_tpl",
        "broker_commission_tpl",
        "git_ins_tpl",
        "road_loss_tpl",
        "duty_tpl_calc",
        "excise_duty_tpl_calc",
        "iblc_llw_tpl",
        "psf_revenue_tpl",
    ]

    fields = [(k, fn[k][0], fn[k][1]) for k in order]
    for row in rows:
        inp = row["inp"]
        row["preview"] = {}
        for key, label, fname in fields:
            try:
                if fname is None:
                    row["preview"][key] = None
                else:
                    row["preview"][key] = getattr(mod, fname)(inp)
            except Exception as e:
                row["preview"][key] = f"ERR: {type(e).__name__}: {e}"

    return [(k, label) for (k, label, _) in fields]


def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    """
    Restore negotiated defaults into RoutePricingInput.

    Canonical source of truth = MACHINE KEYS only.
    If a machine key is missing/zero, we may recover from a legacy label key,
    then immediately write that recovered value back into the machine key.
    """
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from", "-created_at").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from", "-created_at").first()
    if ns is None:
        return 0

    KEYMAP = {
        "ex_tank_margin_usd_mt": "ex_tank_margin_usd_mt",
        "storage_loss_pct": "storage_loss_pct",
        "storage_loss_mbeya_pct": "storage_loss_mbeya_pct",
        "handling_usd_m3": "handling_usd_m3",
        "handling_other_usd_m3": "handling_other_usd_m3",
        "rail_usd_tonne": "rail_usd_tonne",
        "railage_chil_chpk_tpl": "railage_chil_chpk_tpl",
        "railage_bt_ll_mk_tonne": "railage_bt_ll_mk_tonne",
        "road_forex_usd_m3": "road_forex_usd_m3",
        "road_tpl": "road_tpl",
        "clearing_handling_tpl": "clearing_handling_tpl",
        "rail_loss_pct": "rail_loss_pct",
        "road_loss_pct": "road_loss_pct",
        "git_pct_main": "git_pct_main",
        "git_pct_tax": "git_pct_tax",
        "broker_commission_pct": "broker_commission_pct",
        "route_share_pct": "route_share_pct",
        "deemed_iblc_tpl": "deemed_iblc_tpl",
    }

    LEGACY_LABEL_MAP = {
        "ex_tank_margin_usd_mt": "Ex-Tank Margin",
        "storage_loss_mbeya_pct": "Storage loss (%)",
        "storage_loss_pct": "Storage loss (%)",
        "handling_usd_m3": "Handling (US$/M3) - Mbeya",
        "handling_other_usd_m3": "Handling (US$/M3) - Other",
        "rail_usd_tonne": "RAIL US$ Tonne",
        "railage_chil_chpk_tpl": "Railage (Chil-Chpk) (tpl)",
        "railage_bt_ll_mk_tonne": "Railage (BT-LL) (MK/tonne)",
        "road_forex_usd_m3": "Road (forex)",
        "road_tpl": "Road (tpl)",
        "clearing_handling_tpl": "Clearing Charge(tpl)",
        "rail_loss_pct": "Rail loss (%)",
        "road_loss_pct": "ROAD loss (%) *",
        "git_pct_main": "GIT Ins(tpl) %age 1",
        "git_pct_tax": "GIT Ins(tpl) %age 2",
        "broker_commission_pct": "Broker Commission (%)",
        "route_share_pct": "ROUTE SHARE",
        "deemed_iblc_tpl": "DEEMED IBLC LILONGWE",
    }

    raw_rows = list(
        RouteNegotiatedValue.objects.filter(
            negotiation_set=ns,
            route__fuel=fuel,
        ).order_by("route_id", "id")
    )

    vals = {}
    for obj in raw_rows:
        rid = int(obj.route_id)
        vals.setdefault(rid, {})
        vals[rid].setdefault(obj.key, []).append(obj)

    def _non_zero_decimal(value):
        try:
            return Decimal(str(value or 0)) != Decimal("0")
        except Exception:
            return False

    qs = RoutePricingInput.objects.filter(run=run, fuel=fuel)
    updated = 0

    for row in qs:
        route_map = vals.get(row.route_id, {})
        if not route_map:
            continue

        dirty = []

        for key, field in KEYMAP.items():
            if not hasattr(row, field):
                continue

            machine_rows = route_map.get(key, [])
            chosen = machine_rows[-1] if machine_rows else None

            if chosen is None:
                legacy_key = LEGACY_LABEL_MAP.get(key)
                legacy_rows = route_map.get(legacy_key, []) if legacy_key else []
                legacy_non_zero = [x for x in legacy_rows if _non_zero_decimal(x.value)]
                legacy = legacy_non_zero[-1] if legacy_non_zero else None

                if legacy is not None:
                    chosen, _ = RouteNegotiatedValue.objects.update_or_create(
                        negotiation_set=ns,
                        route_id=row.route_id,
                        key=key,
                        defaults={"value": legacy.value},
                    )
                    route_map.setdefault(key, [])
                    if chosen not in route_map[key]:
                        route_map[key].append(chosen)

            if chosen is None:
                continue

            new_val = chosen.value
            cur_val = getattr(row, field, None)

            if cur_val != new_val:
                setattr(row, field, new_val)
                dirty.append(field)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated

def inputs_edit(request, run_id: int, fuel_code: str):
    run = get_object_or_404(PricingRun, id=run_id)
    fuel = get_object_or_404(FuelProduct, code=fuel_code.upper())

    # Filter: default shows only routes active in THIS run.
    # Add ?show=all to include run-inactive routes for toggling/inspection.
    show_all = (request.GET.get("show") == "all")

    base_inp_qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route")
    if not show_all:
        base_inp_qs = base_inp_qs.filter(is_active=True)

    # Only globally-active routes are eligible to appear (global master switch)
    base_inp_qs = base_inp_qs.filter(route__active=True)

    # Deterministic ordering
    base_inp_qs = base_inp_qs.order_by(
        "route__supplier__name",
        "route__route_name",
        "route__port__name",
        "route__subport__name",
        "route__transport_mode",
        "route__excel_column"
    )

    editable_fields = [
        "ex_tank_margin_usd_mt",
        "storage_loss_mbeya_pct",
        "handling_usd_m3",
        "handling_other_usd_m3",
        "rail_usd_tonne",
        "railage_chil_chpk_tpl",
        "railage_bt_ll_mk_tonne",
        "rail_loss_pct",
        "storage_loss_pct",
        "road_forex_usd_m3",
        "road_tpl",
        "clearing_handling_tpl",
        "road_loss_pct",
        "git_pct_main",
        "git_pct_tax",
        "broker_commission_pct",
        "route_share_pct",
        "deemed_iblc_tpl",
    ]

    status_norm = (run.status or "").strip().upper()

    if request.method == "POST" and status_norm in ("LOCKED", "REJECTED"):
        messages.error(request, "Run is locked/read-only. No further changes allowed.")
        qs = "?show=all" if show_all else ""
        return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")

    if request.method == "POST":
        action = (request.POST.get("action") or "save").strip().lower()

        # Toggle a single RoutePricingInput active/inactive for THIS run+fuel
        if action == "toggle":
            inp_id = (request.POST.get("inp_id") or "").strip()
            if not inp_id.isdigit():
                messages.error(request, "Toggle failed: invalid row id.")
                qs = "?show=all" if show_all else ""
                return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")

            inp = get_object_or_404(RoutePricingInput, id=int(inp_id), run=run, fuel=fuel)

            if not inp.route.active:
                messages.error(request, "Cannot activate this route because it is globally inactive.")
            else:
                inp.is_active = not inp.is_active
                inp.save(update_fields=["is_active"])
                state = "ACTIVE" if inp.is_active else "INACTIVE"
                messages.success(
                    request,
                    f"Route {inp.route.excel_column} ({inp.route.route_name}) set to {state} for this run."
                )

            qs = "?show=all" if show_all else ""
            return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")

        if action == "defaults":
            # Reload Defaults: globals snapshot then negotiated defaults
            created_rows = seed_route_inputs_for_run(run)
            fuels = FuelProduct.objects.all().order_by("name")
            g = ERGlobalSettings.objects.first()
            rate = g.exchange_rate_usd_mwk if g else None

            fuels_updated = 0
            route_rows_updated = 0

            for fx in fuels:
                fg = FuelGlobalSettings.objects.filter(fuel=fx).first()
                if not fg:
                    continue

                # 1) Levies snapshot into BuildUpUserInput
                ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fx)
                ui.ac19 = fg.ac19
                ui.ac20 = fg.ac20
                ui.ac21 = fg.ac21
                ui.ac22 = fg.ac22
                ui.ac23 = fg.ac23
                ui.ac24 = fg.ac24
                ui.ac25 = fg.ac25
                ui.ac26 = fg.ac26
                ui.ac27 = fg.ac27
                ui.save(update_fields=["ac19","ac20","ac21","ac22","ac23","ac24","ac25","ac26","ac27"])

                # 2) Core defaults snapshot into RoutePricingInput (run+fuel) -- ACTIVE ONLY (safe)
                qs = RoutePricingInput.objects.filter(run=run, fuel=fx, is_active=True)
                update_kwargs = {
                    "density": fg.density,
                    "platts_fob_usd_mt": fg.platts_fob_usd_mt,
                }
                if rate is not None:
                    update_kwargs["usd_mwk_rate"] = rate

                route_rows_updated += qs.update(**update_kwargs)
                fuels_updated += 1

            # 3) Negotiated defaults (fills blanks/zeros only; skips user_modified=True)
            negotiated_total = 0
            for fx in fuels:
                negotiated_total += apply_negotiated_defaults(run, fx)

            if rate is None:
                messages.warning(
                    request,
                    "Reloaded fuel defaults + levies, but ERGlobalSettings exchange rate is missing (usd_mwk_rate not updated)."
                )
            messages.success(
                request,
                f"Reloaded defaults: created {created_rows} new route rows; globals snapshot updated {fuels_updated} fuels / {route_rows_updated} active rows; negotiated defaults applied to {negotiated_total} routes."
            )
            return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)

        check_mode = (action == "check")
        ok = True
        row_objs = []

        for inp in base_inp_qs:
            r = inp.route
            touched = False
            prefix = f"r_{inp.id}_"

            for f in editable_fields:
                key = prefix + f
                if key not in request.POST:
                    continue

                raw = (request.POST.get(key) or "").strip().replace(",", "")
                if raw == "":
                    continue

                try:
                    setattr(inp, f, Decimal(raw))
                    touched = True
                except (InvalidOperation, ValueError):
                    ok = False
                    messages.error(
                        request,
                        f"Invalid number for {r.excel_column} ({r.route_name}) field: {f}",
                    )
                    break

            if not ok:
                break

            if not check_mode:
                if touched:
                    inp.user_modified = True
                fields_to_update = (editable_fields + ["user_modified"]) if touched else editable_fields
                inp.save(update_fields=fields_to_update)

            row_objs.append({"route": r, "inp": inp})

        if ok:
            if check_mode:
                preview_fields = _preview_attach_inputs(row_objs, fuel)
                messages.success(request, f"Preview calculated for {fuel.name}.")
                return render(request, "er_pricing/inputs_edit.html", {
                    "run": run,
                    "reviews": run.reviews.all(),
                    "fuel": fuel,
                    "rows": row_objs,
                    "editable_fields": editable_fields,
                    "preview_fields": preview_fields,
                    "field_labels": FIELD_LABELS,
                    "show_all": show_all,
                })
            else:
                messages.success(request, f"Saved inputs for {fuel.name}.")
                return redirect("er_pricing:run_detail", run_id=run.id)

    try:
        fg = FuelGlobalSettings.objects.filter( fuel=fuel).first()
        eg = ERGlobalSettings.objects.first()

        if fg:
            update_kwargs = {
                "density": fg.density,
                "platts_fob_usd_mt": fg.platts_fob_usd_mt,
            }

            if eg and eg.usd_mwk_rate is not None:
                update_kwargs["usd_mwk_rate"] = eg.usd_mwk_rate

            RoutePricingInput.objects.filter(
                run=run,
                fuel=fuel,
                is_active=True
            ).update(**update_kwargs)

        apply_negotiated_defaults(run, fuel)

    except Exception as e:
        logger.exception(
            "AUTO REFRESH failed in inputs_edit for run=%s fuel=%s: %s",
            run.id, fuel.code, e
        )
    base_inp_qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route")

    if not show_all:
        base_inp_qs = base_inp_qs.filter(is_active=True)

    base_inp_qs = base_inp_qs.filter(route__active=True).order_by(
        "route__supplier__name",
        "route__route_name",
        "route__port__name",
        "route__subport__name",
        "route__transport_mode",
        "route__excel_column"
    )

    rows = [{"route": inp.route, "inp": inp} for inp in base_inp_qs]

    return render(request, "er_pricing/inputs_edit.html", {
        "run": run,
        "reviews": run.reviews.all(),
        "fuel": fuel,
        "rows": rows,
        "editable_fields": editable_fields,
        "field_labels": FIELD_LABELS,
        "show_all": show_all,
    })



def copy_deemed_iblc_from_previous_run(run: PricingRun):
    """
    OPTIONAL helper:
    Copies previous run RoutePricingResult.iblc_llw_tpl into current run RoutePricingInput.deemed_iblc_tpl.

    Note: run_detail table now pulls deemed directly from previous RoutePricingResult,
    so this is not required for display; keep only if your engines rely on deemed_iblc_tpl.
    """
    prev_run = get_previous_run(run)
    if not prev_run:
        logger.info("No previous run found; deemed IBLC not copied.")
        return None

    prev_map = {}
    prev_qs = RoutePricingResult.objects.filter(run=prev_run).values(
        "fuel_id", "route_id", "iblc_llw_tpl"
    )
    for row in prev_qs:
        prev_map[(row["fuel_id"], row["route_id"])] = row["iblc_llw_tpl"] or Decimal("0")

    inputs = RoutePricingInput.objects.filter(run=run)
    updated = 0
    for inp in inputs:
        key = (inp.fuel_id, inp.route_id)
        if key in prev_map:
            inp.deemed_iblc_tpl = prev_map[key]
            inp.save(update_fields=["deemed_iblc_tpl"])
            updated += 1

    logger.info(
        "Copied deemed IBLC for %s inputs from previous run %s (%s).",
        updated,
        prev_run.id,
        prev_run.run_date,
    )
    return prev_run


@login_required
def run_build(request, run_id: int):
    """
    RUN: compute route-level outputs for all fuels and persist to RoutePricingResult.
    """
    if request.method != "POST":
        return redirect("er_pricing:run_detail", run_id=run_id)

    run = get_object_or_404(PricingRun, id=run_id)
    # Safety: ensure inputs exist for all fuels/routes (self-heal)
    seed_route_inputs_for_run(run)
    # Safety: ensure inputs exist for all fuels/routes (self-heal)
    # If you want deemed_iblc_tpl filled for engine usage:
    copy_deemed_iblc_from_previous_run(run)

    logger.info("RUN started for run_id=%s status=%s", run_id, run.status)

    # Engines
    from .engine_petrol import (
        petrol_AA16_fob_tpl,
        petrol_AA18_storage_loss_tpl,
        petrol_AA20_handling_tpl,
        petrol_AA22_rail_tpl,
        petrol_AA25_railage_bt_ll_tpl,
        petrol_AA27_rail_loss_tpl,
        petrol_AA38_broker_commission_tpl,
        petrol_AA39_git_ins_tpl,
        petrol_AA43_road_loss_tpl_partial,
        petrol_AA44_iblc_llw_tpl_partial,
        petrol_AA47_psf_revenue_tpl,
    )
    from .engine_gasoil import (
        gasoil_AA16_fob_tpl,
        gasoil_AA18_storage_loss_tpl,
        gasoil_AA20_handling_tpl,
        gasoil_AA22_rail_tpl,
        gasoil_AA25_railage_bt_ll_tpl,
        gasoil_AA27_rail_loss_tpl,
        gasoil_AA38_broker_commission_tpl,
        gasoil_AA39_git_ins_tpl,
        gasoil_AA43_road_loss_tpl,
        gasoil_AA44_iblc_llw_tpl_partial,
        gasoil_AA47_psf_revenue_tpl,
    )
    from .engine_kerosene import (
        kerosene_AA16_fob_tpl,
        kerosene_AA18_storage_loss_tpl,
        kerosene_AA20_handling_tpl,
        kerosene_AA22_rail_tpl,
        kerosene_AA25_railage_bt_ll_tpl,
        kerosene_AA27_rail_loss_tpl,
        kerosene_AA38_broker_commission_tpl,
        kerosene_AA39_git_ins_tpl,
        kerosene_AA43_road_loss_tpl,
        kerosene_AA44_iblc_llw_tpl,
        kerosene_AA47_psf_revenue_tpl,
    )

    def upsert_result(run_obj, fuel_obj, route_obj, vals: dict):
        obj, _ = RoutePricingResult.objects.get_or_create(
            run=run_obj, fuel=fuel_obj, route=route_obj
        )
        for k, v in vals.items():
            setattr(obj, k, v)
        obj.save()

    fuels = FuelProduct.objects.all().order_by("code")

    for fuel in fuels:
        routes = Route.objects.filter(fuel=fuel, active=True).order_by(
            "supplier__name",
            "route_name",
            "port__name",
            "subport__name",
            "transport_mode",
            "excel_column"
        )
        logger.info("RUN fuel=%s routes=%s", fuel.code, routes.count())

        for r in routes:
            try:
                inp = RoutePricingInput.objects.get(run=run, fuel=fuel, route=r)
            except RoutePricingInput.DoesNotExist:
                continue

            code = (fuel.code or "").upper()

            if code == "PETROL":
                iblc = petrol_AA44_iblc_llw_tpl_partial(inp)
                psf = petrol_AA47_psf_revenue_tpl(inp)
                upsert_result(
                    run,
                    fuel,
                    r,
                    {
                        "fob_tpl": petrol_AA16_fob_tpl(inp),
                        "storage_loss_tpl": petrol_AA18_storage_loss_tpl(inp),
                        "handling_tpl": petrol_AA20_handling_tpl(inp),
                        "rail_tpl": petrol_AA22_rail_tpl(inp),
                        "railage_bt_ll_tpl": petrol_AA25_railage_bt_ll_tpl(inp),
                        "rail_loss_tpl": petrol_AA27_rail_loss_tpl(inp),
                                                "road_tpl": _d(inp.road_tpl),
                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
"broker_commission_tpl": petrol_AA38_broker_commission_tpl(inp),
                        "git_ins_tpl": petrol_AA39_git_ins_tpl(inp),
                        "road_loss_tpl": petrol_AA43_road_loss_tpl_partial(inp),
                        "iblc_llw_tpl": iblc,
                        "psf_revenue_tpl": psf,
                    },
                )

            elif code == "GASOIL":
                iblc = gasoil_AA44_iblc_llw_tpl_partial(inp)
                psf = gasoil_AA47_psf_revenue_tpl(inp)
                upsert_result(
                    run,
                    fuel,
                    r,
                    {
                        "fob_tpl": gasoil_AA16_fob_tpl(inp),
                        "storage_loss_tpl": gasoil_AA18_storage_loss_tpl(inp),
                        "handling_tpl": gasoil_AA20_handling_tpl(inp),
                        "rail_tpl": gasoil_AA22_rail_tpl(inp),
                        "railage_bt_ll_tpl": gasoil_AA25_railage_bt_ll_tpl(inp),
                        "rail_loss_tpl": gasoil_AA27_rail_loss_tpl(inp),
                                                "road_tpl": _d(inp.road_tpl),
                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
"broker_commission_tpl": gasoil_AA38_broker_commission_tpl(inp),
                        "git_ins_tpl": gasoil_AA39_git_ins_tpl(inp),
                        "road_loss_tpl": gasoil_AA43_road_loss_tpl(inp),
                        "iblc_llw_tpl": iblc,
                        "psf_revenue_tpl": psf,
                    },
                )

            elif code == "KEROSENE":
                iblc = kerosene_AA44_iblc_llw_tpl(inp)
                psf = kerosene_AA47_psf_revenue_tpl(inp)
                upsert_result(
                    run,
                    fuel,
                    r,
                    {
                        "fob_tpl": kerosene_AA16_fob_tpl(inp),
                        "storage_loss_tpl": kerosene_AA18_storage_loss_tpl(inp),
                        "handling_tpl": kerosene_AA20_handling_tpl(inp),
                        "rail_tpl": kerosene_AA22_rail_tpl(inp),
                        "railage_bt_ll_tpl": kerosene_AA25_railage_bt_ll_tpl(inp),
                        "rail_loss_tpl": kerosene_AA27_rail_loss_tpl(inp),
                                                "road_tpl": _d(inp.road_tpl),
                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),
"broker_commission_tpl": kerosene_AA38_broker_commission_tpl(inp),
                        "git_ins_tpl": kerosene_AA39_git_ins_tpl(inp),
                        "road_loss_tpl": kerosene_AA43_road_loss_tpl(inp),
                        "iblc_llw_tpl": iblc,
                        "psf_revenue_tpl": psf,
                    },
                )


    # After route-level outputs, compute weighted IBLC + full price build-up outputs.
    from er_pricing.engine_buildup import build_fuel_buildup_for_run
    
    for fuel in fuels:
        # Delegate weighted IBLC + build-up persistence to the engine
        fwr, pbr = build_fuel_buildup_for_run(run, fuel, {})
        pbr.wiblc_tpl = fwr.wiblc_tpl
        pbr.diblc_tpl = fwr.diblc_tpl
        pbr.save(update_fields=["wiblc_tpl", "diblc_tpl"])

    _notify_endorsers_run_built(run)
    messages.success(request, "RUN completed: route-level + weighted IBLC + price build-up calculated and saved.")
    logger.info("RUN completed for run_id=%s status=%s", run_id, run.status)

    return redirect("er_pricing:run_detail", run_id=run.id)


@login_required
def run_export_pdf(request, run_id: int):
    """
    Export the same "Price Build Up" table (as shown in price_buildup.html) to PDF.
    Portrait A4.
    """
    run = get_object_or_404(PricingRun, id=run_id)
    effective_date = (request.GET.get("effective_date") or "").strip()

    # Reuse the SAME build data used by the HTML page
    build = compute_build_for_run(run)
    fuels = [
        ("PETROL", build.get("petrol_actual", {})),
        ("GASOIL", build.get("diesel_actual", {})),
        ("KEROSENE", build.get("paraffin_actual", {})),
    ]
    sections = [
        ("Landed Cost Components", [
            ("FOB", "FOB"),
            ("RAILAGE", "RAILAGE"),
            ("ROAD FREIGHT", "ROAD_FREIGHT"),
            ("CLEARING AND HANDLING CHARGES", "CLEARING_AND_HANDLING_CHARGES"),
            ("FINANCE COST", "FINANCE_CHARGE"),
            ("ALLOWABLE IN-TRANSIT LOSSES", "LOSSES"),
            ("IBLC (BT/LL)", "IBLC_BT_LL"),
        ]),
        ("Levies / Funds", [
            ("ENERGY REGULATORY LEVY", "ENERGY_REGULATORY_LEVY"),
            ("ROAD LEVY", "ROAD_LEVY"),
            ("MBS CESS", "MBS_CESS"),
            ("RURAL ELECTRIFICATION LEVY", "RURAL_ELECTRIFICATION_LEVY"),
            ("SFR LEVY", "SFR_LEVY"),
            ("DISTRIBUTION FUND", "DISTRIBUTION_FUND"),
            ("CARBON TAX", "CARBON_LEVY"),
            ("IBLC LOSS RECOVERY", "IBLC_RECOVERY"),
            ("UNDER-RECOVERY", "UNDER_RECOVERY"),
            ("PRICE STABILIZATION FUND", "PRICE_STABILIZATION_FUND"),
        ]),
        ("Duty Paid Chain", [
            ("DUTY FREE PRICE", "DUTY_FREE_PRICE"),
            ("DUTY", "DUTY"),
            ("EXCISE DUTY", "EXCISE_DUTY"),
            ("DUTY PAID PRICE", "DUTY_PAID_PRICE"),
        ]),
        ("Margins & Pump", [
            ("IMPORT MARGIN", "IMPORT_MARGIN"),
            ("IMPORTERS PRICE", "IMPORTERS_PRICE"),
            ("GROSS MARGIN", "GROSS_MARGIN"),
            ("WHOLESALE PRICE", "WHOLESALE_PRICE"),
            ("RETAIL MARGIN", "RETAIL_MARGIN"),
            ("PUMP PRICE", "PUMP_PRICE"),
            ("Kwacha per litre", "KWACHA_PER_LITRE"),
            ("Percentage Change", "PCT_CHANGE_PUMP"),
        ]),
    ]

    # --- ReportLab (Portrait A4) ---
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    def fmt(v):
        if v is None or v == "":
            return "-"
        try:
            return f"{float(v):,.2f}"
        except Exception:
            return str(v)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,                 # portrait
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=24 * mm,
        title=f"pricing_run_{run.id}",
    )

    styles = getSampleStyleSheet()
    story = []

    from reportlab.platypus import Image, Spacer, Paragraph
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER

    # --- LOGO ---
    logo_path = "/app/static/core/img/LOGO.png"
    logo = Image(logo_path, width=1.2*inch, height=1.2*inch)
    logo.hAlign = "CENTER"
    story.append(logo)

    story.append(Spacer(1, 12))

    # --- MAIN TITLE ---
    title_style = styles["Title"]
    title_style.alignment = TA_CENTER
    story.append(Paragraph("Petroleum Products Price Build Up in Malawi", title_style))

    story.append(Spacer(1, 8))

    # --- METADATA STYLE ---
    meta_style = ParagraphStyle(
        "MetaStyle",
        parent=styles["Normal"],
        fontSize=12,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.black,
    )

    eff = effective_date or (run.run_date.strftime("%Y-%m-%d") if run.run_date else "")

    story.append(Paragraph(f"Run #{run.id} • {run.run_date} • Status: {run.status}", meta_style))

    if eff:
        story.append(Paragraph(f"Effective date (for printing): {eff}", meta_style))

    story.append(Paragraph("(Given in tambala per litre)", meta_style))

    story.append(Spacer(1, 20))

    # Build the table data
    header = ["ITEM"] + [fc for (fc, _block) in fuels]
    data = [header]

    for section_title, rows in sections:
        # Section row
        data.append([section_title, "", "", ""])
        # Rows
        for label, key in rows:
            row = [label]
            for _fuel_code, block in fuels:
                row.append(fmt(block.get(key)))
            data.append(row)

        # spacer row
        data.append(["", "", "", ""])

    # Column widths: big ITEM col + 3 equal cols
    page_w, _page_h = A4
    usable_w = page_w - doc.leftMargin - doc.rightMargin
    col0 = usable_w * 0.52
    col_other = (usable_w - col0) / 3.0
    col_widths = [col0, col_other, col_other, col_other]

    t = Table(data, colWidths=col_widths, repeatRows=1)
    
    t.setStyle(TableStyle([
        # Header
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e79")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (1, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),

        # Body
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 1), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
    ]))
    # ---- Force table to fit on ONE page (ReportLab Table has no .scale()) ----
    available_height = A4[1] - doc.topMargin - doc.bottomMargin - 260  # space for header/footer

    # First wrap calculates the natural height and populates _rowHeights
    _w, _h = t.wrap(usable_w, available_height)

    if _h > available_height and getattr(t, "_rowHeights", None):
        factor = available_height / _h

        # 1) shrink row heights (safe: all numeric after wrap)
        t._rowHeights = [h * factor for h in t._rowHeights]

        # 2) shrink font sizes slightly to prevent clipping
        from reportlab.platypus.tables import TableStyle

        base_font = 8
        new_font = max(6, int(round(base_font * factor)))

        t.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), new_font),
            ("LEADING",  (0, 0), (-1, -1), new_font + 1),
        ]))

        # Re-wrap after adjustments
        t.wrap(usable_w, available_height)
    # ------------------------------------------------------------------------ 

    # Make section rows bold + tinted, and span across all columns
    row_idx = 1
    for section_title, rows in sections:
        t.setStyle(TableStyle([
            ("SPAN", (0, row_idx), (-1, row_idx)),
            ("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#e6eef7")),
            ("FONTNAME", (0, row_idx), (-1, row_idx), "Helvetica-Bold"),
            ("ALIGN", (0, row_idx), (-1, row_idx), "LEFT"),
        ]))
        # section row + len(rows) rows + spacer row
        row_idx += 1 + len(rows) + 1

    story.append(t)

    def _footer(canvas, doc_):
        canvas.saveState()

        page_w, page_h = A4
        x_left = doc_.leftMargin
        x_right = page_w - doc_.rightMargin

        # thin separator line above footer
        y_line = doc_.bottomMargin - 10 * mm
        canvas.setStrokeColor(colors.lightgrey)
        canvas.setLineWidth(0.6)
        canvas.line(x_left, y_line, x_right, y_line)

        # footer text (NO approval lines)
        canvas.setFont("Helvetica", 8)
        footer_left = "Malawi Energy Regulatory Authority (MERA) — ER Pricing Module"
        generated = f"Generated: {eff}" if eff else "Generated by MERA MIS"
        canvas.setFillColor(colors.grey)

        canvas.drawString(x_left, y_line - 6 * mm, footer_left)
        canvas.drawRightString(
            x_right,
            y_line - 6 * mm,
            f"{generated}  •  Page {canvas.getPageNumber()}",
        )

        canvas.restoreState()
    # --- Page Decoration: Border + Footer ---
    def decorate_page(canvas, doc):
        from reportlab.lib.units import inch
        width, height = A4

        canvas.saveState()

        # Draw border
        border_margin = min(doc.leftMargin, doc.topMargin) * 0.9
        canvas.setLineWidth(1)
        canvas.rect(
            border_margin,
            border_margin,
            width - 2 * border_margin,
            height - 2 * border_margin
        )

        canvas.restoreState()

        # Call existing footer
        _footer(canvas, doc)
    doc.build(story, onFirstPage=decorate_page, onLaterPages=decorate_page)
    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="pricing_run_{run.id}.pdf"'
    return response



# ==============================
# WORKFLOW STATUS TRANSITIONS
# ==============================

from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.mail import send_mail
from core.models import EmailQueue
import logging

def _user_in_group(user, group_name: str) -> bool:
    return user.is_authenticated and user.groups.filter(name=group_name).exists()

def _is_auditor(user) -> bool:
    return user.is_authenticated and user.groups.filter(name="AUDITORS").exists()

notify_logger = logging.getLogger(__name__)

def _group_emails(group_name: str) -> list[str]:
    User = get_user_model()
    emails = []
    for user in User.objects.filter(groups__name=group_name, is_active=True).distinct():
        email = (getattr(user, "email", "") or "").strip()
        if email:
            emails.append(email)
    return sorted(set(emails))

def _safe_send_workflow_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([r.strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    try:
        EmailQueue.objects.create(
            subject=subject,
            body=body,
            recipients=",".join(recipients),
            status="PENDING",
        )
    except Exception:
        notify_logger.exception("Failed to queue workflow email: %s", subject)

def _notify_endorsers_run_built(request, run) -> None:
    recipients = _group_emails("ER_PRICING_ENDORSER")
    if not recipients:
        return

    link = request.build_absolute_uri(
        reverse("er_pricing:run_detail", args=[run.id])
    )

    subject = f"[MERA MIS] Action Required: ER Pricing – Run {run.id}"

    body = (
        f"Dear User,\n\n"
        f"An ER Pricing run requires your endorsement.\n\n"
        f"Run ID: {run.id}\n"
        f"Run Date: {run.run_date}\n"
        f"Status: {run.status}\n"
        f"Required Action: Review and endorse the run.\n\n"
        f"Open run: {link}\n\n"
        f"Regards,\nMERA MIS System"
    )

    _safe_send_workflow_email(subject, body, recipients)

def _notify_approvers_run_endorsed(request, run) -> None:
    recipients = _group_emails("ER_PRICING_APPROVER")
    if not recipients:
        return

    link = request.build_absolute_uri(
        reverse("er_pricing:run_detail", args=[run.id])
    )

    subject = f"[MERA MIS] Action Required: ER Pricing – Run {run.id}"

    body = (
        f"Dear User,\n\n"
        f"An ER Pricing run requires your approval.\n\n"
        f"Run ID: {run.id}\n"
        f"Run Date: {run.run_date}\n"
        f"Status: {run.status}\n"
        f"Required Action: Review and approve the run.\n\n"
        f"Open run: {link}\n\n"
        f"Regards,\nMERA MIS System"
    )

    _safe_send_workflow_email(subject, body, recipients)

def _notify_creator_and_endorsers_run_approved(request, run) -> None:
    recipients = _group_emails("ER_PRICING_ENDORSER")
    creator_email = (getattr(getattr(run, "created_by", None), "email", "") or "").strip()
    if creator_email:
        recipients.append(creator_email)
    recipients = sorted(set(recipients))
    if not recipients:
        return

    link = request.build_absolute_uri(
        reverse("er_pricing:run_detail", args=[run.id])
    )

    subject = f"[MERA MIS] ER Pricing Approved: Run {run.id}"

    body = (
        f"Dear User,\n\n"
        f"An ER Pricing run has been approved.\n\n"
        f"Run ID: {run.id}\n"
        f"Run Date: {run.run_date}\n"
        f"Status: {run.status}\n"
        f"Result: The run is now approved and available for review.\n\n"
        f"Open run: {link}\n\n"
        f"Regards,\nMERA MIS System"
    )

    _safe_send_workflow_email(subject, body, recipients)

@login_required
def run_change_status(request, run_id: int):
    run = PricingRun.objects.get(id=run_id)

    if _is_auditor(request.user):
        messages.error(request, "Auditors have read-only access.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    if request.method != "POST":
        messages.error(request, "POST required.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    from er_pricing.models import PricingRunReview

    status_norm = (run.status or "").strip().upper()

    if status_norm in ("BUILT", "LOCKED", "REJECTED"):
        messages.error(request, "Run is final (BUILT/LOCKED/REJECTED). No further changes allowed.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    action = (request.POST.get("action") or "").strip().lower()
    comment = (request.POST.get("comment") or "").strip()
    is_super = getattr(request.user, "is_superuser", False)

    def log(a: str):
        PricingRunReview.objects.create(
            run=run,
            action=a,
            comment=comment,
            performed_by=request.user,
        )

    is_endorser = is_super or _user_in_group(request.user, "ER_PRICING_ENDORSER")
    is_approver = is_super or _user_in_group(request.user, "ER_PRICING_APPROVER")

    # ENDORSER stage (DRAFT)
    if action in ("endorse","request_changes","reject") and is_endorser:
        if status_norm != "DRAFT":
            messages.error(request, "Only DRAFT runs can be reviewed by ENDORSER.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        if action == "endorse":
            run.status = "SUBMITTED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_ENDORSE)
            _notify_approvers_run_endorsed(run)
            messages.success(request, "Run endorsed.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        if action == "request_changes":
            log(PricingRunReview.ACTION_REQUEST_CHANGES)
            messages.warning(request, "Changes requested (sent back to creator).")
            return redirect("er_pricing:run_detail", run_id=run.id)
        if action == "reject":
            run.status = "REJECTED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_REJECT)
            messages.error(request, "Run rejected. Workflow ended.")
            return redirect("er_pricing:run_detail", run_id=run.id)

    # APPROVER stage (SUBMITTED)
    if action in ("approve","request_changes","reject") and is_approver:
        if status_norm != "SUBMITTED":
            messages.error(request, "Only SUBMITTED runs can be reviewed by APPROVER.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        if action == "approve":
            run.status = "LOCKED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_APPROVE)
            _notify_creator_and_endorsers_run_approved(run)
            messages.success(request, "Run approved and locked.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        if action == "request_changes":
            run.status = "DRAFT"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_REQUEST_CHANGES)
            messages.warning(request, "Changes requested (sent back to creator).")
            return redirect("er_pricing:run_detail", run_id=run.id)

        if action == "reject":
            run.status = "REJECTED"
            run.save(update_fields=["status"])
            log(PricingRunReview.ACTION_REJECT)
            messages.error(request, "Run rejected. Workflow ended.")
            return redirect("er_pricing:run_detail", run_id=run.id)

    # Not in the right group for the requested action
    if action in ("endorse", "request_changes", "reject"):
        messages.error(request, "Only ENDORSER can perform this action.")
        return redirect("er_pricing:run_detail", run_id=run.id)
    if action == "approve":
        messages.error(request, "Only APPROVER can approve.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    messages.error(request, "Unknown action.")
    return redirect("er_pricing:run_detail", run_id=run.id)



@login_required
def system_admin_routes(request):
    qs = Route.objects.select_related("fuel", "port", "subport", "supplier").order_by(
        "fuel__code",
        "supplier__name",
        "route_name",
        "port__name",
        "subport__name",
        "transport_mode"
    )

    # Filter: default active routes only (use ?show=all to include inactive)
    show = request.GET.get("show", "active")
    if show != "all":
        qs = qs.filter(active=True)

    # Build grouped list for display (Fuel -> routes)
    grouped_items = {
        "PETROL": [],
        "GASOIL": [],
        "KEROSENE": [],
    }
    for r in qs:
        code = (r.fuel.code or "").upper()
        if code in grouped_items:
            grouped_items[code].append(r)
        else:
            # Any unexpected fuel code still shows (won't break page)
            grouped_items.setdefault(code, []).append(r)

    edit_id = request.GET.get("edit")
    obj = None
    if edit_id:
        try:
            obj = Route.objects.get(pk=int(edit_id))
        except Exception:
            obj = None

    # Deactivate action (soft delete)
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
        # preserve current tab
        return redirect(f"/er-pricing/system-admin/routes/?show={show}")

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
            return redirect(f"/er-pricing/system-admin/routes/?show={show}")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = RouteAdminForm(instance=obj)
    return render(request, "er_pricing/system_admin_routes.html", {
        "items": qs,
        "grouped_items": grouped_items,
        "show": show,
        "form": form,
        "edit_obj": obj,
    })


# Annual negotiated defaults per supplier-route (Route).
# These load as defaults into run input pages (but remain editable per run).
TERM_KEYS = [
    ("ex_tank_margin_usd_mt", "Ex-Tank Margin (US$/MT)"),

    # NOTE: The following are intentionally NOT negotiated anymore because they are global defaults:
    # - platts_fob_usd_mt
    # - usd_mwk_rate
    # - finance_factor
    # - density

    ("storage_loss_mbeya_pct", "Storage Loss (%) - Mbeya"),
    ("storage_loss_pct", "Storage Loss (%) - Other"),
    ("handling_usd_m3", "Handling (US$/m³) - Mbeya"),
    ("handling_other_usd_m3", "Handling (US$/m³) - Other"),
    ("rail_usd_tonne", "Rail (US$/tonne)"),
    ("railage_chil_chpk_tpl", "Railage (Chil-Chpk) (TPL)"),
    ("railage_bt_ll_mk_tonne", "Railage (BT-LL) (MWK/tonne)"),
    ("road_forex_usd_m3", "Road Forex (US$/m³)"),
    ("road_tpl", "Road Freight (TPL)"),
    ("clearing_handling_tpl", "Clearing & Handling (TPL)"),
    ("rail_loss_pct", "Rail Loss (%)"),
    ("road_loss_pct", "Road Loss (%)"),
    ("git_pct_main", "GIT Ins(tpl) %age 1"),
    ("git_pct_tax", "GIT Ins(tpl) %age 2"),
    ("broker_commission_pct", "Broker Commission (%)"),
    ("route_share_pct", "Route Share (%)"),
    ("deemed_iblc_tpl", "Deemed IBLC (TPL)"),
]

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
            raw = (request.POST.get(key) or "").strip().replace(",", "")
            # blank means 0
            if raw == "":
                raw = "0"
            try:
                val = Decimal(str(raw))
            except Exception:
                val = Decimal("0")

            RouteNegotiatedValue.objects.update_or_create(
                negotiation_set=ns,
                route=route,
                key=key,
                defaults={"value": val},
            )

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


@login_required
def run_globals(request):
    """
    System Admin → Run Globals (v1):
      - No run dropdown (v2 feature)
      - Two sections:
          1) Global variables (apply across all fuels): exchange rate + levies (+ future globals)
          2) Fuel-specific globals: density + platts FOB per fuel
    Storage:
      - ERGlobalSettings: singleton row (id=1)
      - FuelGlobalSettings: one row per FuelProduct
    """
    from decimal import Decimal, InvalidOperation
    from django.apps import apps

    ERGlobalSettings = apps.get_model("er_pricing", "ERGlobalSettings")
    FuelGlobalSettings = apps.get_model("er_pricing", "FuelGlobalSettings")
    fuels = FuelProduct.objects.all().order_by("name")

    g, _ = ERGlobalSettings.objects.get_or_create(id=1)

    fgs_map = {}
    for f in fuels:
        obj, _ = FuelGlobalSettings.objects.get_or_create(fuel=f)
        fgs_map[f.id] = obj

    def editable_fields(model_obj):
        out = []
        for f in model_obj._meta.fields:
            if f.name in ("id",):
                continue
            if f.is_relation:
                continue
            out.append((f.name, f.get_internal_type()))
        return out

    global_fields = editable_fields(g)
    fuel_fields = editable_fields(next(iter(fgs_map.values()))) if fgs_map else []

    if request.method == "POST":
        ok = True
        logger.warning("RUN_GLOBALS_POST_MARGINS=%s", {k: request.POST.getlist(k) for k in request.POST if "__ac36" in k or "__ac38" in k or "__ac42" in k})

        def parse_value(raw: str, ftype: str):
            raw = (raw or "").strip()
            if raw == "":
                return None
            if ftype in ("DecimalField", "FloatField", "IntegerField", "BigIntegerField",
                         "SmallIntegerField", "PositiveIntegerField"):
                try:
                    return Decimal(raw)
                except (InvalidOperation, ValueError):
                    raise
            return raw

        try:
            with transaction.atomic():
                dirty_g = []
                for fname, ftype in global_fields:
                    key = f"global__{fname}"
                    if key not in request.POST:
                        continue
                    raw = request.POST.get(key, "")
                    try:
                        val = parse_value(raw, ftype)
                    except Exception:
                        messages.error(request, f"Invalid number for Global field: {fname} = {raw}")
                        ok = False
                        break
                    if val is None:
                        continue
                    setattr(g, fname, val)
                    dirty_g.append(fname)

                if ok and dirty_g:
                    g.save(update_fields=dirty_g)

                if ok:
                    for fuel in fuels:
                        obj = fgs_map.get(fuel.id)
                        if not obj:
                            continue
                        dirty = []
                        for fname, ftype in fuel_fields:
                            key = f"fuel__{fuel.id}__{fname}"
                            if key not in request.POST:
                                continue
                            raw = request.POST.get(key, "")
                            try:
                                val = parse_value(raw, ftype)
                            except Exception:
                                messages.error(request, f"Invalid number for {fuel.code} field: {fname} = {raw}")
                                ok = False
                                break
                            if val is None:
                                continue
                            setattr(obj, fname, val)
                            dirty.append(fname)
                        if not ok:
                            break
                        if dirty:
                            obj.save(update_fields=dirty)

        except Exception as e:
            messages.error(request, f"Failed to save globals: {e}")
            ok = False

        if ok:
            messages.success(request, "Run Globals saved.")
            return redirect("er_pricing:run_globals")

    return render(request, "er_pricing/run_globals.html", {
        "global_obj": g,
        "global_fields": global_fields,
        "fuels": fuels,
        "fuel_globals": fgs_map,
        "fuel_fields": fuel_fields,
    })


