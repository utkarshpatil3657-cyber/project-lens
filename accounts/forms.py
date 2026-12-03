from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import UserProfile
from .services import estimate_targets


class StyledFormMixin:
    """Add Bootstrap-friendly classes without repeating widget attrs everywhere."""

    def style_fields(self):
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
                continue
            existing = widget.attrs.get("class", "")
            if isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs["class"] = f"form-select {existing}".strip()
            else:
                widget.attrs["class"] = f"form-control {existing}".strip()
            if field.required:
                widget.attrs.setdefault("required", "required")


class RegisterForm(StyledFormMixin, UserCreationForm):
    first_name = forms.CharField(max_length=60, label="First name")
    last_name = forms.CharField(max_length=60, label="Last name", required=False)
    email = forms.EmailField(label="Email address")

    class Meta:
        model = User
        fields = ("first_name", "last_name", "username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "Letters, digits and @/./+/-/_ only."
        self.fields["password1"].help_text = "At least 8 characters, not entirely numeric."
        self.style_fields()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class LoginForm(StyledFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["placeholder"] = "Your username"
        self.fields["password"].widget.attrs["placeholder"] = "Your password"
        self.style_fields()


class OnboardingForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = [
            "date_of_birth",
            "gender",
            "height_cm",
            "weight_kg",
            "activity_level",
            "goal",
            "dietary_preference",
        ]
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date_of_birth"].required = True
        self.fields["gender"].required = True
        self.fields["height_cm"].required = True
        self.fields["weight_kg"].required = True
        self.style_fields()

    def clean_date_of_birth(self):
        from datetime import date

        value = self.cleaned_data["date_of_birth"]
        if value:
            years = (date.today() - value).days / 365.25
            if years < 13:
                raise forms.ValidationError("You need to be at least 13 to use NutriLife.")
            if years > 110:
                raise forms.ValidationError("Please check the year you entered.")
        return value

    def save(self, commit=True):
        profile = super().save(commit=False)
        targets = estimate_targets(profile)
        for field, value in targets.items():
            setattr(profile, field, value)
        profile.onboarded = True
        if commit:
            profile.save()
        return profile


class ProfileForm(StyledFormMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=60, required=False)
    last_name = forms.CharField(max_length=60, required=False)
    email = forms.EmailField()

    class Meta:
        model = UserProfile
        fields = ["avatar", "date_of_birth", "gender", "height_cm", "weight_kg"]
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["email"].initial = self.instance.user.email
        self.style_fields()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        others = User.objects.filter(email__iexact=email).exclude(pk=self.instance.user.pk)
        if others.exists():
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            profile.save()
        return profile


class SettingsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = [
            "daily_calorie_goal",
            "protein_goal_g",
            "carb_goal_g",
            "fat_goal_g",
            "fibre_goal_g",
            "water_goal_ml",
            "cup_size_ml",
            "units",
            "dietary_preference",
            "allergies",
            "disliked_foods",
            "email_reminders",
            "weekly_report",
            "water_reminders",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()

    def clean(self):
        cleaned = super().clean()
        calories = cleaned.get("daily_calorie_goal") or 0
        if calories < 800 or calories > 6000:
            self.add_error("daily_calorie_goal", "Choose a daily goal between 800 and 6000 kcal.")
        water = cleaned.get("water_goal_ml") or 0
        if water < 500 or water > 8000:
            self.add_error("water_goal_ml", "Choose a water goal between 500 and 8000 ml.")
        cup = cleaned.get("cup_size_ml") or 0
        if cup < 100 or cup > 1000:
            self.add_error("cup_size_ml", "Choose a cup size between 100 and 1000 ml.")
        return cleaned


class DeleteAccountForm(StyledFormMixin, forms.Form):
    """Require the current password before a permanent account deletion."""

    password = forms.CharField(label="Current password", widget=forms.PasswordInput)
    confirm = forms.BooleanField(
        label="I understand this permanently deletes my account and diary.",
        error_messages={"required": "Please confirm that you want to delete your account."},
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.style_fields()

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("That password is not correct.")
        return password
