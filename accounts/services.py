"""Calorie and macro targets estimated with the Mifflin-St Jeor equation.

These are estimates for a student project, not medical advice. Every screen
that shows them says so and points to the profile settings where the member
can set their own targets.
"""
from decimal import Decimal, ROUND_HALF_UP

ACTIVITY_FACTORS = {
    "sedentary": Decimal("1.2"),
    "light": Decimal("1.375"),
    "moderate": Decimal("1.55"),
    "active": Decimal("1.725"),
}

GOAL_FACTORS = {
    "lose": Decimal("0.85"),
    "maintain": Decimal("1.0"),
    "gain": Decimal("1.10"),
}


def _round_to(value, step):
    value = Decimal(value)
    return int((value / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step)


def estimate_targets(profile):
    """Return calorie, protein, carb, fat and fibre targets for a profile."""
    weight = profile.weight_kg or Decimal("65")
    height = profile.height_cm or Decimal("170")
    age = profile.age or 30

    if profile.gender == "male":
        base = Decimal(10) * weight + Decimal("6.25") * height - Decimal(5) * age + 5
    elif profile.gender == "female":
        base = Decimal(10) * weight + Decimal("6.25") * height - Decimal(5) * age - 161
    else:
        base = Decimal(10) * weight + Decimal("6.25") * height - Decimal(5) * age - 78

    factor = ACTIVITY_FACTORS.get(profile.activity_level, Decimal("1.375"))
    goal_factor = GOAL_FACTORS.get(profile.goal, Decimal("1.0"))
    calories = base * factor * goal_factor
    calories = max(1200, min(4000, calories))
    calories = _round_to(calories, 10)

    protein_per_kg = Decimal("1.8") if profile.goal == "gain" else Decimal("1.6")
    protein = int((weight * protein_per_kg).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    fat = int((Decimal(calories) * Decimal("0.27") / 9).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    carbs = int(
        ((Decimal(calories) - protein * 4 - fat * 9) / 4).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    fibre = int((Decimal(calories) / 1000 * 14).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    water_goal_ml = _round_to(
        max(1500, min(4500, weight * Decimal("35"))), 50
    )

    return {
        "daily_calorie_goal": calories,
        "protein_goal_g": max(40, protein),
        "carb_goal_g": max(50, carbs),
        "fat_goal_g": max(25, fat),
        "fibre_goal_g": max(15, fibre),
        "water_goal_ml": water_goal_ml,
    }


def apply_estimated_targets(profile):
    for field, value in estimate_targets(profile).items():
        setattr(profile, field, value)
    return profile
