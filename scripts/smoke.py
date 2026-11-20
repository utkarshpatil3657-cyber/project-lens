"""Render every page with the Django test client and report failures.

    python scripts/smoke.py

Run from the project root, after migrate and seed_data.
"""
import os
import sys
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nutrilife.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.test import Client  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.utils import timezone  # noqa: E402
from django.conf import settings  # noqa: E402

from foods.models import Food  # noqa: E402
from recipes.models import Recipe  # noqa: E402

if "testserver" not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ["testserver"]

client = Client()
today = timezone.localdate().isoformat()
food = Food.objects.first()
recipe = Recipe.objects.first()

public_urls = [
    reverse("core:landing"),
    reverse("accounts:login"),
    reverse("accounts:register"),
    reverse("foods:list"),
    reverse("foods:detail", args=[food.slug]),
    reverse("recipes:list"),
    reverse("recipes:detail", args=[recipe.slug]),
]

auth_urls = [
    reverse("diary:dashboard"),
    reverse("diary:diary_today"),
    reverse("diary:diary_day", args=[today]),
    reverse("diary:add_food", args=[today]),
    reverse("diary:log_food", args=[today, food.slug]),
    reverse("diary:analytics"),
    reverse("diary:analytics") + "?range=30",
    reverse("accounts:profile"),
    reverse("accounts:profile_edit"),
    reverse("accounts:settings"),
    reverse("accounts:password_change"),
    reverse("accounts:onboarding"),
    reverse("recipes:list") + "?saved=1",
]

failures = 0


def check(url, expected=(200,)):
    global failures
    try:
        response = client.get(url, follow=True)
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print(f"FAIL {url} -> {type(exc).__name__}: {exc}")
        return
    if response.status_code not in expected:
        failures += 1
        print(f"FAIL {url} -> {response.status_code}")
    else:
        print(f"ok   {url} -> {response.status_code}")


print("Public pages")
for url in public_urls:
    check(url)

print("\nSigned in as demo")
user = User.objects.filter(username="demo").first()
if user is None:
    print("FAIL demo user missing; run seed_data")
    sys.exit(1)
client.force_login(user)
for url in auth_urls:
    check(url)

print("\nWrites")
food = Food.objects.active().first()
add_url = reverse("diary:log_food", args=[today, food.slug])
response = client.post(add_url, {"meal_type": "snack", "quantity_g": "55"}, follow=True)
print(("ok   " if response.status_code == 200 else "FAIL ") + f"log food -> {response.status_code}")

response = client.post(reverse("diary:water_add"), {"amount_ml": "300", "date": today}, follow=True)
print(("ok   " if response.status_code == 200 else "FAIL ") + f"add water -> {response.status_code}")

response = client.post(reverse("recipes:favourite", args=[recipe.slug]), {"next": reverse("recipes:list")}, follow=True)
print(("ok   " if response.status_code == 200 else "FAIL ") + f"toggle favourite -> {response.status_code}")

print("\n404 page")
client.logout()
check("/this-page-does-not-exist/", expected=(404,))

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)
