from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = "Profile and targets"
    fieldsets = (
        ("About", {"fields": ("avatar", "date_of_birth", "gender", "height_cm", "weight_kg")}),
        ("Goals", {
            "fields": (
                "activity_level", "goal", "daily_calorie_goal", "protein_goal_g",
                "carb_goal_g", "fat_goal_g", "fibre_goal_g",
            )
        }),
        ("Water and units", {"fields": ("water_goal_ml", "cup_size_ml", "units")}),
        ("Preferences", {"fields": ("dietary_preference", "allergies", "disliked_foods")}),
        ("Notifications", {"fields": ("email_reminders", "weekly_report", "water_reminders")}),
    )


class UserAdmin(BaseUserAdmin):
    inlines = [UserProfileInline]
    list_display = ("username", "email", "first_name", "last_name", "is_staff", "date_joined")
    list_filter = ("is_staff", "is_active", "date_joined")


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "goal", "daily_calorie_goal", "water_goal_ml", "units", "onboarded")
    list_filter = ("goal", "activity_level", "dietary_preference", "units", "onboarded")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)


admin.site.unregister(User)
admin.site.register(User, UserAdmin)
