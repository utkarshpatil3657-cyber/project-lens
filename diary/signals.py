from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import MealItem, WaterLog


def _refresh(instance):
    from .services import refresh_daily_summary

    if instance.__class__ is MealItem:
        refresh_daily_summary(instance.meal.user, instance.meal.date)
    else:
        refresh_daily_summary(instance.user, instance.date)


@receiver(post_save, sender=MealItem, dispatch_uid="diary.refresh_item_save")
def item_saved(sender, instance, **kwargs):
    _refresh(instance)


@receiver(post_delete, sender=MealItem, dispatch_uid="diary.refresh_item_delete")
def item_deleted(sender, instance, **kwargs):
    _refresh(instance)


@receiver(post_save, sender=WaterLog, dispatch_uid="diary.refresh_water_save")
def water_saved(sender, instance, **kwargs):
    _refresh(instance)


@receiver(post_delete, sender=WaterLog, dispatch_uid="diary.refresh_water_delete")
def water_deleted(sender, instance, **kwargs):
    _refresh(instance)
