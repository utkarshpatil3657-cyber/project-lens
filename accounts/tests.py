import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from diary.models import DailyNutritionSummary, Meal, MealItem, WaterLog
from foods.models import Food, FoodCategory


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="reset-user",
            email="reset@example.com",
            password="OldPassword123!",
        )

    def test_reset_email_is_sent_for_a_known_address(self):
        response = self.client.post(
            reverse("accounts:password_reset"), {"email": self.user.email}
        )

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("password-reset", mail.outbox[0].body)
        self.assertIn("reset-user", mail.outbox[0].body)

    def test_unknown_address_does_not_reveal_whether_an_account_exists(self):
        response = self.client.post(
            reverse("accounts:password_reset"), {"email": "nobody@example.com"}
        )

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_login_page_links_to_password_reset(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, "Forgot your password?")
        self.assertContains(response, reverse("accounts:password_reset"))

    def test_reset_link_changes_the_password(self):
        self.client.post(
            reverse("accounts:password_reset"), {"email": self.user.email}
        )
        reset_url = re.search(
            r"http://testserver(/accounts/password-reset/\S+)",
            mail.outbox[0].body,
        ).group(1)

        response = self.client.get(reset_url)
        self.assertEqual(response.status_code, 302)
        set_password_url = response.url

        response = self.client.post(
            set_password_url,
            {
                "new_password1": "BrandNewPassword123!",
                "new_password2": "BrandNewPassword123!",
            },
        )

        self.assertRedirects(
            response, reverse("accounts:password_reset_complete")
        )
        self.assertTrue(
            self.client.login(
                username=self.user.username,
                password="BrandNewPassword123!",
            )
        )


class DeleteAccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="delete-user",
            email="delete@example.com",
            password="CorrectPassword123!",
        )
        self.category = FoodCategory.objects.create(name="Test category")
        self.food = Food.objects.create(
            name="Test roti",
            category=self.category,
            calories=Decimal("100"),
        )
        self.meal = Meal.objects.create(
            user=self.user, date=timezone.localdate(), meal_type="lunch"
        )
        MealItem.objects.create(meal=self.meal, food=self.food, quantity_g=Decimal("100"))
        WaterLog.objects.create(
            user=self.user, date=timezone.localdate(), amount_ml=250
        )
        self.client.force_login(self.user)

    def test_wrong_password_keeps_the_account(self):
        response = self.client.post(
            reverse("accounts:delete_account"),
            {"password": "wrong-password", "confirm": "on"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_correct_password_deletes_the_account_and_diary(self):
        user_id = self.user.pk

        response = self.client.post(
            reverse("accounts:delete_account"),
            {"password": "CorrectPassword123!", "confirm": "on"},
        )

        self.assertRedirects(response, reverse("core:landing"))
        self.assertFalse(User.objects.filter(pk=user_id).exists())
        self.assertFalse(Meal.objects.filter(user_id=user_id).exists())
        self.assertFalse(WaterLog.objects.filter(user_id=user_id).exists())
        self.assertFalse(
            DailyNutritionSummary.objects.filter(user_id=user_id).exists()
        )

    def test_confirmation_is_required(self):
        response = self.client.post(
            reverse("accounts:delete_account"),
            {"password": "CorrectPassword123!"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_anonymous_user_is_redirected(self):
        self.client.logout()
        response = self.client.get(reverse("accounts:delete_account"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
