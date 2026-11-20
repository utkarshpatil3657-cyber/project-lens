from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.NutriLifeLoginView.as_view(), name="login"),
    path("logout/", views.NutriLifeLogoutView.as_view(), name="logout"),
    path("onboarding/", views.onboarding, name="onboarding"),
    path("profile/", views.profile, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("settings/", views.settings, name="settings"),
    path("password/", views.NutriLifePasswordChangeView.as_view(), name="password_change"),
]
