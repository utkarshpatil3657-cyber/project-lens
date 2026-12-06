"""External nutrition sources.

The first adapter reads Open Food Facts by barcode using the official
``openfoodfacts-python`` SDK. Network access is optional: callers must handle
``None`` and never assume a product exists. External values are always marked
as estimates and keep their provenance, so they can be shown for confirmation
but never silently replace a verified local food.

Results are cached in Django's cache (1 hour TTL by barcode) to avoid repeated
slow outbound requests for the same product.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.core.cache import cache

USER_AGENT = "NutriLife/1.0 (educational nutrition diary)"
CACHE_TTL_SECONDS = 60 * 60  # 1 hour


def _number(value):
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


def _kcal_from_nutriments(nutriments):
    """Read kcal per 100 g with graceful fallbacks.

    Order of preference:
      1. energy-kcal_100g  (explicit kcal per 100 g)
      2. energy-kcal       (explicit kcal, sometimes not per-100 g scoped)
      3. energy_100g       (kJ per 100 g, converted to kcal)

    Packaged Indian snacks often only carry kJ, so the kJ fallback matters.
    """
    kcal = _number(nutriments.get("energy-kcal_100g"))
    if kcal is not None:
        return kcal
    kcal = _number(nutriments.get("energy-kcal"))
    if kcal is not None:
        return kcal
    kj = _number(nutriments.get("energy_100g"))
    if kj is not None:
        return round(Decimal(str(kj)) / Decimal("4.184"), 1)
    return None


def lookup_open_food_facts(barcode: str, timeout: float = 5.0):
    """Return a normalised preview for a barcode, or ``None``.

    The result is a plain dict because it is not yet a local ``Food`` row. The
    caller shows it for confirmation and keeps the Open Food Facts provenance.
    """
    barcode = (barcode or "").strip()
    if not barcode.isdigit():
        return None

    cache_key = f"nutrilife:off:{barcode}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result = None
    try:
        from openfoodfacts import API

        api = API(user_agent=USER_AGENT)
        product = api.product.get(
            barcode,
            fields=["code", "product_name", "brands", "nutriments"],
        )
    except Exception:
        product = None

    if product:
        nutriments = product.get("nutriments") or {}
        calories = _kcal_from_nutriments(nutriments)
        if calories is not None:
            name = (product.get("product_name") or "").strip() or f"Barcode {barcode}"
            result = {
                "barcode": barcode,
                "name": name[:120],
                "brand": (product.get("brands") or "").strip()[:80],
                "calories": calories,
                "protein_g": _number(nutriments.get("proteins_100g")) or 0.0,
                "carbs_g": _number(nutriments.get("carbohydrates_100g")) or 0.0,
                "fat_g": _number(nutriments.get("fat_100g")) or 0.0,
                "fibre_g": _number(nutriments.get("fiber_100g")) or 0.0,
                "source": "Open Food Facts",
                "is_estimated": True,
            }

    if result is not None:
        cache.set(cache_key, result, CACHE_TTL_SECONDS)
    return result
