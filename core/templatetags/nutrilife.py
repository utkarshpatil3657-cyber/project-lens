from decimal import Decimal

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    """Keep the current query string while replacing one or two keys."""
    request = context.get("request")
    if request is None:
        return ""
    params = request.GET.copy()
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    return params.urlencode()


@register.filter
def split(value, separator=","):
    return [part.strip() for part in str(value).split(separator) if part.strip()]


@register.filter
def get_item(mapping, key):
    if hasattr(mapping, "get"):
        return mapping.get(key)
    return None


@register.filter
def minus(value, arg):
    return Decimal(str(value or 0)) - Decimal(str(arg or 0))


@register.filter
def kcal(value):
    """Whole calories for labels, one decimal only when it adds information."""
    try:
        number = Decimal(str(value))
    except Exception:  # noqa: BLE001
        return value
    if number == number.to_integral_value():
        return int(number)
    return number.quantize(Decimal("0.1"))


@register.filter
def grams(value):
    try:
        number = Decimal(str(value))
    except Exception:  # noqa: BLE001
        return value
    if number == number.to_integral_value():
        return int(number)
    return number.quantize(Decimal("0.1"))


@register.filter
def ratio(value, total):
    try:
        value = Decimal(str(value or 0))
        total = Decimal(str(total or 0))
        if total <= 0:
            return 0
        return int((value / total) * 100)
    except Exception:  # noqa: BLE001
        return 0


@register.filter
def index(sequence, position):
    try:
        return sequence[int(position)]
    except (IndexError, TypeError, ValueError):
        return None
