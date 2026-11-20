from django.contrib import admin

from .models import DailyNutritionSummary, Meal, MealItem, WaterLog


class MealItemInline(admin.TabularInline):
    model = MealItem
    extra = 0
    autocomplete_fields = ("food",)
    fields = ("food", "quantity_g", "food_name")


@admin.register(Meal)
class MealAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "meal_type", "item_count", "calories")
    list_filter = ("meal_type", "date")
    search_fields = ("user__username", "user__email")
    date_hierarchy = "date"
    inlines = [MealItemInline]
    autocomplete_fields = ("user",)

    @admin.display(description="Items")
    def item_count(self, obj):
        return obj.item_count

    @admin.display(description="Calories")
    def calories(self, obj):
        return obj.calories


@admin.register(MealItem)
class MealItemAdmin(admin.ModelAdmin):
    list_display = ("food_name", "meal", "quantity_g", "calories")
    list_filter = ("meal__meal_type",)
    search_fields = ("food_name", "food__name", "meal__user__username")
    autocomplete_fields = ("food", "meal")


@admin.register(WaterLog)
class WaterLogAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "amount_ml", "created_at")
    list_filter = ("date",)
    search_fields = ("user__username",)
    date_hierarchy = "date"


@admin.register(DailyNutritionSummary)
class DailyNutritionSummaryAdmin(admin.ModelAdmin):
    list_display = (
        "user", "date", "calories", "protein_g", "carbs_g", "fat_g",
        "fibre_g", "water_ml", "meals_logged",
    )
    list_filter = ("date",)
    search_fields = ("user__username", "user__email")
    date_hierarchy = "date"
    readonly_fields = ("updated_at",)
