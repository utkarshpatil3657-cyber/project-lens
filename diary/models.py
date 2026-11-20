from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.utils import to_decimal
from foods.models import Food


class Meal(models.Model):
    """One meal slot on one day. A user has at most one of each type per day."""

    MEAL_TYPES = [
        ("breakfast", "Breakfast"),
        ("lunch", "Lunch"),
        ("dinner", "Dinner"),
        ("snack", "Snacks"),
    ]
    MEAL_ICONS = {
        "breakfast": "bi-sunrise",
        "lunch": "bi-sun",
        "dinner": "bi-moon-stars",
        "snack": "bi-cup-hot",
    }

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="meals")
    date = models.DateField(default=timezone.localdate)
    meal_type = models.CharField(max_length=12, choices=MEAL_TYPES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "meal_type"]
        constraints = [
            models.UniqueConstraint(fields=["user", "date", "meal_type"], name="one_meal_per_slot")
        ]

    def __str__(self):
        return f"{self.user.username} {self.get_meal_type_display()} {self.date}"

    @property
    def icon(self):
        return self.MEAL_ICONS.get(self.meal_type, "bi-egg-fried")

    @property
    def calories(self):
        return to_decimal(sum((item.calories for item in self.items.all()), Decimal("0")))

    @property
    def item_count(self):
        return self.items.count()


class MealItem(models.Model):
    """A food logged into a meal, with its own quantity in grams."""

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="items")
    food = models.ForeignKey(Food, on_delete=models.PROTECT, related_name="meal_items")
    food_name = models.CharField(max_length=120, blank=True)
    quantity_g = models.DecimalField(
        max_digits=7, decimal_places=1,
        validators=[MinValueValidator(1), MaxValueValidator(5000)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.quantity_g} g {self.food_name or self.food.name}"

    def save(self, *args, **kwargs):
        if not self.food_name:
            self.food_name = self.food.name
        super().save(*args, **kwargs)

    @property
    def nutrition(self):
        return self.food.nutrition_for(self.quantity_g)

    @property
    def calories(self):
        return self.nutrition["calories"]

    @property
    def protein_g(self):
        return self.nutrition["protein_g"]

    @property
    def carbs_g(self):
        return self.nutrition["carbs_g"]

    @property
    def fat_g(self):
        return self.nutrition["fat_g"]

    @property
    def fibre_g(self):
        return self.nutrition["fibre_g"]

    def get_absolute_url(self):
        return reverse("diary:diary_day", args=[self.meal.date.isoformat()])


class WaterLog(models.Model):
    """Each glass of water is a row, so it can be undone one at a time."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="water_logs")
    date = models.DateField(default=timezone.localdate)
    amount_ml = models.PositiveIntegerField(
        validators=[MinValueValidator(50), MaxValueValidator(2000)]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.amount_ml} ml on {self.date}"


class DailyNutritionSummary(models.Model):
    """A cached total per day, refreshed whenever the diary or water changes."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_summaries"
    )
    date = models.DateField(default=timezone.localdate)
    calories = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    protein_g = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    carbs_g = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    fat_g = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    fibre_g = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    water_ml = models.PositiveIntegerField(default=0)
    meals_logged = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="one_summary_per_day")
        ]
        verbose_name_plural = "daily nutrition summaries"

    def __str__(self):
        return f"{self.user.username} {self.date}: {self.calories} kcal"

    @property
    def has_food(self):
        return self.calories > 0
