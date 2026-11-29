from apps.core.forms import StyledModelForm
from .models import Dish, Restaurant, DishOption, OpeningHour


class DishForm(StyledModelForm):
    class Meta:
        model = Dish
        exclude = ['restaurant', 'created_at', 'image']

    def save(self, commit=True):
        if not self.instance.image:
            self.instance.image = '/static/images/hero.jpg'
        return super().save(commit)


class RestaurantForm(StyledModelForm):
    class Meta:
        model = Restaurant
        exclude = ['owner', 'approved', 'created_at']


class OptionForm(StyledModelForm):
    class Meta:
        model = DishOption
        fields = ['dish', 'name', 'price', 'available']


class OpeningHourForm(StyledModelForm):
    class Meta:
        model = OpeningHour
        fields = ['restaurant', 'weekday', 'opens', 'closes']
