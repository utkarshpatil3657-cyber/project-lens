from core.utils import get_profile, today


def nutrilife(request):
    """Small, cheap values every template needs."""
    context = {
        "today": today(),
        "app_name": "NutriLife",
    }
    if request.user.is_authenticated:
        context["profile"] = get_profile(request.user)
    return context
