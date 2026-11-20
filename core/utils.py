from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from accounts.models import UserProfile


def to_decimal(value, places="0.1"):
    """Round a number to one decimal place for display and storage."""
    return Decimal(str(value or 0)).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def percent(value, goal):
    """Return a clamped percentage for progress rings, 0 to 100."""
    value = Decimal(str(value or 0))
    goal = Decimal(str(goal or 0))
    if goal <= 0:
        return 0
    return int(min(100, max(0, (value / goal) * 100)))


def percent_raw(value, goal):
    """Unclamped percentage, useful for labels like 118% of goal."""
    value = Decimal(str(value or 0))
    goal = Decimal(str(goal or 0))
    if goal <= 0:
        return 0
    return int(((value / goal) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def get_profile(user):
    """Every user has a profile; create one if an older account is missing it."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def today():
    return timezone.localdate()
