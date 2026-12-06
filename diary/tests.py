import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from foods.models import Food, FoodCategory

from .models import Meal, MealItem, WaterLog
from .services import recent_foods, recommended_foods


class ExportCsvTests(TestCase):
    def setUp(self):
        self.category = FoodCategory.objects.create(name="Test category")
        self.today_food = Food.objects.create(
            name="Test roti",
            category=self.category,
            calories=Decimal("100"),
            protein_g=Decimal("3"),
            carbs_g=Decimal("18"),
            fat_g=Decimal("2"),
            fibre_g=Decimal("1"),
        )
        self.yesterday_food = Food.objects.create(
            name="Yesterday poha",
            category=self.category,
            calories=Decimal("120"),
        )
        self.other_food = Food.objects.create(
            name="Other user food",
            category=self.category,
            calories=Decimal("90"),
        )

        self.user = User.objects.create_user("export-user", password="password123")
        self.other_user = User.objects.create_user("other-user", password="password123")

        today = timezone.localdate()
        yesterday = today - timedelta(days=1)
        meal = Meal.objects.create(user=self.user, date=today, meal_type="lunch")
        MealItem.objects.create(meal=meal, food=self.today_food, quantity_g=Decimal("100"))
        old_meal = Meal.objects.create(
            user=self.user, date=yesterday, meal_type="breakfast"
        )
        MealItem.objects.create(
            meal=old_meal, food=self.yesterday_food, quantity_g=Decimal("100")
        )
        other_meal = Meal.objects.create(
            user=self.other_user, date=today, meal_type="lunch"
        )
        MealItem.objects.create(
            meal=other_meal, food=self.other_food, quantity_g=Decimal("100")
        )
        WaterLog.objects.create(user=self.user, date=today, amount_ml=250)
        WaterLog.objects.create(user=self.other_user, date=today, amount_ml=500)

        self.client.force_login(self.user)

    def _csv_text(self, response):
        return b"".join(response.streaming_content).decode("utf-8-sig")

    def test_export_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("diary:export_csv"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_export_contains_only_the_signed_in_users_data(self):
        response = self.client.get(reverse("diary:export_csv"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment;", response["Content-Disposition"])

        text = self._csv_text(response)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0][0], "record_type")
        self.assertIn("Test roti", text)
        self.assertIn("Water", text)
        self.assertNotIn("Other user food", text)
        self.assertNotIn("500", text)

    def test_export_respects_the_start_date(self):
        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("diary:export_csv"), {"start": today})

        text = self._csv_text(response)
        self.assertIn("Test roti", text)
        self.assertNotIn("Yesterday poha", text)

    def test_export_includes_meal_and_water_rows(self):
        response = self.client.get(reverse("diary:export_csv"))
        rows = list(csv.reader(io.StringIO(self._csv_text(response))))
        record_types = {row[0] for row in rows[1:] if row}

        self.assertEqual(record_types, {"meal", "water"})


class RecentAndRecommendedTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("plan-user", password="password123")
        profile = self.user.profile
        profile.dietary_preference = "vegetarian"
        profile.allergies = "peanut"
        profile.save()

        self.category = FoodCategory.objects.create(name="Plan test")
        self.safe = Food.objects.create(
            name="Safe dal",
            category=self.category,
            calories=Decimal("100"),
            protein_g=Decimal("9"),
            diet_type="vegetarian",
            serving_size_g=Decimal("150"),
        )
        self.allergy = Food.objects.create(
            name="Peanut chikki",
            category=self.category,
            calories=Decimal("500"),
            diet_type="vegetarian",
            allergens="peanut",
        )
        self.recent = Food.objects.create(
            name="Recent roti",
            category=self.category,
            calories=Decimal("300"),
            diet_type="vegetarian",
        )
        self.client.force_login(self.user)

    def test_recent_foods_returns_the_newest_first(self):
        today = timezone.localdate()
        meal = Meal.objects.create(user=self.user, date=today, meal_type="lunch")
        MealItem.objects.create(meal=meal, food=self.recent, quantity_g=Decimal("100"))

        items = recent_foods(self.user)

        self.assertEqual(items[0].pk, self.recent.pk)

    def test_recommendations_exclude_allergens(self):
        foods = recommended_foods(self.user, "lunch")
        ids = [food.pk for food in foods]

        self.assertNotIn(self.allergy.pk, ids)

    def test_add_food_page_shows_recents_and_the_scanner(self):
        today = timezone.localdate()
        meal = Meal.objects.create(user=self.user, date=today, meal_type="lunch")
        MealItem.objects.create(meal=meal, food=self.recent, quantity_g=Decimal("100"))

        response = self.client.get(
            reverse("diary:add_food", args=[today.isoformat()]), {"meal": "lunch"}
        )

        self.assertContains(response, "Recently logged")
        self.assertContains(response, "Scan barcode")
        self.assertContains(response, "Suggested for lunch")
        self.assertContains(response, 'data-scan-meal="lunch"')
        self.assertContains(response, 'data-scan-date="')
