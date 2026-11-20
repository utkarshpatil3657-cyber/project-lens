from django.conf import settings
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify


class Recipe(models.Model):
    MEAL_CHOICES = [
        ("breakfast", "Breakfast"),
        ("lunch", "Lunch"),
        ("dinner", "Dinner"),
        ("snack", "Snack"),
    ]
    DIET_CHOICES = [
        ("vegan", "Vegan"),
        ("vegetarian", "Vegetarian"),
        ("eggetarian", "Contains egg"),
        ("non_vegetarian", "Non-vegetarian"),
    ]

    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    summary = models.CharField(max_length=200, help_text="One line that says what the dish is.")
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="recipes/%Y/%m/", blank=True)
    image_static = models.CharField(
        max_length=200, blank=True,
        help_text="Path under /static/ for a bundled photo, for example img/recipes/vegetable-poha.jpg",
    )
    image_credit = models.CharField(max_length=200, blank=True)

    meal_type = models.CharField(max_length=12, choices=MEAL_CHOICES, default="lunch")
    diet_type = models.CharField(max_length=20, choices=DIET_CHOICES, default="vegetarian")
    prep_minutes = models.PositiveSmallIntegerField(default=10)
    cook_minutes = models.PositiveSmallIntegerField(default=15)
    servings = models.PositiveSmallIntegerField(default=2)

    ingredients = models.TextField(help_text="One ingredient per line.")
    instructions = models.TextField(help_text="One step per line.")

    calories = models.PositiveIntegerField(help_text="kcal per serving")
    protein_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    carbs_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    fat_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    fibre_g = models.DecimalField(max_digits=6, decimal_places=1, default=0)

    tags = models.CharField(max_length=160, blank=True, help_text="Comma separated, for example high protein, one pan")
    is_published = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recipes_added",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:120] or "recipe"
            slug = base
            counter = 2
            while Recipe.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("recipes:detail", args=[self.slug])

    @property
    def photo_url(self):
        if self.image:
            return self.image.url
        if self.image_static:
            return static(self.image_static)
        return ""

    @property
    def total_minutes(self):
        return self.prep_minutes + self.cook_minutes

    @property
    def ingredient_list(self):
        return [line.strip() for line in self.ingredients.splitlines() if line.strip()]

    @property
    def step_list(self):
        return [line.strip() for line in self.instructions.splitlines() if line.strip()]

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]


class FavouriteRecipe(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourite_recipes"
    )
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="favourites")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="one_favourite_per_recipe")
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} saved {self.recipe.title}"
