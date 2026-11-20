from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.utils import percent, percent_raw, to_decimal
from foods.models import Food, FoodCategory
from recipes.models import Recipe

from .forms import LogFoodForm, QuickAddForm, WaterForm
from .models import DailyNutritionSummary, MealItem, WaterLog
from .services import (
    MEAL_ORDER,
    add_food_to_diary,
    add_water,
    get_analytics,
    get_day,
    get_series,
    parse_date,
    suggested_foods,
)


def _day_url(day, anchor=None):
    url = reverse("diary:diary_day", args=[day.isoformat()])
    return f"{url}#{anchor}" if anchor else url


@login_required
def dashboard(request):
    day = timezone.localdate()
    data = get_day(request.user, day)
    week = get_series(request.user, day, 7)
    logged = [row for row in week if row["logged"]]
    data["week"] = week
    data["week_average"] = round(sum(row["calories"] for row in logged) / len(logged)) if logged else 0
    data["week_chart"] = {"rows": week, "goal": data["targets"]["calories"]}
    data["saved_recipes"] = Recipe.objects.filter(
        favourites__user=request.user, is_published=True
    )[:2]
    hour = timezone.localtime().hour
    if hour < 12:
        data["greeting"] = "Good morning"
    elif hour < 17:
        data["greeting"] = "Good afternoon"
    else:
        data["greeting"] = "Good evening"
    data["water_form"] = WaterForm(initial={"amount_ml": request.user.profile.cup_size_ml})
    data["quick_add"] = request.GET.get("add")
    data["yesterday"] = day - timedelta(days=1)
    return render(request, "diary/dashboard.html", data)


@login_required
def diary_day(request, date_str=None):
    day = parse_date(date_str)
    data = get_day(request.user, day)
    data["prev_day"] = day - timedelta(days=1)
    data["next_day"] = day + timedelta(days=1)
    data["is_today"] = day == timezone.localdate()
    data["water_form"] = WaterForm(initial={"amount_ml": request.user.profile.cup_size_ml})
    data["meal_order"] = MEAL_ORDER
    return render(request, "diary/day.html", data)


@login_required
def add_food(request, date_str=None):
    day = parse_date(date_str)
    meal_type = request.GET.get("meal", "breakfast")
    if meal_type not in MEAL_ORDER:
        meal_type = "breakfast"
    foods = Food.objects.active().select_related("category")
    query = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    if query:
        foods = foods.search(query)
    if category_slug:
        foods = foods.filter(category__slug=category_slug)
    foods = foods.suitable_for(request.user.profile.dietary_preference)
    paginator = Paginator(foods.order_by("name"), 8)
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "diary/add_food.html",
        {
            "date": day,
            "meal_type": meal_type,
            "meal_label": dict((key, label) for key, label in [("breakfast", "Breakfast"), ("lunch", "Lunch"), ("dinner", "Dinner"), ("snack", "Snacks")])[meal_type],
            "meal_choices": [("breakfast", "Breakfast"), ("lunch", "Lunch"), ("dinner", "Dinner"), ("snack", "Snacks")],
            "page_obj": page,
            "foods": page.object_list,
            "categories": FoodCategory.objects.annotate(food_count=Count("foods")),
            "query": query,
            "active_category": category_slug,
            "querystring": params.urlencode(),
            "total_foods": paginator.count,
        },
    )


@login_required
def log_food(request, date_str, slug):
    day = parse_date(date_str)
    food = get_object_or_404(Food.objects.active(), slug=slug)
    initial_meal = request.GET.get("meal", "breakfast")
    if initial_meal not in MEAL_ORDER:
        initial_meal = "breakfast"
    form = LogFoodForm(
        request.POST or None,
        food=food,
        initial={"meal_type": initial_meal, "quantity_g": food.serving_size_g},
    )
    if request.method == "POST" and form.is_valid():
        add_food_to_diary(
            request.user,
            food,
            form.cleaned_data["quantity_g"],
            form.cleaned_data["meal_type"],
            day,
        )
        messages.success(
            request,
            f"{food.name} added to {form.cleaned_data['meal_type']}.",
        )
        return redirect(_day_url(day, f"meal-{form.cleaned_data['meal_type']}"))
    return render(
        request,
        "diary/log_food.html",
        {"food": food, "form": form, "date": day, "meal_type": initial_meal},
    )


@login_required
@require_POST
def quick_add(request):
    form = QuickAddForm(request.POST)
    if not form.is_valid():
        messages.error(request, "That food could not be added. Please try again.")
        return redirect("diary:dashboard")
    food = get_object_or_404(Food.objects.active(), pk=form.cleaned_data["food_id"])
    day = form.cleaned_data.get("date") or timezone.localdate()
    quantity = form.cleaned_data.get("quantity_g") or food.serving_size_g
    add_food_to_diary(request.user, food, quantity, form.cleaned_data["meal_type"], day)
    messages.success(request, f"{food.name} added to {form.cleaned_data['meal_type']}.")
    return redirect(_day_url(day, f"meal-{form.cleaned_data['meal_type']}"))


@login_required
@require_POST
def delete_item(request, item_id):
    item = get_object_or_404(MealItem, pk=item_id, meal__user=request.user)
    day = item.meal.date
    meal_type = item.meal.meal_type
    name = item.food_name or item.food.name
    item.delete()
    messages.success(request, f"{name} removed from your diary.")
    return redirect(_day_url(day, f"meal-{meal_type}"))


@login_required
@require_POST
def water_add(request):
    form = WaterForm(request.POST)
    day = parse_date(request.POST.get("date"))
    if not form.is_valid():
        messages.error(request, "Choose an amount between 50 ml and 2000 ml.")
        return redirect(_day_url(day, "water"))
    add_water(request.user, form.cleaned_data["amount_ml"], day)
    messages.success(request, f"{form.cleaned_data['amount_ml']} ml of water logged.")
    return redirect(_day_url(day, "water"))


@login_required
@require_POST
def water_undo(request):
    day = parse_date(request.POST.get("date"))
    log = WaterLog.objects.filter(user=request.user, date=day).first()
    if log:
        amount = log.amount_ml
        log.delete()
        messages.info(request, f"Removed the last {amount} ml.")
    else:
        messages.info(request, "There is no water logged for this day.")
    return redirect(_day_url(day, "water"))


@login_required
def analytics(request):
    try:
        days = int(request.GET.get("range", 7))
    except (TypeError, ValueError):
        days = 7
    if days not in {7, 14, 30}:
        days = 7
    data = get_analytics(request.user, days)
    data["chart"] = {
        "rows": data["series"],
        "goal": data["targets"]["calories"],
        "macro": data["macro_share"],
    }
    return render(request, "diary/analytics.html", data)
