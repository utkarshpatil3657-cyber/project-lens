from decimal import Decimal

from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.utils import to_decimal


class FoodCategory(models.Model):
    """A shelf in the food database: dals, breads, dairy and so on."""

    TONE_CHOICES = [
        ("leaf", "Leaf"),
        ("sand", "Sand"),
        ("clay", "Clay"),
        ("sky", "Sky"),
        ("plum", "Plum"),
    ]

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    icon = models.CharField(
        max_length=40,
        default="bi-basket",
        help_text="A Bootstrap Icons class, for example bi-basket or bi-egg-fried.",
    )
    description = models.CharField(max_length=160, blank=True)
    tone = models.CharField(max_length=10, choices=TONE_CHOICES, default="leaf")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "food categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"{reverse('foods:list')}?category={self.slug}"


class FoodQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def search(self, term):
        """Tokenised search with synonym expansion.

        Each token becomes an OR group of its synonyms, and all groups must
        match (AND). This keeps "whole milk" precise while letting "curd" find
        a row whose alias says "yoghurt".
        """
        if not term:
            return self
        from .search import query_terms

        condition = models.Q()
        for alternatives in query_terms(term):
            inner = models.Q()
            for token in alternatives:
                inner |= (
                    models.Q(name__icontains=token)
                    | models.Q(aliases__icontains=token)
                    | models.Q(description__icontains=token)
                    | models.Q(category__name__icontains=token)
                )
            condition &= inner
        return self.filter(condition)

    def suitable_for(self, diet):
        if not diet:
            return self
        if diet == "vegan":
            return self.filter(diet_type="vegan")
        if diet == "vegetarian":
            return self.filter(diet_type__in=["vegan", "vegetarian"])
        if diet == "eggetarian":
            return self.filter(diet_type__in=["vegan", "vegetarian", "eggetarian"])
        return self


class Food(models.Model):
    """Nutrition values are stored per 100 g, the unit on every Indian label."""

    DIET_CHOICES = [
        ("vegan", "Vegan"),
        ("vegetarian", "Vegetarian"),
        ("eggetarian", "Contains egg"),
        ("non_vegetarian", "Non-vegetarian"),
    ]

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    category = models.ForeignKey(FoodCategory, on_delete=models.PROTECT, related_name="foods")
    description = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="foods/%Y/%m/", blank=True)
    aliases = models.CharField(
        max_length=240,
        blank=True,
        help_text="Other names for search, comma separated. For example: chapati, phulka.",
    )
    allergens = models.CharField(
        max_length=200,
        blank=True,
        help_text="Common allergens, comma separated. For example: milk, wheat, nuts.",
    )
    barcode = models.CharField(
        max_length=32,
        blank=True,
        db_index=True,
        help_text="EAN-8, EAN-13 or UPC-A code for packaged foods.",
    )

    serving_size_g = models.DecimalField(
        max_digits=7, decimal_places=1, default=100,
        help_text="Weight of one usual serving, in grams.",
    )
    serving_label = models.CharField(
        max_length=60, default="100 g", help_text="For example: 1 katori (150 g)."
    )

    calories = models.DecimalField(max_digits=7, decimal_places=1, help_text="kcal per 100 g")
    protein_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    carbs_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    fat_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    fibre_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)

    diet_type = models.CharField(max_length=20, choices=DIET_CHOICES, default="vegetarian")
    source = models.CharField(
        max_length=180, default="IFCT 2017",
        help_text="Where these values come from, for example IFCT 2017 or USDA FoodData Central.",
    )
    is_estimated = models.BooleanField(
        default=False,
        help_text="Tick when the dish is a home-style average rather than a published value.",
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="foods_added"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = FoodQuerySet.as_manager()

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:120] or "food"
            slug = base
            counter = 2
            while Food.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("foods:detail", args=[self.slug])

    def nutrition_for(self, quantity_g):
        """Scale every value from per-100 g to the quantity being logged."""
        quantity = Decimal(str(quantity_g or 0))
        ratio = quantity / Decimal("100")
        return {
            "calories": to_decimal(self.calories * ratio),
            "protein_g": to_decimal(self.protein_g * ratio),
            "carbs_g": to_decimal(self.carbs_g * ratio),
            "fat_g": to_decimal(self.fat_g * ratio),
            "fibre_g": to_decimal(self.fibre_g * ratio),
        }

    @property
    def serving_nutrition(self):
        return self.nutrition_for(self.serving_size_g)

    @property
    def is_vegetarian(self):
        return self.diet_type in {"vegan", "vegetarian"}

    @property
    def source_label(self):
        return f"Estimated from {self.source}" if self.is_estimated else self.source


class FavouriteFood(models.Model):
    """A food a member saved for quick logging. One row per user and food."""

    user = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="favourite_foods"
    )
    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="favourites")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "food")]
        ordering = ["-created_at"]
        verbose_name = "favourite food"
        verbose_name_plural = "favourite foods"

    def __str__(self):
        return f"{self.user} likes {self.food}"
