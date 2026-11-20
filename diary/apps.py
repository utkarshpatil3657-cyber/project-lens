from django.apps import AppConfig


class DiaryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "diary"
    verbose_name = "Food diary and water"

    def ready(self):
        from . import signals  # noqa: F401
