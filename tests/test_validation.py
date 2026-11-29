from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.forms import modelform_factory
from apps.accounts.forms import ProfileForm
from apps.core.forms import StyledModelForm
from apps.core.models import SystemSetting, Banner
from .base import BusinessCase


class ValidationTests(BusinessCase):
    def test_upload_script_not_image(self):
        file = SimpleUploadedFile('malicious.svg', b'<svg onload="alert(1)"></svg>', content_type='image/svg+xml')
        form = ProfileForm({'full_name': 'Tên', 'phone': self.customer.phone}, {'avatar': file}, instance=self.customer)
        self.assertFalse(form.is_valid())

    def test_upload_valid_png(self):
        buffer = BytesIO()
        Image.new('RGB', (20, 20), '#ff6b35').save(buffer, format='PNG')
        file = SimpleUploadedFile('avatar.png', buffer.getvalue(), content_type='image/png')
        form = ProfileForm({'full_name': 'Tên', 'phone': self.customer.phone}, {'avatar': file}, instance=self.customer)
        self.assertTrue(form.is_valid(), form.errors)

    def test_non_numeric_system_setting_rejected(self):
        setting = SystemSetting(key='delivery_base', value='abc', description='Phí giao')
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_negative_system_setting_rejected(self):
        setting = SystemSetting(key='booking_lead_hours', value='-2', description='Thời gian')
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_nan_system_setting_rejected(self):
        setting = SystemSetting(key='weight_budget', value='NaN', description='Trọng số')
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_banner_external_script_link_rejected(self):
        form_class = modelform_factory(Banner, form=StyledModelForm, fields=['title', 'subtitle', 'image', 'link', 'color', 'position', 'active'])
        form = form_class({'title': 'Banner', 'subtitle': 'Demo', 'image': '/static/images/hero.jpg', 'link': 'javascript:alert(1)', 'color': '#fff', 'position': 0, 'active': True})
        self.assertFalse(form.is_valid())

    def test_dayoff_cannot_override_confirmed_booking(self):
        from apps.chefs.services import confirm_booking
        from apps.chefs.models import DayOff
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)
        dayoff = DayOff(chef=self.chef, date=self.start.date())
        with self.assertRaises(ValidationError):
            dayoff.full_clean()
