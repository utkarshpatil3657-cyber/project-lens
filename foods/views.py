from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from .models import Food, FoodCategory

SORT_OPTIONS = {
    "name": "name",
    "calories_low": "calories",
    "calories_high": "-calories",
    "protein": "-protein_g",
    "recent": "-created_at",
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
        },
    )


def food_detail(request, slug):
    food = get_object_or_404(Food.objects.active().select_related("category"), slug=slug)
    related = (
        Food.objects.active()
        .filter(category=food.category)
        .exclude(pk=food.pk)
        .order_by("?")[:4]
    )
    return render(request, "foods/detail.html", {"food": food, "related": related})
