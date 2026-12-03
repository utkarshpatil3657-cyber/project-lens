from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods

from diary.services import lifetime_stats

from .forms import (
    DeleteAccountForm,
    LoginForm,
    OnboardingForm,
    ProfileForm,
    RegisterForm,
    SettingsForm,
)
from .models import UserProfile


class NutriLifeLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, "Welcome back. Your diary is ready.")
        return super().form_valid(form)


class NutriLifeLogoutView(LogoutView):
    next_page = reverse_lazy("core:landing")

    def dispatch(self, request, *args, **kwargs):
        messages.info(request, "You have been signed out.")
        return super().dispatch(request, *args, **kwargs)


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("diary:dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account is ready. Tell us a little about yourself.")
        return redirect("accounts:onboarding")
    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def onboarding(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST" and profile.onboarded:
        return redirect("diary:dashboard")
    form = OnboardingForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request, "Your daily targets are set. You can change them any time in settings."
        )
        return redirect("diary:dashboard")
    return render(request, "accounts/onboarding.html", {"form": form, "profile": profile})


@login_required
def profile(request):
    stats = lifetime_stats(request.user)
    return render(
        request,
        "accounts/profile.html",
        {"profile": request.user.profile, "stats": stats},
    )


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    profile_obj, _ = UserProfile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile_edit.html", {"form": form, "profile": profile_obj})


@login_required
@require_http_methods(["GET", "POST"])
def settings(request):
    profile_obj, _ = UserProfile.objects.get_or_create(user=request.user)
    form = SettingsForm(request.POST or None, instance=profile_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your preferences have been saved.")
        return redirect("accounts:settings")
    return render(request, "accounts/settings.html", {"form": form, "profile": profile_obj})


class NutriLifePasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = PasswordChangeForm
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, "Your password has been changed.")
        return super().form_valid(form)


@login_required
@require_http_methods(["GET", "POST"])
def delete_account(request):
    """Delete the signed-in user after password and explicit confirmation."""
    form = DeleteAccountForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = request.user
        profile = getattr(user, "profile", None)
        avatar = profile.avatar if profile and profile.avatar else None
        logout(request)
        # ImageField does not remove the stored file when the row is deleted.
        if avatar:
            try:
                avatar.delete(save=False)
            except OSError:
                pass
        user.delete()
        messages.success(request, "Your account and diary have been deleted.")
        return redirect("core:landing")
    return render(request, "accounts/delete_account.html", {"form": form})
