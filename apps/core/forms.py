from django import forms
from .labels import LABELS


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in LABELS:
                field.label = LABELS[name]
            field.widget.attrs.setdefault('class', 'form-check-input' if isinstance(field.widget, forms.CheckboxInput) else 'form-control')
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs['rows'] = 3
            if isinstance(field, forms.ImageField):
                field.widget.attrs['accept'] = 'image/jpeg,image/png,image/webp'
            # Replace Django's "---------" placeholder with a readable prompt.
            prompt = f'Chọn {str(field.label or name).lower()}'
            if isinstance(field, forms.ModelChoiceField) and field.empty_label is not None:
                field.empty_label = prompt
            elif isinstance(field, forms.ChoiceField) and not isinstance(field, forms.ModelChoiceField):
                choices = list(field.choices)
                if choices and choices[0][0] in ('', None) and str(choices[0][1]).startswith('---'):
                    field.choices = [('', prompt)] + choices[1:]

    def clean(self):
        data = super().clean()
        for key, value in data.items():
            if hasattr(value, 'size') and hasattr(value, 'content_type'):
                if value.size > 5 * 1024 * 1024 or value.content_type not in ('image/jpeg', 'image/png', 'image/webp'):
                    self.add_error(key, 'Ảnh phải là JPG, PNG hoặc WebP, tối đa 5 MB.')
                image = getattr(value, 'image', None)
                if image and (image.width > 10000 or image.height > 10000):
                    self.add_error(key, 'Mỗi chiều của ảnh không được vượt 10.000 pixel.')
        if data.get('kind') == 'percent' and data.get('value', 0) > 100:
            self.add_error('value', 'Phần trăm giảm giá không được vượt 100.')
        for field in ('image', 'link'):
            value = data.get(field)
            if isinstance(value, str) and value and not (value.startswith('/') and not value.startswith('//') or field == 'image' and value.startswith('https://')):
                self.add_error(field, 'Dùng đường dẫn nội bộ bắt đầu bằng / hoặc URL ảnh HTTPS.')
        return data


class StyledModelForm(StyledFormMixin, forms.ModelForm):
    """Consistent Vietnamese forms and safe image validation for all management screens."""


class ReviewForm(StyledModelForm):
    class Meta:
        from .models import Review
        model = Review
        fields = ['stars', 'content', 'image']


class ComplaintForm(StyledModelForm):
    class Meta:
        from .models import Complaint
        model = Complaint
        fields = ['kind', 'content', 'image']
