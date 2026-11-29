from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

phone_validator = RegexValidator(r'^0\d{9}$', 'Số điện thoại gồm 10 chữ số và bắt đầu bằng 0.')
ROLES = [('customer', 'Khách hàng'), ('restaurant', 'Nhà hàng'), ('chef', 'Đầu bếp'),
         ('shipper', 'Người giao hàng'), ('admin', 'Quản trị viên')]


class User(AbstractUser):
    email = models.EmailField('Email', unique=True)
    phone = models.CharField('Số điện thoại', max_length=10, unique=True, validators=[phone_validator])
    full_name = models.CharField('Họ và tên', max_length=100)
    avatar = models.ImageField('Ảnh đại diện', upload_to='uploads/avatars/', blank=True)
    role = models.CharField('Vai trò', max_length=20, choices=ROLES, default='customer', db_index=True)
    approval = models.CharField('Phê duyệt', max_length=12, choices=[('pending', 'Chờ duyệt'),
        ('approved', 'Đã duyệt'), ('rejected', 'Từ chối')], default='approved')
    # Accounts created by admins or seed data are trusted; self-registration sets this to False until the link is clicked.
    email_verified = models.BooleanField('Đã xác thực email', default=True)
    # One-time 6-digit code sent with the verification link (only its keyed hash is stored).
    email_code_hash = models.CharField(max_length=64, blank=True, editable=False)
    email_code_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    email_code_attempts = models.PositiveSmallIntegerField(default=0, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name or self.email

    class Meta:
        verbose_name = 'Người dùng'
        verbose_name_plural = 'Người dùng'


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label = models.CharField('Tên địa chỉ', max_length=50, default='Nhà riêng')
    recipient = models.CharField('Người nhận', max_length=100)
    phone = models.CharField('Điện thoại', max_length=10, validators=[phone_validator])
    street = models.CharField('Địa chỉ', max_length=250)
    district = models.CharField('Khu vực', max_length=80)
    # No default position: the coordinates always come from the map pin (the visitor's GPS or a point they chose).
    latitude = models.DecimalField('Vĩ độ', max_digits=10, decimal_places=7)
    longitude = models.DecimalField('Kinh độ', max_digits=10, decimal_places=7)
    is_default = models.BooleanField('Mặc định', default=False)

    def __str__(self):
        return f'{self.label} — {self.street}'


class Preference(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preference')
    categories = models.ManyToManyField('catalog.Category', blank=True, verbose_name='Danh mục yêu thích')
    taste = models.CharField('Khẩu vị', max_length=80, blank=True)
    avoid = models.CharField('Thành phần cần tránh (phân cách bằng dấu phẩy)', max_length=500, blank=True)
    vegetarian = models.BooleanField('Ăn chay', default=False)
    budget = models.DecimalField('Ngân sách mỗi người', max_digits=12, decimal_places=0, default=100000)

    def __str__(self):
        return f'Sở thích của {self.user}'


class PartnerApplication(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    introduction = models.TextField('Giới thiệu', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField('Ghi chú xét duyệt', blank=True)

    def __str__(self):
        return f'Hồ sơ đối tác · {self.user}'


class AuditLog(models.Model):
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    action = models.CharField('Hành động', max_length=120)
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField('Thời gian', auto_now_add=True, db_index=True)

    def __str__(self):
        return f'{self.action} · {self.object_type} #{self.object_id}'
