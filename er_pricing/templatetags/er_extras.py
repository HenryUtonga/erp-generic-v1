import builtins
from django import template

register = template.Library()

@register.filter
def getattr(obj, name):
    """
    Usage: {{ obj|getattr:"field_name" }}
    Safely fetches attribute from object; returns empty string if missing/None.
    """
    try:
        val = builtins.getattr(obj, str(name), "")
    except Exception:
        return ""
    return "" if val is None else val

@register.filter
def get_item(d, key):
    """
    Usage: {{ mydict|get_item:key }}
    Returns d[key] if possible, else empty string.
    """
    try:
        return d.get(key, "") if hasattr(d, "get") else d[key]
    except Exception:
        return ""

@register.filter(name="attr_safe")
def attr_safe(obj, name):
    if obj is None or not name:
        return ""
    name = str(name)
    try:
        return builtins.getattr(obj, name)
    except Exception:
        return ""


from decimal import Decimal, InvalidOperation
import datetime

@register.filter
def money(value):
    """
    Format numbers with:
    - comma thousands separator
    - maximum 5 decimal places
    - no unnecessary trailing zeros

    Examples:
      9987.99876   -> 9,987.99876
      12345        -> 12,345
      0.00034      -> 0.00034
      12.34000     -> 12.34
    """
    if value is None or value == "":
        return ""

    # Skip dates and datetimes
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value

    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return value

    d = d.quantize(Decimal("0.00001"))
    s = format(d, "f").rstrip("0").rstrip(".")

    if s in ("", "-0"):
        s = "0"

    if "." in s:
        whole, frac = s.split(".", 1)
        whole = f"{int(whole):,}"
        return f"{whole}.{frac}"
    return f"{int(s):,}"
