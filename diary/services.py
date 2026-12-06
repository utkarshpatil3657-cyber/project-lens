from datetime import timedelta
from decimal import Decimal
import re

from django.db.models import Count, Max, Q
from django.utils import timezone

from core.utils import percent, percent_raw, to_decimal
from foods.models import Food

from .models import DailyNutritionSummary, Meal, MealItem, WaterLog

MEAL_ORDER = ["breakfast", "lunch", "dinner", "snack"]


def parse_date(value, fallback=None):
    """Parse a YYYY-MM-DD string without raising on bad input."""
    from datetime import date as date_cls

    fallback = fallback or timezone.localdate()
    if not value:
        return fallback
    try:
        return date_cls.fromisoformat(value)
    except (TypeError, ValueError):
        return fallback


def add_food_to_diary(user, food, quantity_g, meal_type, day):
    """Create or reuse the meal, then add the item. Returns the MealItem."""
    if meal_type not in MEAL_ORDER:
        raise ValueError("Unknown meal type")
    quantity = Decimal(str(quantity_g))
    if quantity <= 0 or quantity > 5000:
        raise ValueError("Quantity must be between 1 g and 5000 g")
    meal, _ = Meal.objects.get_or_create(user=user, date=day, meal_type=meal_type)
    item = MealItem.objects.create(meal=meal, food=food, quantity_g=quantity)
    return item


def add_water(user, amount_ml, day):
    amount = int(amount_ml)
    if amount < 50 or amount > 2000:
        raise ValueError("Add between 50 ml and 2000 ml at a time")
    return WaterLog.objects.create(user=user, date=day, amount_ml=amount)


def refresh_daily_summary(user, day):
    """Recompute one day's totals from the source rows."""
    items = MealItem.objects.filter(meal__user=user, meal__date=day).select_related("food")
    totals = {
        "calories": Decimal("0"),
        "protein_g": Decimal("0"),
        "carbs_g": Decimal("0"),
        "fat_g": Decimal("0"),
        "fibre_g": Decimal("0"),
    }
    for item in items:
        for key, value in item.nutrition.items():
            totals[key] += value
    water = sum(log.amount_ml for log in WaterLog.objects.filter(user=user, date=day))
    meals_logged = (
        Meal.objects.filter(user=user, date=day, items__isnull=False).distinct().count()
    )
    if not any(totals.values()) and not water and not meals_logged:
        # Do not leave an empty cached row behind. This also matters during
        # account deletion, when post-delete signals can otherwise recreate a
        # summary after Django's collector has already removed it.
        DailyNutritionSummary.objects.filter(user=user, date=day).delete()
        return None
    summary, _ = DailyNutritionSummary.objects.update_or_create(
        user=user,
        date=day,
        defaults={
            "calories": to_decimal(totals["calories"]),
            "protein_g": to_decimal(totals["protein_g"]),
            "carbs_g": to_decimal(totals["carbs_g"]),
            "fat_g": to_decimal(totals["fat_g"]),
            "fibre_g": to_decimal(totals["fibre_g"]),
            "water_ml": water,
            "meals_logged": meals_logged,
        },
    )
    return summary


def empty_summary():
    return {
        "calories": Decimal("0"),
        "protein_g": Decimal("0"),
        "carbs_g": Decimal("0"),
        "fat_g": Decimal("0"),
        "fibre_g": Decimal("0"),
        "water_ml": 0,
        "meals_logged": 0,
    }


def get_day(user, day):
    """Everything one diary day needs: four meal slots, totals, targets and water."""
    profile = user.profile
    meals = {
        meal.meal_type: meal
        for meal in Meal.objects.filter(user=user, date=day).prefetch_related("items__food")
    }

    meal_sections = []
    for meal_type in MEAL_ORDER:
        meal = meals.get(meal_type)
        items = list(meal.items.all()) if meal else []
        calories = to_decimal(sum((item.calories for item in items), Decimal("0")))
        meal_sections.append(
            {
                "type": meal_type,
                "label": dict(Meal.MEAL_TYPES)[meal_type],
                "icon": Meal.MEAL_ICONS[meal_type],
                "meal": meal,
                "items": items,
                "calories": calories,
                "item_count": len(items),
                "percent": percent(calories, profile.daily_calorie_goal),
            }
        )

    summary = DailyNutritionSummary.objects.filter(user=user, date=day).first()
    if summary is None:
        summary = empty_summary()
        totals = {key: summary[key] for key in ["calories", "protein_g", "carbs_g", "fat_g", "fibre_g"]}
        totals["water_ml"] = sum(
            log.amount_ml for log in WaterLog.objects.filter(user=user, date=day)
        )
        totals["meals_logged"] = sum(1 for section in meal_sections if section["item_count"])
    else:
        totals = {
            "calories": summary.calories,
            "protein_g": summary.protein_g,
            "carbs_g": summary.carbs_g,
            "fat_g": summary.fat_g,
            "fibre_g": summary.fibre_g,
            "water_ml": summary.water_ml,
            "meals_logged": summary.meals_logged,
        }

    targets = {
        "calories": profile.daily_calorie_goal,
        "protein_g": profile.protein_goal_g,
        "carbs_g": profile.carb_goal_g,
        "fat_g": profile.fat_goal_g,
        "fibre_g": profile.fibre_goal_g,
        "water_ml": profile.water_goal_ml,
    }
    progress = {
        "calories": percent(totals["calories"], targets["calories"]),
        "protein_g": percent(totals["protein_g"], targets["protein_g"]),
        "carbs_g": percent(totals["carbs_g"], targets["carbs_g"]),
        "fat_g": percent(totals["fat_g"], targets["fat_g"]),
        "fibre_g": percent(totals["fibre_g"], targets["fibre_g"]),
        "water_ml": percent(totals["water_ml"], targets["water_ml"]),
    }
    raw = {
        "calories": percent_raw(totals["calories"], targets["calories"]),
        "protein_g": percent_raw(totals["protein_g"], targets["protein_g"]),
        "carbs_g": percent_raw(totals["carbs_g"], targets["carbs_g"]),
        "fat_g": percent_raw(totals["fat_g"], targets["fat_g"]),
        "fibre_g": percent_raw(totals["fibre_g"], targets["fibre_g"]),
        "water_ml": percent_raw(totals["water_ml"], targets["water_ml"]),
    }

    remaining = max(0, Decimal(targets["calories"]) - totals["calories"])
    over_by = max(Decimal("0"), totals["calories"] - Decimal(targets["calories"]))
    macro_energy = (
        totals["protein_g"] * 4 + totals["carbs_g"] * 4 + totals["fat_g"] * 9
    )
    macro_share = {
        "protein": percent(totals["protein_g"] * 4, macro_energy),
        "carbs": percent(totals["carbs_g"] * 4, macro_energy),
        "fat": percent(totals["fat_g"] * 9, macro_energy),
    }

    return {
        "date": day,
        "meals": meal_sections,
        "totals": totals,
        "targets": targets,
        "progress": progress,
        "raw": raw,
        "remaining": to_decimal(remaining),
        "over_by": to_decimal(over_by),
        "macro_share": macro_share,
        "water_logs": WaterLog.objects.filter(user=user, date=day)[:12],
        "profile": profile,
    }


def get_series(user, end_day, days=7):
    """Calories and macros for each day in a window, oldest first."""
    start = end_day - timedelta(days=days - 1)
    summaries = {
        summary.date: summary
        for summary in DailyNutritionSummary.objects.filter(
            user=user, date__range=(start, end_day)
        )
    }
    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        summary = summaries.get(day)
        series.append(
            {
                "date": day,
                "label": day.strftime("%a"),
                "short_date": day.strftime("%d %b"),
                "calories": float(summary.calories) if summary else 0,
                "protein_g": float(summary.protein_g) if summary else 0,
                "carbs_g": float(summary.carbs_g) if summary else 0,
                "fat_g": float(summary.fat_g) if summary else 0,
                "water_ml": summary.water_ml if summary else 0,
                "logged": bool(summary and summary.calories > 0),
            }
        )
    return series


def get_analytics(user, days=7):
    """Range summary for the analytics screen."""
    end_day = timezone.localdate()
    start = end_day - timedelta(days=days - 1)
    series = get_series(user, end_day, days)
    summaries = list(
        DailyNutritionSummary.objects.filter(user=user, date__range=(start, end_day)).order_by("-date")
    )
    logged_days = [row for row in summaries if row.calories > 0]

    totals = {
        "calories": sum((row.calories for row in summaries), Decimal("0")),
        "protein_g": sum((row.protein_g for row in summaries), Decimal("0")),
        "carbs_g": sum((row.carbs_g for row in summaries), Decimal("0")),
        "fat_g": sum((row.fat_g for row in summaries), Decimal("0")),
        "fibre_g": sum((row.fibre_g for row in summaries), Decimal("0")),
        "water_ml": sum(row.water_ml for row in summaries),
    }
    divisor = max(1, len(logged_days))
    averages = {
        "calories": to_decimal(totals["calories"] / divisor),
        "protein_g": to_decimal(totals["protein_g"] / divisor),
        "carbs_g": to_decimal(totals["carbs_g"] / divisor),
        "fat_g": to_decimal(totals["fat_g"] / divisor),
        "fibre_g": to_decimal(totals["fibre_g"] / divisor),
        "water_ml": round(totals["water_ml"] / divisor),
    }

    items = MealItem.objects.filter(meal__user=user, meal__date__range=(start, end_day))
    food_counts = {}
    for item in items.select_related("food"):
        entry = food_counts.setdefault(
            item.food_id,
            {"name": item.food.name, "slug": item.food.slug, "times": 0, "calories": Decimal("0")},
        )
        entry["times"] += 1
        entry["calories"] += item.calories
    top_foods = sorted(food_counts.values(), key=lambda row: (-row["times"], row["name"]))[:5]

    macro_energy = (
        totals["protein_g"] * 4 + totals["carbs_g"] * 4 + totals["fat_g"] * 9
    )
    macro_share = {
        "protein": percent(totals["protein_g"] * 4, macro_energy),
        "carbs": percent(totals["carbs_g"] * 4, macro_energy),
        "fat": percent(totals["fat_g"] * 9, macro_energy),
    }

    return {
        "days": days,
        "start": start,
        "end": end_day,
        "series": series,
        "summaries": summaries,
        "logged_days": len(logged_days),
        "totals": totals,
        "averages": averages,
        "top_foods": top_foods,
        "macro_share": macro_share,
        "targets": {
            "calories": user.profile.daily_calorie_goal,
            "protein_g": user.profile.protein_goal_g,
            "carbs_g": user.profile.carb_goal_g,
            "fat_g": user.profile.fat_goal_g,
            "fibre_g": user.profile.fibre_goal_g,
            "water_ml": user.profile.water_goal_ml,
        },
    }


def lifetime_stats(user):
    items = MealItem.objects.filter(meal__user=user).select_related("food")
    days = (
        DailyNutritionSummary.objects.filter(user=user, calories__gt=0)
        .values("date")
        .distinct()
        .count()
    )
    totals = sum((item.calories for item in items), Decimal("0"))
    return {
        "days_logged": days,
        "items_logged": items.count(),
        "calories_logged": to_decimal(totals),
        "average_day": to_decimal(totals / days) if days else Decimal("0"),
        "meals_logged": Meal.objects.filter(user=user, items__isnull=False).distinct().count(),
        "water_logged": sum(log.amount_ml for log in WaterLog.objects.filter(user=user)),
    }


def suggested_foods(user, meal_type, limit=4):
    """A small, honest suggestion list: popular foods, filtered by diet."""
    diet = getattr(user.profile, "dietary_preference", "")
    return list(
        Food.objects.active()
        .suitable_for(diet)
        .annotate(times_logged=Count("meal_items"))
        .order_by("-times_logged", "name")[:limit]
    )


def _split_list(value):
    return {
        part.strip().lower()
        for part in re.split(r"[,;/\n]", value or "")
        if part.strip()
    }


def _exclude_preferences(queryset, profile):
    """Drop foods that match the member's free-text allergies or dislikes.

    This is a string-level first step, not a full allergen model. It errs on
    the side of hiding a food when a term matches its name, aliases or the
    ``allergens`` field.
    """
    allergies = _split_list(profile.allergies)
    if allergies:
        condition = Q()
        for term in allergies:
            condition |= (
                Q(allergens__icontains=term)
                | Q(name__icontains=term)
                | Q(aliases__icontains=term)
            )
        queryset = queryset.exclude(condition)

    disliked = _split_list(profile.disliked_foods)
    if disliked:
        condition = Q()
        for term in disliked:
            condition |= Q(name__icontains=term) | Q(aliases__icontains=term)
        queryset = queryset.exclude(condition)
    return queryset


def recent_foods(user, limit=6):
    """The member's most recently logged foods, newest first."""
    rows = (
        MealItem.objects.filter(meal__user=user)
        .values("food_id")
        .annotate(last_logged=Max("meal__date"), uses=Count("id"))
        .order_by("-last_logged", "-uses")[:limit]
    )
    ids = [row["food_id"] for row in rows]
    if not ids:
        return []
    foods = {
        food.pk: food
        for food in Food.objects.filter(pk__in=ids).select_related("category")
    }
    return [foods[pk] for pk in ids if pk in foods]


def favourite_food_ids(user):
    return set(user.favourite_foods.values_list("food_id", flat=True))


def recommended_foods(user, meal_type, limit=4, day=None):
    """Explainable, rule-based suggestions: no model, no medical claims.

    Ranking prefers foods the member already logs at this meal, then saved
    favourites, then foods whose serving fits the remaining calories. Allergies
    and disliked foods are removed first.
    """
    profile = user.profile
    day = day or timezone.localdate()
    queryset = (
        Food.objects.active()
        .select_related("category")
        .suitable_for(profile.dietary_preference)
    )
    queryset = _exclude_preferences(queryset, profile)

    consumed = (
        DailyNutritionSummary.objects.filter(user=user, date=day)
        .values_list("calories", flat=True)
        .first()
        or Decimal("0")
    )
    remaining = max(Decimal("0"), Decimal(profile.daily_calorie_goal) - consumed)
    favourite_ids = favourite_food_ids(user)

    rows = list(
        queryset.annotate(
            meal_uses=Count(
                "meal_items", filter=Q(meal_items__meal__meal_type=meal_type)
            ),
            total_uses=Count("meal_items"),
        )[:200]
    )

    def value(food):
        serving_calories = (
            Decimal(food.calories) * Decimal(food.serving_size_g) / Decimal("100")
        )
        points = food.meal_uses * 12 + food.total_uses * 2
        if food.pk in favourite_ids:
            points += 30
        if remaining > 0 and serving_calories <= remaining:
            points += 15
        elif remaining <= 0:
            points -= 10
        points += float(food.protein_g) / 10
        return points

    rows.sort(key=lambda food: (-value(food), food.name))
    return rows[:limit]
