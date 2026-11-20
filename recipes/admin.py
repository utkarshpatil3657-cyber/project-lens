from django.contrib import admin

from .models import FavouriteRecipe, Recipe


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ("title", "meal_type", "diet_type", "calories", "total_minutes", "is_published")
    list_filter = ("meal_type", "diet_type", "is_published")
    search_fields = ("title", "summary", "tags", "ingredients")
    prepopulated_fields = {"slug": ("title",)}
    list_editable = ("is_published",)
    fieldsets = (
        ("Recipe", {"fields": ("title", "slug", "summary", "description", "meal_type", "diet_type")}),
        ("Photo", {"fields": ("image", "image_static", "image_credit")}),
        ("Time and servings", {"fields": ("prep_minutes", "cook_minutes", "servings", "tags")}),
        ("Method", {"fields": ("ingredients", "instructions")}),
        ("Nutrition per serving", {
            "fields": ("calories", "protein_g", "carbs_g", "fat_g", "fibre_g")
        }),
        ("Publishing", {"fields": ("is_published", "created_by")}),
    )

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(FavouriteRecipe)
class FavouriteRecipeAdmin(admin.ModelAdmin):
    list_display = ("user", "recipe", "created_at")
    search_fields = ("user__username", "recipe__title")
    autocomplete_fields = ("user", "recipe")
