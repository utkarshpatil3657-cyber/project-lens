from datetime import date

from django.conf import settings
from django.db import models
from django.urls import reverse


class UserProfile(models.Model):
    """Everything about a member that is not part of Django's User model."""

    GENDER_CHOICES = [
        ("female", "Female"),
        ("male", "Male"),
        ("other", "Prefer not to say"),
    ]
    ACTIVITY_CHOICES = [
        ("sedentary", "Mostly sitting"),
        ("light", "Light activity, 1 to 2 workouts a week"),
        ("moderate", "Moderate activity, 3 to 4 workouts a week"),
        ("active", "Very active, 5 or more workouts a week"),
    ]
    GOAL_CHOICES = [
        ("lose", "Lose weight"),
        ("maintain", "Maintain weight"),
        ("gain", "Gain muscle"),
    ]
    DIET_CHOICES = [
        ("vegetarian", "Vegetarian"),
        ("eggetarian", "Vegetarian with eggs"),
        ("non_vegetarian", "Non-vegetarian"),
        ("vegan", "Vegan"),
    ]
    UNIT_CHOICES = [
        ("metric", "Metric (kg, cm, ml)"),
        ("imperial", "Imperial (lb, in, fl oz)"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    avatar = models.ImageField(upload_to="avatars/%Y/%m/", blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    activity_level = models.CharField(max_length=12, choices=ACTIVITY_CHOICES, default="light")
    goal = models.CharField(max_length=10, choices=GOAL_CHOICES, default="maintain")

    daily_calorie_goal = models.PositiveIntegerField(default=2000)
    protein_goal_g = models.PositiveIntegerField(default=120)
    carb_goal_g = models.PositiveIntegerField(default=230)
    fat_goal_g = models.PositiveIntegerField(default=65)
    fibre_goal_g = models.PositiveIntegerField(default=30)
    water_goal_ml = models.PositiveIntegerField(default=2500)
    cup_size_ml = models.PositiveIntegerField(default=250)

    units = models.CharField(max_length=10, choices=UNIT_CHOICES, default="metric")
    dietary_preference = models.CharField(
        max_length=20, choices=DIET_CHOICES, default="vegetarian"
    )
    allergies = models.CharField(
        max_length=200, blank=True, help_text="Separate allergies with commas."
    )
    disliked_foods = models.CharField(
        max_length=200, blank=True, help_text="Foods you would rather not see."
    )

    email_reminders = models.BooleanField(default=True)
    weekly_report = models.BooleanField(default=True)
    water_reminders = models.BooleanField(default=False)

    onboarded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "user profile"
        verbose_name_plural = "user profiles"

    def __str__(self):
        return f"{self.display_name} profile"

    @property
    def display_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def initials(self):
        name = self.display_name.strip()
        parts = [part for part in name.split(" ") if part]
        if not parts:
            return "N"
        if len(parts) == 1:
            return parts[0][:1].upper()
        return (parts[0][:1] + parts[-1][:1]).upper()

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        span = date.today() - self.date_of_birth
        return int(span.days // 365.25)

    @property
    def bmi(self):
        if not self.height_cm or not self.weight_kg or self.height_cm <= 0:
            return None
        metres = self.height_cm / 100
        return round(float(self.weight_kg) / (float(metres) ** 2), 1)

    @property
    def bmi_label(self):
        bmi = self.bmi
        if bmi is None:
            return "Add your height and weight"
        if bmi < 18.5:
            return "Under the healthy range"
        if bmi < 25:
            return "In the healthy range"
        if bmi < 30:
            return "Above the healthy range"
        return "Well above the healthy range"

    @property
    def water_cups(self):
        if not self.cup_size_ml:
            return 10
        return max(1, round(self.water_goal_ml / self.cup_size_ml))

    def get_absolute_url(self):
        return reverse("accounts:profile")
