from django import template

register = template.Library()

@register.filter
def get_item(d, key):
    try:
        return d.get(key, "")
    except Exception:
        return ""

@register.filter
def attr(obj, name):
    try:
        return getattr(obj, name, "")
    except Exception:
        return ""


@register.filter
def pretty_date(value):
    '''
    Converts YYYY-MM-DD string to "DD Month YYYY"
    Example: 2026-02-20 -> 20 February 2026
    '''
    from datetime import datetime
    try:
        if not value:
            return ""
        dt = datetime.strptime(str(value), "%Y-%m-%d")
        return dt.strftime("%d %B %Y")
    except Exception:
        return value


from decimal import Decimal

@register.filter
def mul(value, arg):
    try:
        return Decimal(value) * Decimal(arg)
    except Exception:
        return value
