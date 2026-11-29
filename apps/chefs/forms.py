from django import forms
from apps.core.forms import StyledModelForm
from .models import Booking, Quote, Chef, ServicePackage, DayOff, Availability


class BookingForm(StyledModelForm):
    class Meta:
        model = Booking
        fields = ['package', 'event', 'starts_at', 'people', 'children', 'address', 'district', 'phone', 'budget',
                  'ingredients_by_chef', 'ingredients_available', 'avoid', 'requirements']
        widgets = {'starts_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')}

    def __init__(self, chef, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['package'].queryset = chef.packages.filter(active=True)


class QuoteForm(StyledModelForm):
    class Meta:
        model = Quote
        fields = ['labor', 'ingredients', 'travel', 'surcharge', 'discount', 'note']


class ChefForm(StyledModelForm):
    # The old "image" path field is not asked any more: the chef uploads a photo, otherwise a default picture is used.
    class Meta:
        model = Chef
        exclude = ['user', 'approved', 'image']

    def save(self, commit=True):
        if not self.instance.image:
            self.instance.image = '/static/images/chef.jpg'
        return super().save(commit)


class PackageForm(StyledModelForm):
    class Meta:
        model = ServicePackage
        exclude = ['chef']


class DayOffForm(StyledModelForm):
    class Meta:
        model = DayOff
        fields = ['date', 'note']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'})}


class AvailabilityForm(StyledModelForm):
    class Meta:
        model = Availability
        fields = ['chef', 'weekday', 'starts', 'ends']
        widgets = {'starts': forms.TimeInput(attrs={'type': 'time'}), 'ends': forms.TimeInput(attrs={'type': 'time'})}
