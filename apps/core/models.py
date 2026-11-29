from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField('Tiêu đề', max_length=150)
    body = models.TextField('Nội dung', blank=True)
    link = models.CharField('Liên kết nội bộ', max_length=250, default='/tai-khoan/')
    read = models.BooleanField('Đã đọc', default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return self.title


    class Meta:
        ordering = ['-created_at']


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    order = models.OneToOneField('commerce.Order', null=True, blank=True, on_delete=models.PROTECT, related_name='review')
    booking = models.OneToOneField('chefs.Booking', null=True, blank=True, on_delete=models.PROTECT, related_name='review')
    stars = models.PositiveIntegerField('Số sao', validators=[MinValueValidator(1), MaxValueValidator(5)])
    content = models.TextField('Nội dung')
    image = models.ImageField('Ảnh', upload_to='uploads/reviews/', blank=True)
    visible = models.BooleanField('Công khai', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.stars} sao · {self.user}'


    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(stars__gte=1, stars__lte=5), name='review_stars_range'),
            models.CheckConstraint(condition=(models.Q(order__isnull=False, booking__isnull=True) | models.Q(order__isnull=True, booking__isnull=False)), name='review_one_transaction')]


class Complaint(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    order = models.ForeignKey('commerce.Order', null=True, blank=True, on_delete=models.PROTECT)
    booking = models.ForeignKey('chefs.Booking', null=True, blank=True, on_delete=models.PROTECT)
    kind = models.CharField('Vấn đề', max_length=80, choices=[('quality', 'Chất lượng'), ('late', 'Trễ giờ'), ('wrong', 'Sai món'), ('other', 'Khác')])
    content = models.TextField('Nội dung')
    image = models.ImageField('Bằng chứng', upload_to='uploads/complaints/', blank=True)
    status = models.CharField('Trạng thái', max_length=15, choices=[('new', 'Mới'), ('processing', 'Đang xử lý'), ('resolved', 'Đã giải quyết'), ('closed', 'Đã đóng')], default='new')
    response = models.TextField('Phản hồi quản trị viên', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'Khiếu nại #{self.pk} · {self.get_kind_display()}'


class Banner(models.Model):
    title = models.CharField('Tiêu đề', max_length=150)
    subtitle = models.CharField('Mô tả', max_length=250)
    image = models.CharField('Ảnh', max_length=300)
    link = models.CharField('Liên kết', max_length=250)
    color = models.CharField('Màu nền', max_length=20, default='#fff0e5')
    active = models.BooleanField('Hiển thị', default=True)
    position = models.PositiveIntegerField('Thứ tự', default=0)

    def __str__(self):
        return self.title


    class Meta:
        ordering = ['position']


class SystemSetting(models.Model):
    key = models.CharField('Khóa', max_length=80, unique=True)
    value = models.CharField('Giá trị', max_length=500)
    description = models.CharField('Giải thích', max_length=250)

    def clean(self):
        from decimal import Decimal, InvalidOperation
        from django.core.exceptions import ValidationError
        if self.key.startswith('weight_') or self.key in ('delivery_base', 'delivery_free_km', 'delivery_per_km', 'booking_lead_hours'):
            try:
                value = Decimal(self.value)
                if not value.is_finite() or value < 0:
                    raise InvalidOperation
            except InvalidOperation:
                raise ValidationError({'value': 'Cấu hình phải là một số không âm, hữu hạn.'})
        if self.key == 'child_portion':
            try:
                if not 0 <= Decimal(self.value) <= 1:
                    raise InvalidOperation
            except InvalidOperation:
                raise ValidationError({'value': 'Khẩu phần trẻ em phải là số từ 0 đến 1 (ví dụ 0.5 = nửa suất người lớn).'})

    @classmethod
    def get_value(cls, key, default):
        return cls.objects.filter(key=key).values_list('value', flat=True).first() or default

    def __str__(self):
        return self.key
