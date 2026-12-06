from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import FavouriteRecipe, Recipe


def recipe_list(request):
    recipes = Recipe.objects.filter(is_published=True)
    query = (request.GET.get("q") or "").strip()
    meal = (request.GET.get("meal") or "").strip()
    tag = (request.GET.get("tag") or "").strip()
    saved_only = request.GET.get("saved") == "1"

    if query:
        recipes = recipes.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(tags__icontains=query)
        )
    if meal:
        recipes = recipes.filter(meal_type=meal)
    if tag:
        recipes = recipes.filter(tags__icontains=tag)

    favourite_ids = set()
    if request.user.is_authenticated:
        favourite_ids = set(
            FavouriteRecipe.objects.filter(user=request.user).values_list("recipe_id", flat=True)
        )
    if saved_only and request.user.is_authenticated:
        recipes = recipes.filter(pk__in=favourite_ids)

    recipes = recipes.distinct().order_by("title")
    paginator = Paginator(recipes, 9)
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "recipes/list.html",
        {
            "page_obj": page,
            "recipes": page.object_list,
            "query": query,
            "meal": meal,
            "tag": tag,
            "saved_only": saved_only,
            "favourite_ids": favourite_ids,
            "querystring": params.urlencode(),
            "meal_choices": Recipe.MEAL_CHOICES,
            "total_recipes": paginator.count,
        },
    )


def recipe_detail(request, slug):
    recipe = get_object_or_404(Recipe.objects.filter(is_published=True), slug=slug)
    is_favourite = (
        request.user.is_authenticated
        and FavouriteRecipe.objects.filter(user=request.user, recipe=recipe).exists()
    )
    related = (
        Recipe.objects.filter(is_published=True, meal_type=recipe.meal_type)
        .exclude(pk=recipe.pk)
        .order_by("?")[:3]
    )
    return render(
        request,
        "recipes/detail.html",
        {"recipe": recipe, "is_favourite": is_favourite, "related": related},
    )


@login_required
@require_POST
def toggle_favourite(request, slug):
    recipe = get_object_or_404(Recipe.objects.filter(is_published=True), slug=slug)
    try:
        favourite, created = FavouriteRecipe.objects.get_or_create(user=request.user, recipe=recipe)
    except IntegrityError:
        # Rapid double-tap on mobile: already exists, treat as remove.
        FavouriteRecipe.objects.filter(user=request.user, recipe=recipe).delete()
        messages.info(request, f"Removed {recipe.title} from your saved recipes.")
        next_url = request.POST.get("next") or ""
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(next_url)
        return redirect(reverse("recipes:detail", args=[slug]))
    if created:
        messages.success(request, f"Saved {recipe.title} to your recipes.")
    else:
        favourite.delete()
        messages.info(request, f"Removed {recipe.title} from your saved recipes.")

    next_url = request.POST.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(reverse("recipes:detail", args=[slug]))
