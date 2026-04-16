from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from decimal import Decimal


class FuelProduct(models.Model):
    code = models.CharField(max_length=20, unique=True)  # PETROL, GASOIL, KEROSENE
    name = models.CharField(max_length=50)
    default_density = models.DecimalField(max_digits=6, decimal_places=4)  # e.g. 0.7400

    def __str__(self):
        return self.name


class Port(models.Model):
    name = models.CharField(max_length=100, unique=True)  # Dar, Beira, Nacala, etc.

    def __str__(self):
        return self.name


class SubPort(models.Model):
    port = models.ForeignKey(Port, on_delete=models.CASCADE, related_name='subports')
    name = models.CharField(max_length=100)  # Dar-1, Dar-2, etc.

    class Meta:
        unique_together = ('port', 'name')

    def __str__(self):
        return f"{self.port.name} - {self.name}"


class Supplier(models.Model):
    name = models.CharField(max_length=150, unique=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Route(models.Model):
    """
    Maps to each Excel route column.
    Unique route = Supplier + Fuel + Port/SubPort + route_name + transport description.
    """
    fuel = models.ForeignKey(FuelProduct, on_delete=models.CASCADE, related_name='routes')
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='routes')
    port = models.ForeignKey(Port, on_delete=models.PROTECT, related_name='routes')
    subport = models.ForeignKey(SubPort, on_delete=models.PROTECT, null=True, blank=True, related_name='routes')

    excel_column = models.CharField(max_length=3, blank=True, default="")  # e.g. B, C, ...

    route_name = models.CharField(max_length=150)  # e.g. DAR-Chil-Chpk-LLW
    transport_mode = models.CharField(max_length=50, blank=True)  # all rail, all road, rail+road
    active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('fuel', 'excel_column')

    @staticmethod
    def _num_to_excel_col(n: int) -> str:
        out = ""
        while n > 0:
            n, rem = divmod(n - 1, 26)
            out = chr(65 + rem) + out
        return out

    @staticmethod
    def _excel_col_to_num(col: str) -> int:
        val = 0
        for ch in (col or "").strip().upper():
            if "A" <= ch <= "Z":
                val = val * 26 + (ord(ch) - 64)
        return val

    def _next_available_excel_column(self) -> str:
        qs = Route.objects.filter(fuel=self.fuel).exclude(pk=self.pk).values_list("excel_column", flat=True)
        used = set()
        for col in qs:
            col = (col or "").strip().upper()
            if col:
                used.add(col)

        n = 1
        while True:
            candidate = self._num_to_excel_col(n)
            if candidate not in used:
                return candidate
            n += 1

    def save(self, *args, **kwargs):
        self.excel_column = (self.excel_column or "").strip().upper()
        if not self.excel_column and self.fuel_id:
            self.excel_column = self._next_available_excel_column()
        super().save(*args, **kwargs)

    def __str__(self):
        sp = f" ({self.subport.name})" if self.subport else ""
        return f"{self.fuel.code} | {self.supplier.name} | {self.port.name}{sp} | {self.route_name}"


class PricingRun(models.Model):
    """
    One monthly calculation run (closest to first Tuesday).
    """
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('SUBMITTED', 'Submitted'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('LOCKED', 'Locked'),
    ]

    run_name = models.CharField(max_length=200, blank=True, default="")
    run_date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pricing_runs')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    # Board acceptance flag: controls whether this run's ACTUAL becomes next run's DEEMED
    board_approved = models.BooleanField(default=False, db_index=True)
    board_approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-run_date']

    def __str__(self):
        return f"Pricing Run {self.run_date} ({self.status})"




class PricingRunReview(models.Model):
    """Workflow review/audit trail for a PricingRun."""

    ACTION_ENDORSE = "ENDORSE"
    ACTION_APPROVE = "APPROVE"
    ACTION_REJECT = "REJECT"
    ACTION_REQUEST_CHANGES = "REQUEST_CHANGES"

    ACTION_CHOICES = [
        (ACTION_ENDORSE, "Endorse"),
        (ACTION_APPROVE, "Approve"),
        (ACTION_REJECT, "Reject"),
        (ACTION_REQUEST_CHANGES, "Request changes"),
    ]

    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name="reviews")
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    comment = models.TextField(blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="er_pricing_reviews",
    )
    performed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-performed_at"]
        indexes = [
            models.Index(fields=["run", "performed_at"]),
            models.Index(fields=["action"]),
        ]

    def __str__(self):
        return f"Run {self.run_id} {self.action} by {self.performed_by} @ {self.performed_at:%Y-%m-%d %H:%M}"



class RoutePricingInput(models.Model):
    """
    Inputs per route per fuel per run.
    This holds what the Economist enters (some values can be 0 depending on route).
    """
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='route_inputs')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)
    route = models.ForeignKey(Route, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True, db_index=True)
    # Core fundamentals
    ex_tank_margin_usd_mt = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    platts_fob_usd_mt = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    # Exchange rate handling (excel often does rate * (1 + finance))
    usd_mwk_rate = models.DecimalField(max_digits=12, decimal_places=4)
    finance_factor = models.DecimalField(max_digits=8, decimal_places=6, default=1.0)  # e.g. 1.01

    density = models.DecimalField(max_digits=6, decimal_places=4, null=True, blank=True)

    # Loss rates (%)
    rail_loss_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0.5)
    storage_loss_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0.5)
    # AA17: Storage loss (%) - Mbeya (blank label in Excel; used for AA18)
    storage_loss_mbeya_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    road_loss_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0.5)

    # Handling / fixed charges
    handling_usd_m3 = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    # AA30 (new): Second Handling (US$/M3) input (separate from Road Forex)
    handling_other_usd_m3 = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    clearing_handling_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    # Rail / road freight values
    rail_usd_tonne = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    railage_chil_chpk_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    railage_bt_ll_mk_tonne = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    road_forex_usd_m3 = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    road_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    # Taxes (stored as tpl to match your current excel behaviour)
    duty_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    excise_duty_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    # GIT insurance percentages (entered via Negotiated Terms)
    # Stored as decimals (e.g. 0.0035 for 0.35%)
    git_pct_main = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.003500"))
    git_pct_tax  = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.001400"))
    broker_commission_pct = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0"))
    # Route share and deemed
    route_share_pct = models.DecimalField(
        max_digits=6,
        decimal_places=3,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    deemed_iblc_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    # Extra Excel-derived inputs (added earlier directly in PostgreSQL)
    s23_tpl = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    s24_usd_tonne = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    aa30_usd_m3 = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    aa41_tpl = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    aa42_tpl = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    z28_pct = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    # Guard to prevent negotiated terms from overwriting user inputs.
    # Once user edits/saves any row on inputs page, set user_modified=True.
    user_modified = models.BooleanField(default=False, db_index=True)



    class Meta:
        unique_together = ('run', 'fuel', 'route')

    def effective_rate(self):
        return self.usd_mwk_rate * self.finance_factor


class RoutePricingResult(models.Model):
    """Calculated outputs per route (mirrors your Excel calculated lines)."""
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='route_results')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)
    route = models.ForeignKey(Route, on_delete=models.PROTECT)

    fob_port_usd_mt = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    fob_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    storage_loss_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    handling_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    rail_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    rail_loss_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    rail_storage_loss_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    railage_bt_ll_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    road_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    clearing_handling_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)


    broker_commission_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    git_ins_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    road_loss_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    iblc_llw_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    psf_revenue_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    pct_change = models.DecimalField(max_digits=10, decimal_places=4, default=0)

    class Meta:
        unique_together = ('run', 'fuel', 'route')


class FuelWeightedResult(models.Model):
    """Weighted per-fuel rollup for a run (route summary + IBLC Actual vs Deemed + trigger)."""
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='fuel_weighted')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)

    # Weighted route-side actual summary lines
    fob_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    railage_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    road_freight_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    clearing_handling_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    broker_commission_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    git_insurance_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    finance_charge_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    losses_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    # Weighted IBLC comparison fields
    wiblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    diblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    change_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    pct_change = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    trigger_5pct = models.BooleanField(default=False)

    class Meta:
        unique_together = ('run', 'fuel')


class PriceBuildUpResult(models.Model):
    """Final build-up and pump price per fuel per run."""
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='price_buildup')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)

    # Key base values
    wiblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    diblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    # Levies / margins (store what was used during the run)
    energy_reg_levy_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    road_levy_pct = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    road_levy_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    carbon_levy_tpl = models.DecimalField(max_digits=20, decimal_places=6, default=0)
    mbs_cess_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    rural_electrification_levy_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    storage_levy_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    iblc_loss_recovery_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    under_recovery_tpl = models.DecimalField(max_digits=20, decimal_places=6, default=0)
    psf_fund_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    duty_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    excise_duty_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    import_margin_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    distribution_margin_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    gross_margin_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    retail_margin_tpl = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    pump_price_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    pump_price_mwk_l = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    pump_price_mwk_l_rounded10 = models.DecimalField(max_digits=12, decimal_places=4, default=0)

    deemed_pump_price_mwk_l = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    pct_change_pump = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    
    # --- NEW: BuildUp AC chain storage ---
    duty_free_price_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)   # AC31
    duty_paid_price_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)   # AC34
    importers_price_tpl  = models.DecimalField(max_digits=14, decimal_places=6, default=0)   # AC37
    wholesale_price_tpl  = models.DecimalField(max_digits=14, decimal_places=6, default=0)   # AC41
    kwacha_per_litre     = models.DecimalField(max_digits=14, decimal_places=6, default=0)   # AC44 (=AC43/100)



    class Meta:
        unique_together = ('run', 'fuel')



class ExcelFormula(models.Model):
    """Stores raw Excel formulas per sheet/cell so we can view/edit them in the system later."""
    workbook_tag = models.CharField(max_length=120, default="PDP 20TH JANUARY ADJUSTMENT")
    sheet_name = models.CharField(max_length=60)             # Petrol / Gasoil / Kerosene / etc
    cell = models.CharField(max_length=10)                   # e.g. B16
    row_label = models.CharField(max_length=200, blank=True, default="")   # from column A (e.g. 'FOB (tpl)')
    col_label = models.CharField(max_length=200, blank=True, default="")   # supplier/route/mode if useful
    excel_column = models.CharField(max_length=3, blank=True, default="")  # e.g. B..AT (route column)
    formula = models.TextField()                             # raw formula text
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('workbook_tag', 'sheet_name', 'cell')

    def __str__(self):
        return f"{self.sheet_name}:{self.cell}"

# -----------------------------
# BuildUp user inputs (stored per run + fuel)
# -----------------------------
class BuildUpUserInput(models.Model):
    """
    Stores BuildUp "constants" / user-entered values per run and fuel.
    These correspond to the standardized AC-chain inputs you defined.
    """
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name="buildup_inputs")
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)

    # AC19..AC27 (user inputs)
    ac19 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac20 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac21 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac22 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac23 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac24 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac25 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac26 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac27 = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    # AC36, AC38..AC40, AC42 (user inputs)
    ac36 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac38 = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    ac42 = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("run", "fuel")

    def __str__(self):
        return f"BuildUpUserInput run={self.run_id} fuel={self.fuel_id}"
class NegotiationSet(models.Model):
    """
    Annual (or period-based) negotiated parameter set.
    Example: "Negotiations 2026" valid for the whole pricing year.
    """
    name = models.CharField(max_length=120, unique=True)
    valid_from = models.DateField()
    valid_to = models.DateField()
    is_active = models.BooleanField(default=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-valid_from", "-created_at"]

    def __str__(self):
        return f"{self.name} ({self.valid_from} to {self.valid_to})"


class RouteNegotiatedValue(models.Model):
    """
    Negotiated values per Route (Route == Supplier-Route).
    Stored as key/value so we do not need schema changes for new negotiated items.
    """
    negotiation_set = models.ForeignKey(NegotiationSet, on_delete=models.CASCADE, related_name="values")
    route = models.ForeignKey("Route", on_delete=models.CASCADE, related_name="negotiated_values")

    key = models.CharField(max_length=64)  # e.g. ROUTE_SHARE_PCT, ROAD_FREIGHT_TPL, LOSSES_TPL
    value = models.DecimalField(max_digits=18, decimal_places=6, default=0)
    notes = models.CharField(max_length=255, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("negotiation_set", "route", "key")]
        indexes = [
            models.Index(fields=["negotiation_set", "route"]),
            models.Index(fields=["key"]),
        ]
        ordering = ["route_id", "key"]

    def __str__(self):
        return f"{self.negotiation_set_id} / route={self.route_id} / {self.key}={self.value}"

# --- System-wide globals (v1) ---

class ERGlobalSettings(models.Model):
    """
    System-wide globals for ER Pricing (v1).
    Not per-run yet (run selection will come in v2).
    """
    exchange_rate_usd_mwk = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ER Globals (USD/MWK={self.exchange_rate_usd_mwk})"


class FuelGlobalSettings(models.Model):
    """
    System-wide fuel-specific globals (v1).
    One row per fuel product.
    """
    fuel = models.OneToOneField(FuelProduct, on_delete=models.CASCADE, related_name="global_settings")

    density = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    platts_fob_usd_mt = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    # --- Global “Levies & Margins” (v1: not per-run; stored per fuel) ---
    ac19 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Energy Regulatory Levy
    ac20 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Road Levy
    ac21 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # MBS Cess
    ac22 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Rural Electrification Levy
    ac23 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # SFR Levy
    ac24 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Distribution Fund
    ac25 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Carbon Levy
    ac26 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # IBLC Recovery
    ac27 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Under Recovery
    # --- Margins (v1: global per fuel, same behavior as levies) ---
    ac36 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Import Margin
    ac38 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Gross Margin
    ac42 = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Retail Margin

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.fuel.code} Globals"

