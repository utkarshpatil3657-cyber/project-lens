from django.urls import path

from . import views

app_name = "diary"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("diary/", views.diary_day, name="diary_today"),
    path("diary/export/", views.export_csv, name="export_csv"),
    path("diary/<str:date_str>/", views.diary_day, name="diary_day"),
    path("diary/<str:date_str>/add/", views.add_food, name="add_food"),
    path("diary/<str:date_str>/add/<slug:slug>/", views.log_food, name="log_food"),
    path("diary/item/<int:item_id>/delete/", views.delete_item, name="delete_item"),
    path("diary/quick-add/", views.quick_add, name="quick_add"),
    path("water/add/", views.water_add, name="water_add"),
    path("water/undo/", views.water_undo, name="water_undo"),
    path("analytics/", views.analytics, name="analytics"),
]
