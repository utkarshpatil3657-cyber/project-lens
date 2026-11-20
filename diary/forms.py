from django import forms

from accounts.forms import StyledFormMixin
from foods.models import Food

from .models import Meal


class LogFoodForm(StyledFormMixin, forms.Form):
    meal_type = forms.ChoiceField(choices=Meal.MEAL_TYPES, label="Meal")
    quantity_g = forms.DecimalField(
        min_value=1, max_value=5000, decimal_places=1, label="Quantity (grams)",
        widget=forms.NumberInput(attrs={"step": "1", "inputmode": "decimal"}),
    )

    def __init__(self, *args, food=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.food = food
        if food:
            self.fields["quantity_g"].initial = food.serving_size_g
        self.style_fields()


class WaterForm(StyledFormMixin, forms.Form):
    amount_ml = forms.IntegerField(
        min_value=50, max_value=2000, initial=250, label="Amount (ml)",
        widget=forms.NumberInput(attrs={"step": "50", "inputmode": "numeric"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()


class QuickAddForm(forms.Form):
    food_id = forms.IntegerField()
    meal_type = forms.ChoiceField(choices=Meal.MEAL_TYPES)
    quantity_g = forms.DecimalField(min_value=1, max_value=5000, required=False)
    date = forms.DateField(required=False)

    def clean_food_id(self):
        food_id = self.cleaned_data["food_id"]
        if not Food.objects.active().filter(pk=food_id).exists():
            raise forms.ValidationError("That food is not available.")
        return food_id
