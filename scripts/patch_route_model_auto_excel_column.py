from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/models.py")
text = path.read_text()

old = """class Route(models.Model):
    \"\"\"
    Maps to each Excel route column.
    Unique route = Supplier + Fuel + Port/SubPort + route_name + transport description.
    \"\"\"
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

    def __str__(self):
        sp = f" ({self.subport.name})" if self.subport else ""
        return f"{self.fuel.code} | {self.supplier.name} | {self.port.name}{sp} | {self.route_name}"
"""

new = """class Route(models.Model):
    \"\"\"
    Maps to each Excel route column.
    Unique route = Supplier + Fuel + Port/SubPort + route_name + transport description.
    \"\"\"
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
"""

if old not in text:
    raise SystemExit("Route model block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
