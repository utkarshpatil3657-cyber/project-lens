from django.shortcuts import redirect, render

from foods.models import Food
from recipes.models import Recipe


def landing(request):
    if request.user.is_authenticated:
        return redirect("diary:dashboard")
    featured_foods = (
        Food.objects.active().select_related("category").order_by("-calories")[:6]
    )
    featured_recipes = Recipe.objects.filter(is_published=True)[:3]
    return render(
        request,
        "core/landing.html",
        {
            "featured_foods": featured_foods,
            "featured_recipes": featured_recipes,
            "food_count": Food.objects.active().count(),
            "recipe_count": Recipe.objects.filter(is_published=True).count(),
        },
    )


def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    return render(request, "errors/500.html", status=500)
