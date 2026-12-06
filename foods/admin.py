from django.contrib import admin
from django.db.models import Count

from .models import Food, FoodCategory


@admin.register(FoodCategory)
class FoodCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "tone", "food_count", "sort_order")
    list_editable = ("tone", "sort_order")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_food_count=Count("foods"))

    @admin.display(description="Foods", ordering="_food_count")
    def food_count(self, obj):
        return obj._food_count


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = (
        "name", "category", "calories", "protein_g", "carbs_g", "fat_g",
        "diet_type", "is_estimated", "is_active",
    )
    list_filter = ("category", "diet_type", "is_estimated", "is_active")
    search_fields = ("name", "description", "category__name", "aliases", "barcode", "allergens")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("is_active", "is_estimated")
    list_select_related = ("category",)
    fieldsets = (
        ("Identity", {"fields": ("name", "slug", "category", "description", "image")}),
        ("Barcodes and search", {"fields": ("barcode", "aliases", "allergens")}),
        ("Serving", {"fields": ("serving_label", "serving_size_g")}),
        ("Per 100 g", {"fields": ("calories", "protein_g", "carbs_g", "fat_g", "fibre_g")}),
        ("Diet and source", {"fields": ("diet_type", "source", "is_estimated", "is_active", "created_by")}),
    )
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
