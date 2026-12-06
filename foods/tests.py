from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import FavouriteFood, Food, FoodCategory


class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = FoodCategory.objects.create(name="Dairy")
        cls.curd = Food.objects.create(
            name="Curd, whole milk",
            category=cls.category,
            calories=Decimal("61"),
            protein_g=Decimal("3.2"),
            aliases="yogurt, yoghurt, dahi",
            allergens="milk",
        )
        cls.paneer = Food.objects.create(
            name="Paneer, full fat",
            category=cls.category,
            calories=Decimal("265"),
            protein_g=Decimal("18.3"),
            aliases="cottage cheese",
            allergens="milk",
        )
        cls.roti = Food.objects.create(
            name="Whole wheat roti",
            category=cls.category,
            calories=Decimal("297"),
            aliases="chapati, chapatti, phulka",
        )

    def test_synonym_matches_an_alias(self):
        results = list(Food.objects.active().search("yogurt"))
        self.assertIn(self.curd, results)

    def test_multiple_tokens_are_all_required(self):
        results = list(Food.objects.active().search("whole milk"))
        self.assertIn(self.curd, results)
        self.assertNotIn(self.paneer, results)

    def test_suggest_handles_a_typo(self):
        response = self.client.get(reverse("foods:suggest"), {"q": "panner"})
        self.assertEqual(response.status_code, 200)
        names = [row["name"] for row in response.json()["results"]]
        self.assertIn("Paneer, full fat", names)

    def test_suggest_returns_nothing_for_an_empty_query(self):
        response = self.client.get(reverse("foods:suggest"), {"q": ""})
        self.assertEqual(response.json()["results"], [])


class BarcodeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = FoodCategory.objects.create(name="Packaged")
        cls.food = Food.objects.create(
            name="Toned milk",
            category=cls.category,
            calories=Decimal("58"),
            barcode="2000000000017",
        )

    def test_local_barcode_lookup(self):
        response = self.client.get(
            reverse("foods:barcode_lookup"),
            {"barcode": "2000000000017", "meal": "lunch"},
        )
        data = response.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "library")
        self.assertEqual(data["food"]["name"], "Toned milk")
        self.assertIn("/diary/", data["food"]["log_url"])
        self.assertIn("meal=lunch", data["food"]["log_url"])

    def test_local_barcode_lookup_includes_nutrition(self):
        response = self.client.get(
            reverse("foods:barcode_lookup"), {"barcode": "2000000000017"}
        )
        food = response.json()["food"]
        for key in (
            "calories",
            "protein_g",
            "carbs_g",
            "fat_g",
            "fibre_g",
            "serving_label",
            "diet",
            "source",
        ):
            self.assertIn(key, food)
        self.assertEqual(food["calories"], "58.0")

    def test_unknown_meal_falls_back_to_breakfast(self):
        response = self.client.get(
            reverse("foods:barcode_lookup"),
            {"barcode": "2000000000017", "meal": "midnight"},
        )
        self.assertIn("meal=breakfast", response.json()["food"]["log_url"])

    def test_barcode_lookup_forwards_date(self):
        from django.utils import timezone
        target = timezone.localdate().isoformat()
        response = self.client.get(
            reverse("foods:barcode_lookup"),
            {"barcode": "2000000000017", "meal": "lunch", "date": target},
        )
        data = response.json()
        self.assertTrue(data["found"])
        self.assertIn(target, data["food"]["log_url"])

    def test_invalid_barcode_returns_400(self):
        response = self.client.get(
            reverse("foods:barcode_lookup"), {"barcode": "12"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["found"])

    @mock.patch("foods.views.lookup_open_food_facts")
    def test_external_preview_is_not_marked_as_local(self, lookup):
        lookup.return_value = {
            "barcode": "8901030865278",
            "name": "Demo snack",
            "brand": "Demo",
            "calories": 500.0,
            "protein_g": 4.0,
            "carbs_g": 60.0,
            "fat_g": 25.0,
            "fibre_g": 2.0,
            "source": "Open Food Facts",
            "is_estimated": True,
        }
        response = self.client.get(
            reverse("foods:barcode_lookup"), {"barcode": "8901030865278"}
        )
        data = response.json()
        self.assertFalse(data["found"])
        self.assertEqual(data["external"]["source"], "Open Food Facts")

    @mock.patch("foods.views.lookup_open_food_facts", return_value=None)
    def test_unknown_barcode(self, lookup):
        response = self.client.get(
            reverse("foods:barcode_lookup"), {"barcode": "8901030865278"}
        )
        self.assertFalse(response.json()["found"])
        self.assertIsNone(response.json()["external"])


class FavouriteFoodTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("fav-user", password="password123")
        self.category = FoodCategory.objects.create(name="Dairy")
        self.food = Food.objects.create(
            name="Curd", category=self.category, calories=Decimal("61")
        )
        self.client.force_login(self.user)

    def test_toggle_favourite_adds_then_removes(self):
        url = reverse("foods:toggle_favourite", args=[self.food.slug])
        response = self.client.post(url)
        self.assertRedirects(response, self.food.get_absolute_url())
        self.assertTrue(
            FavouriteFood.objects.filter(user=self.user, food=self.food).exists()
        )

        self.client.post(url)
        self.assertFalse(
            FavouriteFood.objects.filter(user=self.user, food=self.food).exists()
        )

    def test_anonymous_cannot_favourite(self):
        self.client.logout()
        response = self.client.post(
            reverse("foods:toggle_favourite", args=[self.food.slug])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
