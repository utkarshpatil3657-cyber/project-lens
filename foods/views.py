import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, F
from django.db.models.functions import Abs
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.utils import today

from diary.services import parse_date
from .external import lookup_open_food_facts
from .models import FavouriteFood, Food, FoodCategory
from .search import suggest as suggest_foods

SORT_OPTIONS = {
    "name": "name",
    "calories_low": "calories",
    "calories_high": "-calories",
    "protein": "-protein_g",
    "recent": "-created_at",
}


def _food_payload(food, meal_type="breakfast", day=None):
    log_date = day or today()
    log_url = reverse("diary:log_food", args=[log_date.isoformat(), food.slug])
    return {
        "name": food.name,
        "slug": food.slug,
        "category": food.category.name,
        "calories": str(food.calories),
        "protein_g": str(food.protein_g),
        "carbs_g": str(food.carbs_g),
        "fat_g": str(food.fat_g),
        "fibre_g": str(food.fibre_g),
        "serving_size_g": str(food.serving_size_g),
        "serving_label": food.serving_label,
        "diet": food.get_diet_type_display(),
        "source": food.source_label,
        "is_estimated": food.is_estimated,
        "detail_url": food.get_absolute_url(),
        "log_url": f"{log_url}?meal={meal_type}",
    }


def food_list(request):
    foods = Food.objects.active().select_related("category")
    categories = FoodCategory.objects.annotate(food_count=Count("foods"))

    query = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    diet = (request.GET.get("diet") or "").strip()
    sort = request.GET.get("sort") or "name"
    active_category = None

    if query:
        foods = foods.search(query)
    if category_slug:
        active_category = get_object_or_404(FoodCategory, slug=category_slug)
        foods = foods.filter(category=active_category)
    if diet:
        foods = foods.suitable_for(diet)
    foods = foods.order_by(SORT_OPTIONS.get(sort, "name"))

    paginator = Paginator(foods, 12)
    page = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)
    querystring = params.urlencode()

    favourite_ids = set()
    if request.user.is_authenticated:
        favourite_ids = set(
            request.user.favourite_foods.values_list("food_id", flat=True)
        )

    return render(
        request,
        "foods/list.html",
        {
            "page_obj": page,
            "foods": page.object_list,
            "categories": categories,
            "query": query,
            "active_category": active_category,
            "diet": diet,
            "sort": sort,
            "total_foods": paginator.count,
            "querystring": querystring,
            "favourite_ids": favourite_ids,
        },
    )


def food_detail(request, slug):
    food = get_object_or_404(
        Food.objects.active().select_related("category"), slug=slug
    )
    related = (
        Food.objects.active()
        .filter(category=food.category)
        .exclude(pk=food.pk)
        .annotate(calorie_gap=Abs(F("calories") - food.calories))
        .order_by("calorie_gap", "name")[:4]
    )
    is_favourite = False
    if request.user.is_authenticated:
        is_favourite = FavouriteFood.objects.filter(
            user=request.user, food=food
        ).exists()
    return render(
        request,
        "foods/detail.html",
        {"food": food, "related": related, "is_favourite": is_favourite},
    )


def suggest(request):
    """JSON autocomplete used by the food search and the add-food screen."""
    query = (request.GET.get("q") or "").strip()
    diet = (request.GET.get("diet") or "").strip()
    foods = Food.objects.active().select_related("category")
    if request.user.is_authenticated and not diet:
        diet = request.user.profile.dietary_preference
    if diet:
        foods = foods.suitable_for(diet)
    results = [_food_payload(food) for food in suggest_foods(query, foods)]
    return JsonResponse({"query": query, "results": results})


def barcode_lookup(request):
    """Look up a barcode locally, then fall back to Open Food Facts preview."""
    raw = request.GET.get("barcode") or ""
    barcode = re.sub(r"\D", "", raw)
    if not 8 <= len(barcode) <= 14:
        return JsonResponse(
            {"found": False, "error": "Enter an 8 to 14 digit barcode."}, status=400
        )

    meal_type = request.GET.get("meal") or "breakfast"
    if meal_type not in {"breakfast", "lunch", "dinner", "snack"}:
        meal_type = "breakfast"

    day = parse_date(request.GET.get("date"))

    food = (
        Food.objects.active()
        .select_related("category")
        .filter(barcode=barcode)
        .first()
    )
    if food:
        return JsonResponse(
            {
                "found": True,
                "source": "library",
                "food": _food_payload(food, meal_type, day),
            }
        )

    external = lookup_open_food_facts(barcode)
    return JsonResponse({"found": False, "source": "openfoodfacts", "external": external})


@login_required
@require_POST
def toggle_favourite(request, slug):
    food = get_object_or_404(Food.objects.active(), slug=slug)
    try:
        favourite, created = FavouriteFood.objects.get_or_create(
            user=request.user, food=food
        )
    except IntegrityError:
        # Rapid double-tap on mobile: already exists, treat as remove.
        FavouriteFood.objects.filter(user=request.user, food=food).delete()
        messages.info(request, f"Removed {food.name} from your favourites.")
        next_url = request.POST.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}
        ):
            return redirect(next_url)
        return redirect(food.get_absolute_url())
    if created:
        messages.success(request, f"Saved {food.name} to your favourites.")
    else:
        favourite.delete()
        messages.info(request, f"Removed {food.name} from your favourites.")

    next_url = request.POST.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}
    ):
        return redirect(next_url)
    return redirect(food.get_absolute_url())
