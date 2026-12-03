"""Seed the database with Indian foods, six recipes and a demo member.

    python manage.py seed_data

Safe to run more than once: rows are matched by name and updated in place.
"""
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import UserProfile
from accounts.services import apply_estimated_targets
from diary.models import MealItem, WaterLog
from diary.services import add_food_to_diary, add_water
from foods.models import Food, FoodCategory
from recipes.models import FavouriteRecipe, Recipe

CATEGORIES = [
    ("Breads and grains", "bi-basket2", "sand", "Rotis, parathas, dosas and breads.", 1),
    ("Rice and millets", "bi-flower1", "leaf", "Rice, biryani and grain bowls.", 2),
    ("Dals and legumes", "bi-basket", "clay", "Dal, rajma, chole and sambar.", 3),
    ("Vegetables", "bi-flower2", "leaf", "Sabzis, greens and salads.", 4),
    ("Paneer and dairy", "bi-droplet", "sky", "Paneer, curd, milk and ghee.", 5),
    ("Eggs and meat", "bi-egg", "clay", "Eggs, chicken and fish.", 6),
    ("Fruits", "bi-apple", "plum", "Whole fruit, not juice.", 7),
    ("Breakfast and snacks", "bi-cup-hot", "sand", "Chai, samosa, dhokla and nuts.", 8),
    ("Beverages", "bi-cup-straw", "sky", "Lassi, coconut water and more.", 9),
]

# name, category, serving label, serving g, kcal, protein, carbs, fat, fibre, diet, source, estimated
FOODS = [
    ("Whole wheat roti", "Breads and grains", "1 roti (40 g)", 40, 297, 9.5, 46.0, 7.5, 6.5, "vegetarian", "IFCT 2017", False),
    ("Plain paratha", "Breads and grains", "1 paratha (60 g)", 60, 330, 6.5, 45.0, 13.5, 4.0, "vegetarian", "Home-style average", True),
    ("Dosa", "Breads and grains", "1 dosa (90 g)", 90, 168, 4.0, 28.0, 5.0, 2.0, "vegetarian", "Home-style average", True),
    ("Idli", "Breads and grains", "2 idlis (100 g)", 100, 130, 4.5, 26.0, 0.5, 1.5, "vegetarian", "IFCT 2017", False),
    ("Vegetable poha", "Breads and grains", "1 plate (200 g)", 200, 130, 2.6, 25.0, 3.5, 1.2, "vegetarian", "Home-style average", True),
    ("Upma", "Breads and grains", "1 bowl (200 g)", 200, 140, 3.5, 22.0, 4.5, 2.5, "vegetarian", "Home-style average", True),
    ("Oats", "Breads and grains", "1 bowl, dry (40 g)", 40, 389, 16.9, 66.3, 6.9, 10.6, "vegan", "USDA FoodData Central", False),
    ("White rice, cooked", "Rice and millets", "1 katori (150 g)", 150, 130, 2.7, 28.2, 0.3, 0.4, "vegan", "USDA FoodData Central", False),
    ("Brown rice, cooked", "Rice and millets", "1 katori (150 g)", 150, 123, 2.7, 25.6, 1.0, 1.6, "vegan", "USDA FoodData Central", False),
    ("Khichdi", "Rice and millets", "1 bowl (200 g)", 200, 120, 4.5, 20.0, 2.5, 2.5, "vegetarian", "Home-style average", True),
    ("Chicken biryani", "Rice and millets", "1 plate (250 g)", 250, 190, 8.0, 24.0, 7.0, 1.5, "non_vegetarian", "Home-style average", True),
    ("Toor dal, cooked", "Dals and legumes", "1 katori (150 g)", 150, 116, 7.0, 18.0, 1.5, 5.0, "vegetarian", "IFCT 2017", False),
    ("Moong dal, cooked", "Dals and legumes", "1 katori (150 g)", 150, 105, 7.0, 18.0, 0.4, 4.0, "vegan", "IFCT 2017", False),
    ("Rajma, cooked", "Dals and legumes", "1 katori (150 g)", 150, 127, 8.7, 22.8, 0.5, 6.4, "vegan", "USDA FoodData Central", False),
    ("Chole, cooked", "Dals and legumes", "1 katori (150 g)", 150, 164, 8.9, 27.4, 2.6, 7.6, "vegan", "USDA FoodData Central", False),
    ("Sambar", "Dals and legumes", "1 bowl (150 g)", 150, 60, 3.0, 8.0, 1.5, 2.0, "vegetarian", "Home-style average", True),
    ("Mixed vegetable sabzi", "Vegetables", "1 katori (150 g)", 150, 110, 3.0, 12.0, 5.5, 3.5, "vegetarian", "Home-style average", True),
    ("Aloo sabzi", "Vegetables", "1 katori (150 g)", 150, 120, 2.2, 18.0, 4.5, 2.0, "vegetarian", "Home-style average", True),
    ("Palak paneer", "Vegetables", "1 katori (150 g)", 150, 160, 8.0, 6.0, 11.0, 2.0, "vegetarian", "Home-style average", True),
    ("Spinach, raw", "Vegetables", "1 cup (30 g)", 30, 23, 2.9, 3.6, 0.4, 2.2, "vegan", "USDA FoodData Central", False),
    ("Cucumber", "Vegetables", "1 cup (100 g)", 100, 15, 0.7, 3.6, 0.1, 0.5, "vegan", "USDA FoodData Central", False),
    ("Paneer, full fat", "Paneer and dairy", "50 g cubes", 50, 265, 18.3, 3.4, 20.8, 0.0, "vegetarian", "USDA FoodData Central", False),
    ("Curd, whole milk", "Paneer and dairy", "1 katori (150 g)", 150, 61, 3.2, 4.7, 3.3, 0.0, "vegetarian", "USDA FoodData Central", False),
    ("Toned milk", "Paneer and dairy", "1 glass (240 ml)", 240, 58, 3.0, 4.8, 3.0, 0.0, "vegetarian", "IFCT 2017", False),
    ("Ghee", "Paneer and dairy", "1 tsp (5 g)", 5, 900, 0.0, 0.0, 100.0, 0.0, "vegetarian", "USDA FoodData Central", False),
    ("Egg, boiled", "Eggs and meat", "1 egg (50 g)", 50, 155, 13.0, 1.1, 11.0, 0.0, "eggetarian", "USDA FoodData Central", False),
    ("Chicken breast, grilled", "Eggs and meat", "1 breast (120 g)", 120, 165, 31.0, 0.0, 3.6, 0.0, "non_vegetarian", "USDA FoodData Central", False),
    ("Tandoori chicken", "Eggs and meat", "2 pieces (150 g)", 150, 166, 25.0, 3.0, 6.0, 0.0, "non_vegetarian", "Home-style average", True),
    ("Fish curry", "Eggs and meat", "1 katori (150 g)", 150, 150, 12.0, 5.0, 9.0, 1.0, "non_vegetarian", "Home-style average", True),
    ("Banana", "Fruits", "1 medium (118 g)", 118, 89, 1.1, 22.8, 0.3, 2.6, "vegan", "USDA FoodData Central", False),
    ("Apple", "Fruits", "1 medium (182 g)", 182, 52, 0.3, 13.8, 0.2, 2.4, "vegan", "USDA FoodData Central", False),
    ("Papaya", "Fruits", "1 cup (145 g)", 145, 43, 0.5, 10.8, 0.3, 1.7, "vegan", "USDA FoodData Central", False),
    ("Samosa", "Breakfast and snacks", "1 piece (60 g)", 60, 308, 5.0, 32.0, 17.5, 2.0, "vegetarian", "Home-style average", True),
    ("Dhokla", "Breakfast and snacks", "2 pieces (60 g)", 60, 160, 5.0, 26.0, 3.5, 2.0, "vegetarian", "Home-style average", True),
    ("Besan chilla", "Breakfast and snacks", "1 chilla (70 g)", 70, 180, 7.0, 20.0, 8.0, 3.0, "vegetarian", "Home-style average", True),
    ("Almonds", "Breakfast and snacks", "10 almonds (12 g)", 12, 579, 21.2, 21.6, 49.9, 12.5, "vegan", "USDA FoodData Central", False),
    ("Masala chai", "Breakfast and snacks", "1 cup (150 ml)", 150, 60, 1.8, 8.0, 2.0, 0.0, "vegetarian", "Home-style average", True),
    ("Sweet lassi", "Beverages", "1 glass (200 ml)", 200, 90, 2.5, 13.0, 2.5, 0.0, "vegetarian", "Home-style average", True),
    ("Coconut water", "Beverages", "1 glass (250 ml)", 250, 19, 0.7, 3.7, 0.2, 1.1, "vegan", "USDA FoodData Central", False),
]

# Search aliases, allergens and sample barcodes.
# The barcodes use the 200-299 "internal use" EAN prefix so they cannot collide
# with a real retail product. They exist only to demonstrate the scanner.
EXTRAS = {
    "Whole wheat roti": {"aliases": "chapati, chapatti, phulka, rotli"},
    "Vegetable poha": {"aliases": "pohe, flattened rice", "allergens": "peanut"},
    "Idli": {"aliases": "idly"},
    "Dosa": {"aliases": "dose, dosai"},
    "Paneer, full fat": {"aliases": "cottage cheese"},
    "Curd, whole milk": {"aliases": "yogurt, yoghurt, dahi", "allergens": "milk"},
    "Toned milk": {"aliases": "doodh", "allergens": "milk", "barcode": "2000000000017"},
    "Ghee": {"aliases": "clarified butter", "allergens": "milk"},
    "Masala chai": {"aliases": "tea, chai", "allergens": "milk", "barcode": "2000000000024"},
    "Sweet lassi": {"aliases": "yogurt drink", "allergens": "milk", "barcode": "2000000000031"},
    "Rajma, cooked": {"aliases": "kidney beans"},
    "Chole, cooked": {"aliases": "chickpeas, chana"},
    "Toor dal, cooked": {"aliases": "dal, daal, dhal, lentil"},
    "Almonds": {"aliases": "badam", "allergens": "nuts"},
    "Egg, boiled": {"aliases": "anda"},
    "Chicken breast, grilled": {"aliases": "murgh"},
    "Fish curry": {"aliases": "machli"},
}

RECIPES = [
    {
        "title": "Masala Oats Bowl",
        "summary": "A ten-minute breakfast with oats, vegetables and a spoon of curd.",
        "meal_type": "breakfast",
        "diet_type": "vegetarian",
        "prep_minutes": 5,
        "cook_minutes": 10,
        "servings": 2,
        "calories": 310,
        "protein_g": 14,
        "carbs_g": 42,
        "fat_g": 10,
        "fibre_g": 8,
        "image_static": "img/recipes/masala-oats.jpg",
        "tags": "high fibre, breakfast, one pan",
        "ingredients": "1 cup rolled oats\n1 small onion, chopped\n1 tomato, chopped\n1 green chilli, slit\n1/2 tsp turmeric\n1/2 tsp cumin seeds\n2 cups water\n1 tbsp curd\nCoriander and roasted peanuts to finish",
        "instructions": "Toast the cumin seeds in a dry pan for 30 seconds.\nAdd onion and green chilli, cook until soft.\nStir in tomato, turmeric and salt for two minutes.\nAdd oats and water, simmer for five minutes until thick.\nFinish with curd, coriander and peanuts.",
        "description": "Oats take on the same tadka as upma, so breakfast feels familiar without the refined semolina.",
    },
    {
        "title": "Paneer Tikka Salad",
        "summary": "Charred paneer and cucumber with mint chutney, ready in half an hour.",
        "meal_type": "lunch",
        "diet_type": "vegetarian",
        "prep_minutes": 20,
        "cook_minutes": 12,
        "servings": 2,
        "calories": 340,
        "protein_g": 22,
        "carbs_g": 14,
        "fat_g": 23,
        "fibre_g": 4,
        "image_static": "img/recipes/paneer-tikka-salad.jpg",
        "tags": "high protein, low carb, lunch",
        "ingredients": "200 g paneer, cubed\n1/2 cup thick curd\n1 tsp red chilli powder\n1/2 tsp garam masala\n1 cucumber, diced\n1 tomato, deseeded and diced\n1/4 red onion, sliced\n2 tbsp mint chutney\nLemon juice and salt",
        "instructions": "Mix curd, chilli powder, garam masala and salt.\nCoat the paneer and rest for 15 minutes.\nGrill or pan-fry the paneer until charred at the edges.\nToss cucumber, tomato and onion with lemon and salt.\nTop with paneer and mint chutney.",
        "description": "A salad that still feels like a meal, with enough protein to hold a working afternoon.",
    },
    {
        "title": "Moong Dal Chilla",
        "summary": "Savory lentil pancakes with curd, good for breakfast or a light dinner.",
        "meal_type": "breakfast",
        "diet_type": "vegetarian",
        "prep_minutes": 15,
        "cook_minutes": 15,
        "servings": 2,
        "calories": 280,
        "protein_g": 16,
        "carbs_g": 32,
        "fat_g": 9,
        "fibre_g": 6,
        "image_static": "img/recipes/moong-dal-chilla.jpg",
        "tags": "high protein, gluten free, breakfast",
        "ingredients": "1 cup moong dal, soaked for 4 hours\n1 green chilli\n1 inch ginger\n1/2 tsp cumin seeds\n1/4 tsp turmeric\n1 tbsp oil\n1/2 cup curd\nMint chutney to serve",
        "instructions": "Drain the dal and blend with chilli, ginger, cumin and turmeric.\nAdd a little water to make a pourable batter.\nSpread a ladle on a hot non-stick pan and drizzle oil.\nCook for two minutes on each side.\nServe with curd and mint chutney.",
        "description": "The batter can be blended the night before, which makes the morning a ten-minute job.",
    },
    {
        "title": "Vegetable Poha",
        "summary": "Flattened rice with peanuts, curry leaves and lemon, a Maharashtrian staple.",
        "meal_type": "breakfast",
        "diet_type": "vegan",
        "prep_minutes": 10,
        "cook_minutes": 15,
        "servings": 2,
        "calories": 260,
        "protein_g": 6,
        "carbs_g": 44,
        "fat_g": 7,
        "fibre_g": 4,
        "image_static": "img/recipes/vegetable-poha.jpg",
        "tags": "vegan, breakfast, quick",
        "ingredients": "2 cups poha\n1 onion, chopped\n1 potato, small dice\n1/2 cup peas\n1 tsp mustard seeds\n10 curry leaves\n1/4 tsp turmeric\n2 tbsp peanuts\n1 tbsp oil\nLemon juice",
        "instructions": "Rinse the poha in a sieve until soft, then leave to drain.\nHeat oil, pop the mustard seeds, add curry leaves and peanuts.\nAdd onion, potato and peas, and cook for six minutes.\nStir in turmeric and the poha, and warm through.\nFinish with lemon juice and coriander.",
        "description": "Rinse the poha quickly. If it sits in water it turns to paste.",
    },
    {
        "title": "Chana Palak",
        "summary": "Chickpeas and spinach in a ginger tomato gravy, made for a weeknight.",
        "meal_type": "dinner",
        "diet_type": "vegan",
        "prep_minutes": 10,
        "cook_minutes": 25,
        "servings": 3,
        "calories": 290,
        "protein_g": 14,
        "carbs_g": 38,
        "fat_g": 9,
        "fibre_g": 10,
        "image_static": "img/recipes/chana-palak.jpg",
        "tags": "vegan, high fibre, dinner",
        "ingredients": "2 cups chickpeas, cooked\n200 g spinach, chopped\n1 onion, chopped\n2 tomatoes, pureed\n1 tbsp ginger garlic paste\n1 tsp cumin seeds\n1 tsp coriander powder\n1/2 tsp garam masala\n1 tbsp oil",
        "instructions": "Heat oil and toast the cumin seeds.\nCook onion until golden, then add ginger garlic paste.\nAdd tomato puree and the ground spices, cook for six minutes.\nAdd chickpeas and a cup of water, simmer for ten minutes.\nFold in spinach and cook until just wilted.",
        "description": "Tinned chickpeas work well here. Drain and rinse them before they go in.",
    },
    {
        "title": "Tandoori Chicken with Mint Yogurt",
        "summary": "Oven-roasted chicken with a quick mint yogurt, high in protein and low in carbs.",
        "meal_type": "dinner",
        "diet_type": "non_vegetarian",
        "prep_minutes": 20,
        "cook_minutes": 25,
        "servings": 2,
        "calories": 380,
        "protein_g": 42,
        "carbs_g": 8,
        "fat_g": 20,
        "fibre_g": 1,
        "image_static": "img/recipes/tandoori-chicken.jpg",
        "tags": "high protein, low carb, dinner",
        "ingredients": "500 g chicken drumsticks\n1/2 cup curd\n1 tbsp tandoori masala\n1 tsp ginger garlic paste\n1/2 tsp salt\n1 tsp lemon juice\n1/2 cup curd, for the dip\n2 tbsp mint chutney\n1 cucumber, grated",
        "instructions": "Mix curd, tandoori masala, ginger garlic paste, salt and lemon.\nMarinate the chicken for at least an hour.\nRoast at 220 C for 25 minutes, turning once.\nSqueeze cucumber and stir into curd with mint chutney.\nRest the chicken for five minutes before serving.",
        "description": "A hot oven and a wire rack give the char without a tandoor.",
    },
]

DEMO_DAYS = [
    # offset, breakfast, lunch, dinner, snacks
    (0, [("Idli", 100), ("Sambar", 150)], [("White rice, cooked", 150), ("Toor dal, cooked", 150), ("Palak paneer", 100)], [], [("Masala chai", 150)]),
    (1, [("Vegetable poha", 200), ("Masala chai", 150)], [("Whole wheat roti", 80), ("Mixed vegetable sabzi", 150), ("Curd, whole milk", 100)], [("Khichdi", 250)], [("Banana", 118)]),
    (2, [("Oats", 40), ("Toned milk", 200)], [("White rice, cooked", 150), ("Rajma, cooked", 150)], [("Whole wheat roti", 80), ("Aloo sabzi", 150)], [("Apple", 182), ("Almonds", 12)]),
    (3, [("Dosa", 90), ("Sambar", 150)], [("Chicken biryani", 250)], [("Tandoori chicken", 150), ("Cucumber", 100)], [("Sweet lassi", 200)]),
    (4, [("Besan chilla", 140)], [("Brown rice, cooked", 150), ("Chole, cooked", 150)], [("Whole wheat roti", 80), ("Palak paneer", 150)], [("Papaya", 145)]),
    (5, [("Idli", 100), ("Sambar", 150)], [("White rice, cooked", 150), ("Fish curry", 150)], [("Khichdi", 200)], [("Masala chai", 150), ("Dhokla", 60)]),
    (6, [("Upma", 200)], [("Whole wheat roti", 80), ("Paneer, full fat", 100), ("Cucumber", 100)], [("Moong dal, cooked", 150), ("Brown rice, cooked", 150)], [("Banana", 118)]),
    (7, [("Vegetable poha", 200)], [("White rice, cooked", 150), ("Toor dal, cooked", 150), ("Mixed vegetable sabzi", 150)], [("Whole wheat roti", 80), ("Egg, boiled", 100)], [("Apple", 182)]),
    (8, [("Oats", 40), ("Banana", 118)], [("Chicken breast, grilled", 120), ("Cucumber", 100)], [("Whole wheat roti", 80), ("Palak paneer", 150)], [("Almonds", 12)]),
    (9, [("Dosa", 90), ("Sambar", 150)], [("White rice, cooked", 150), ("Rajma, cooked", 150)], [("Khichdi", 200)], [("Masala chai", 150)]),
]


class Command(BaseCommand):
    help = "Load sample Indian foods, recipes and a demo account."

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-demo", action="store_true", help="Only seed foods and recipes."
        )

    def handle(self, *args, **options):
        self.stdout.write("Seeding categories and foods...")
        categories = {}
        for name, icon, tone, description, order in CATEGORIES:
            category, _ = FoodCategory.objects.update_or_create(
                name=name,
                defaults={
                    "icon": icon,
                    "tone": tone,
                    "description": description,
                    "sort_order": order,
                },
            )
            categories[name] = category

        created_foods = 0
        for row in FOODS:
            (
                name, category, serving_label, serving_g, calories, protein,
                carbs, fat, fibre, diet, source, estimated,
            ) = row
            food, created = Food.objects.update_or_create(
                name=name,
                defaults={
                    "category": categories[category],
                    "serving_label": serving_label,
                    "serving_size_g": Decimal(serving_g),
                    "calories": Decimal(calories),
                    "protein_g": Decimal(protein),
                    "carbs_g": Decimal(carbs),
                    "fat_g": Decimal(fat),
                    "fibre_g": Decimal(fibre),
                    "diet_type": diet,
                    "source": source,
                    "is_estimated": estimated,
                    "is_active": True,
                    **EXTRAS.get(name, {}),
                },
            )
            created_foods += 1 if created else 0
        self.stdout.write(f"  {len(FOODS)} foods ready ({created_foods} new).")

        credits = {}
        credits_path = Path(settings.BASE_DIR) / "static" / "img" / "credits.json"
        if credits_path.exists():
            try:
                credits = {item["file"].split("/")[-1]: item for item in json.loads(credits_path.read_text("utf-8"))}
            except (ValueError, KeyError):
                credits = {}

        created_recipes = 0
        for data in RECIPES:
            image_name = data["image_static"].split("/")[-1]
            credit = credits.get(image_name, {})
            credit_text = ""
            if credit:
                credit_text = f"{credit.get('author', 'Wikimedia Commons')}, {credit.get('license', '')}".strip(", ")
            recipe, created = Recipe.objects.update_or_create(
                title=data["title"],
                defaults={
                    **data,
                    "image_credit": credit_text,
                    "is_published": True,
                },
            )
            created_recipes += 1 if created else 0
        self.stdout.write(f"  {len(RECIPES)} recipes ready ({created_recipes} new).")

        if options["skip_demo"]:
            return

        self.stdout.write("Seeding the demo account...")
        demo, created = User.objects.get_or_create(
            username="demo",
            defaults={
                "email": "demo@example.com",
                "first_name": "Aarav",
                "last_name": "Sharma",
            },
        )
        if created:
            demo.set_password("nutrilife123")
            demo.save()
        profile, _ = UserProfile.objects.get_or_create(user=demo)
        profile.date_of_birth = timezone.localdate() - timedelta(days=365 * 23 + 120)
        profile.gender = "male"
        profile.height_cm = Decimal("174")
        profile.weight_kg = Decimal("71")
        profile.activity_level = "moderate"
        profile.goal = "maintain"
        profile.dietary_preference = "vegetarian"
        profile.onboarded = True
        profile.units = "metric"
        profile.water_goal_ml = 3000
        profile.cup_size_ml = 250
        apply_estimated_targets(profile)
        profile.save()

        MealItem.objects.filter(meal__user=demo).delete()
        WaterLog.objects.filter(user=demo).delete()
        food_map = {food.name: food for food in Food.objects.all()}
        today = timezone.localdate()

        for offset, breakfast, lunch, dinner, snacks in DEMO_DAYS:
            day = today - timedelta(days=offset)
            for meal_type, rows in (
                ("breakfast", breakfast), ("lunch", lunch), ("dinner", dinner), ("snack", snacks),
            ):
                for food_name, grams in rows:
                    food = food_map.get(food_name)
                    if food:
                        add_food_to_diary(demo, food, grams, meal_type, day)
            if offset != 0:
                add_water(demo, 2000, day)
            else:
                add_water(demo, 1250, day)

        for recipe in Recipe.objects.all()[:3]:
            FavouriteRecipe.objects.get_or_create(user=demo, recipe=recipe)

        self.stdout.write(
            self.style.SUCCESS(
                "Demo account ready. Sign in with demo / nutrilife123"
            )
        )
