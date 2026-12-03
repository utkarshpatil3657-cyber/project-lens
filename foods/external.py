"""External nutrition sources.

The first adapter reads Open Food Facts by barcode. Network access is optional:
callers must handle ``None`` and never assume a product exists. External values
are always marked as estimates and keep their provenance, so they can be shown
for confirmation but never silently replace a verified local food.
"""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import Request, urlopen

OPEN_FOOD_FACTS_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
USER_AGENT = "NutriLife/1.0 (educational nutrition diary)"


def _number(value):
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


def lookup_open_food_facts(barcode: str, timeout: float = 5.0):
    """Return a normalised preview for a barcode, or ``None``.

    The result is a plain dict because it is not yet a local ``Food`` row. The
    caller shows it for confirmation and keeps the Open Food Facts provenance.
    """
    barcode = (barcode or "").strip()
    if not barcode.isdigit():
        return None

    request = Request(
        OPEN_FOOD_FACTS_URL.format(barcode=barcode),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError, OSError):
        return None

    if payload.get("status") != 1:
        return None

    product = payload.get("product") or {}
    nutriments = product.get("nutriments") or {}
    calories = _number(nutriments.get("energy-kcal_100g"))
    if calories is None:
        return None

    name = (product.get("product_name") or "").strip() or f"Barcode {barcode}"
    return {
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
