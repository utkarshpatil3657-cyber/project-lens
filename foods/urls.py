from django.urls import path

from . import views

app_name = "foods"

urlpatterns = [
    path("", views.food_list, name="list"),
    path("suggest/", views.suggest, name="suggest"),
    path("lookup/", views.barcode_lookup, name="barcode_lookup"),
    path("favourite/<slug:slug>/", views.toggle_favourite, name="toggle_favourite"),
    path("<slug:slug>/", views.food_detail, name="detail"),
]
