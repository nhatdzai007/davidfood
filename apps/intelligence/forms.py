from django import forms
from apps.core.forms import StyledFormMixin
from apps.catalog.models import Category


class RecommendationForm(StyledFormMixin, forms.Form):
    budget = forms.DecimalField(label='Ngân sách tổng (đ)', min_value=1000, max_value=100000000, initial=100000, decimal_places=0)
    people = forms.IntegerField(label='Người lớn', min_value=1, max_value=100, initial=1)
    children = forms.IntegerField(label='Trẻ em (dưới 12 tuổi)', min_value=0, max_value=50, initial=0, required=False)

    def clean(self):
        data = super().clean()
        if (data.get('people') or 0) + (data.get('children') or 0) > 100:
            self.add_error('children', 'Tổng số người tối đa là 100.')
        return data
    meal = forms.ChoiceField(label='Bữa ăn', choices=[('', 'Bất kỳ'), ('sáng', 'Bữa sáng'), ('trưa', 'Bữa trưa'), ('tối', 'Bữa tối')], required=False)
    category = forms.ModelChoiceField(label='Món bạn thích', queryset=Category.objects.all(), required=False)
    taste = forms.ChoiceField(label='Khẩu vị', choices=[('', 'Bất kỳ'), ('Đậm đà', 'Đậm đà'), ('Thanh đạm', 'Thanh đạm'), ('Cay', 'Cay'), ('Ngọt', 'Ngọt')], required=False)
    vegetarian = forms.BooleanField(label='Chỉ gợi ý món chay', required=False)
    avoid = forms.CharField(label='Thành phần cần tránh (phân cách dấu phẩy)', required=False, max_length=500)
    distance = forms.IntegerField(label='Khoảng cách tối đa (km)', min_value=1, max_value=50, initial=10)
    latitude = forms.FloatField(required=False, min_value=-90, max_value=90, widget=forms.HiddenInput)
    longitude = forms.FloatField(required=False, min_value=-180, max_value=180, widget=forms.HiddenInput)
    calories = forms.IntegerField(label='Calo tối đa mỗi phần (ước tính)', min_value=1, max_value=10000, required=False)
    mode = forms.ChoiceField(label='Bạn muốn', choices=[('dish', 'Đặt món ăn'), ('menu', 'Gợi ý thực đơn để thuê đầu bếp')])
