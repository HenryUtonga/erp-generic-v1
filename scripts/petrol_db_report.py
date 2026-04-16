#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from decimal import Decimal

# ---- Django bootstrap (works inside container or on host if DJANGO is reachable) ----
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "workflow.settings")

import django  # noqa: E402
django.setup()  # noqa: E402

from django.apps import apps  # noqa: E402
from django.db.models import Count, Min, Max  # noqa: E402


def fmt(v):
    """Human-friendly formatting for report."""
    if v is None:
        return "NULL"
    if isinstance(v, Decimal):
        # keep full precision but avoid scientific notation
        s = f"{v:f}"
        return s
    return str(v)


def model_fields(model):
    """Return concrete db fields excluding relations like FK objects (keeps *_id)."""
    out = []
    for f in model._meta.get_fields():
        # Concrete db columns only
        if not getattr(f, "concrete", False):
            continue
        # Skip reverse relations / m2m
        if f.many_to_many or f.one_to_many:
            continue
        out.append(f)
    return out


def get_model(app_label, model_name):
    m = apps.get_model(app_label, model_name)
    if not m:
        raise RuntimeError(f"Model not found: {app_label}.{model_name}")
    return m


def print_header(title):
    print("\n" + "=" * 110)
    print(title)
    print("=" * 110)


def print_kv_table(rows, col1="field", col2="value", col3=None):
    # simple fixed-width table
    w1, w2, w3 = 38, 60, 20
    if col3:
        print(f"{col1:<{w1}} | {col2:<{w2}} | {col3:<{w3}}")
        print("-" * (w1 + w2 + w3 + 6))
        for row in rows:
            row = list(row)
            a = row[0] if len(row) > 0 else ""
            b = row[1] if len(row) > 1 else ""
            c = row[2] if len(row) > 2 else ""
            if len(row) > 3:
                c = str(c) + " | " + " | ".join(str(x) for x in row[3:])
            print(f"{a:<{w1}} | {b:<{w2}} | {c:<{w3}}")
    else:
        print(f"{col1:<{w1}} | {col2:<{w2}}")
        print("-" * (w1 + w2 + 3))
        for row in rows:
            row = list(row)
            a = row[0] if len(row) > 0 else ""
            b = row[1] if len(row) > 1 else ""
            print(f"{a:<{w1}} | {b:<{w2}}")

def summarize_model_for_run_fuel(Model, run_id: int, fuel_code: str, extra_filters=None):
    """
    For a model that has run_id + fuel_id (directly or via fuel FK),
    print min/max/nullcount for each numeric field; and show sample row.
    """
    extra_filters = extra_filters or {}
    qs = Model.objects.all()

    # Common patterns (try best effort):
    # - fields: run (FK) OR run_id
    # - fields: fuel (FK) OR fuel_id
    filters = dict(extra_filters)

    # run
    if "run_id" in [f.name for f in model_fields(Model)]:
        filters["run_id"] = run_id
    elif "run" in [f.name for f in model_fields(Model)]:
        filters["run__id"] = run_id
    else:
        raise RuntimeError(f"{Model.__name__} has no run/run_id field")

    # fuel
    field_names = [f.name for f in model_fields(Model)]
    if "fuel_id" in field_names:
        # need fuel id from FuelProduct
        FuelProduct = get_model("er_pricing", "FuelProduct")
        fuel = FuelProduct.objects.get(code=fuel_code)
        filters["fuel_id"] = fuel.id
    elif "fuel" in field_names:
        filters["fuel__code"] = fuel_code
    else:
        # some models might be run-level only (e.g., PriceBuildUpResult) and have fuel_code field
        if "fuel_code" in field_names:
            filters["fuel_code"] = fuel_code
        else:
            # allow run-only
            pass

    qs = qs.filter(**filters)

    total = qs.count()
    return qs, total


def stats_table_for_queryset(Model, qs):
    """
    Build a table:
    field | null_count | min | max
    for numeric-ish fields only.
    """
    numeric_like = []
    for f in model_fields(Model):
        # include Decimals, Integers, Floats
        itype = f.get_internal_type()
        if itype in (
            "DecimalField",
            "IntegerField",
            "BigIntegerField",
            "SmallIntegerField",
            "PositiveIntegerField",
            "PositiveSmallIntegerField",
            "FloatField",
        ):
            numeric_like.append(f.name)

    rows = []
    for name in numeric_like:
        agg = qs.aggregate(
            nulls=Count("id", filter=__import__("django").db.models.Q(**{f"{name}__isnull": True})),
            mn=Min(name),
            mx=Max(name),
        )
        rows.append((name, str(agg["nulls"]), fmt(agg["mn"]), fmt(agg["mx"])))

    # sort to make it easy to scan (NULL-heavy first, then name)
    rows.sort(key=lambda r: (-int(r[1]), r[0]))
    return rows


def sample_row_table(Model, qs, label_cols=None):
    """
    Show 1 sample row with all concrete fields (or limited to label_cols + numeric).
    """
    obj = qs.order_by("id").first()
    if not obj:
        return []

    fields = [f.name for f in model_fields(Model)]
    # Make "label" columns come first if requested
    label_cols = label_cols or []
    ordered = []
    for c in label_cols:
        if c in fields and c not in ordered:
            ordered.append(c)
    for c in fields:
        if c not in ordered:
            ordered.append(c)

    out = []
    for name in ordered:
        out.append((name, fmt(getattr(obj, name))))
    return out


def main():
    RUN_ID = 2
    FUEL = "PETROL"

    # Models
    PricingRun = get_model("er_pricing", "PricingRun")
    FuelProduct = get_model("er_pricing", "FuelProduct")
    RoutePricingInput = get_model("er_pricing", "RoutePricingInput")
    RoutePricingResult = get_model("er_pricing", "RoutePricingResult")
    PriceBuildUpResult = get_model("er_pricing", "PriceBuildUpResult")

    # sanity
    run = PricingRun.objects.get(id=RUN_ID)
    fuel = FuelProduct.objects.get(code=FUEL)

    print_header(f"PETROL DB REPORT — RUN {RUN_ID} ({run.status}) — Fuel={FUEL} (id={fuel.id})")

    # ---------------- RoutePricingInput ----------------
    print_header("TABLE 1: RoutePricingInput — what is stored (PETROL, RUN 2)")
    rpi_qs = RoutePricingInput.objects.filter(run_id=RUN_ID, fuel_id=fuel.id)
    total = rpi_qs.count()
    active = rpi_qs.filter(is_active=True).count() if "is_active" in [f.name for f in model_fields(RoutePricingInput)] else None
    print(f"rows_total={total}" + (f" | rows_active={active}" if active is not None else ""))

    print("\nField stats (null_count/min/max) — numeric fields:")
    rows = stats_table_for_queryset(RoutePricingInput, rpi_qs)
    print_kv_table(rows, col1="field", col2="null_count", col3="min..max")
    # compress min/max into one column for readability
    # re-render with min/max combined
    rows2 = [(a, b, f"{c} .. {d}") for (a, b, c, d) in rows]
    print("\n(field | nulls | min..max)")
    print_kv_table(rows2, col1="field", col2="nulls", col3="min..max")

    print("\nSample row (first by id):")
    sample = sample_row_table(
        RoutePricingInput,
        rpi_qs,
        label_cols=["id", "excel_column", "route_id", "fuel_id", "run_id", "route_share_pct", "is_active", "user_modified"],
    )
    print_kv_table(sample)

    # ---------------- RoutePricingResult ----------------
    print_header("TABLE 2: RoutePricingResult — what is stored (PETROL, RUN 2)")
    rpr_qs = RoutePricingResult.objects.filter(run_id=RUN_ID, fuel_id=fuel.id)
    total = rpr_qs.count()
    print(f"rows_total={total}")

    print("\nField stats (null_count/min/max) — numeric fields:")
    rows = stats_table_for_queryset(RoutePricingResult, rpr_qs)
    rows2 = [(a, b, f"{c} .. {d}") for (a, b, c, d) in rows]
    print_kv_table(rows2, col1="field", col2="nulls", col3="min..max")

    print("\nSample row (first by id):")
    sample = sample_row_table(
        RoutePricingResult,
        rpr_qs,
        label_cols=["id", "route_id", "fuel_id", "run_id"],
    )
    print_kv_table(sample)

    # ---------------- PriceBuildUpResult ----------------
    print_header("TABLE 3: PriceBuildUpResult — what is stored (RUN 2, PETROL)")
    # this model may have fuel FK or fuel_code; try both
    pbr_fields = [f.name for f in model_fields(PriceBuildUpResult)]
    pbr_qs = PriceBuildUpResult.objects.filter(run_id=RUN_ID)
    if "fuel_id" in pbr_fields:
        pbr_qs = pbr_qs.filter(fuel_id=fuel.id)
    elif "fuel" in pbr_fields:
        pbr_qs = pbr_qs.filter(fuel__code=FUEL)
    elif "fuel_code" in pbr_fields:
        pbr_qs = pbr_qs.filter(fuel_code=FUEL)

    total = pbr_qs.count()
    print(f"rows_total={total}")

    if total:
        print("\nAll fields (single row expected):")
        sample = sample_row_table(
            PriceBuildUpResult,
            pbr_qs,
            label_cols=["id", "run_id", "fuel_id", "fuel_code"],
        )
        print_kv_table(sample)
    else:
        print("No PriceBuildUpResult row found for this run/fuel.")

    print("\nDONE.")


if __name__ == "__main__":
    main()
