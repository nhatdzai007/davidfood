import uuid
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from apps.accounts.models import phone_validator
from apps.core import money
from apps.catalog.models import WEEKDAYS

BOOKING_STATES = [('requested', 'Chờ báo giá'), ('quoted', 'Đã báo giá'), ('confirmed', 'Đã xác nhận'),
    ('in_progress', 'Đang thực hiện'), ('awaiting_completion', 'Chờ khách xác nhận'),
    ('completed', 'Hoàn thành'), ('rejected', 'Từ chối'), ('cancelled', 'Đã hủy')]


def booking_code():
    return 'DB' + uuid.uuid4().hex[:12].upper()


VEGETARIAN_TYPES = [('', 'Không nhận nấu chay'), ('pure', 'Đầu bếp thuần chay'), ('capable', 'Nấu mặn, có thể nấu chay')]
VEGETARIAN_HINTS = {'pure': 'Chuyên cỗ chay, nấu cho đền, chùa, ngày rằm; bếp và dụng cụ chỉ dùng cho đồ chay.',
                    'capable': 'Chuyên món mặn nhưng nhận nấu thực đơn chay theo yêu cầu.'}


class Chef(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='chef_profile')
    name = models.CharField('Tên đầu bếp', max_length=120)
    slug = models.SlugField(unique=True)
    image = models.CharField('Ảnh đại diện', max_length=300)
    photo = models.ImageField('Tải ảnh', upload_to='uploads/chefs/', blank=True)
    bio = models.TextField('Giới thiệu')
    specialty = models.CharField('Chuyên môn', max_length=200)
    vegetarian_type = models.CharField('Nấu chay', max_length=10, choices=VEGETARIAN_TYPES, blank=True, default='', db_index=True)
    years = models.PositiveIntegerField('Năm kinh nghiệm', default=5)
    districts = models.CharField('Khu vực phục vụ (phân cách dấu phẩy)', max_length=300)
    base_price = models.DecimalField('Giá từ', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    accepting = models.BooleanField('Nhận lịch', default=True)
    approved = models.BooleanField('Đã duyệt', default=False)
    signature_dishes = models.ManyToManyField('catalog.Dish', blank=True, verbose_name='Món sở trường')

    @property
    def image_url(self):
        return self.photo.url if self.photo else self.image

    @property
    def rating(self):
        return self.bookings.filter(review__visible=True).aggregate(value=models.Avg('review__stars'))['value'] or 0

    @property
    def vegetarian_hint(self):
        return VEGETARIAN_HINTS.get(self.vegetarian_type, '')

    def __str__(self):
        return self.name


class ServicePackage(models.Model):
    chef = models.ForeignKey(Chef, on_delete=models.PROTECT, related_name='packages')
    name = models.CharField('Tên gói', max_length=120)
    description = models.TextField('Mô tả')
    min_people = models.PositiveIntegerField('Tối thiểu người', default=2)
    max_people = models.PositiveIntegerField('Tối đa người', default=5)
    duration_hours = models.PositiveIntegerField('Thời lượng (giờ)', default=2, validators=[MinValueValidator(1), MaxValueValidator(12)])
    price = models.DecimalField('Tiền công', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    active = models.BooleanField('Đang cung cấp', default=True)

    def __str__(self):
        return f'{self.name} — {money.vnd(self.price)}'

    class Meta:
        constraints = [models.UniqueConstraint(fields=['chef', 'name'], name='unique_chef_package'),
            models.CheckConstraint(condition=models.Q(max_people__gte=models.F('min_people')), name='valid_package_people')]


class Availability(models.Model):
    chef = models.ForeignKey(Chef, on_delete=models.CASCADE, related_name='availability')
    weekday = models.PositiveIntegerField('Thứ', choices=WEEKDAYS, validators=[MaxValueValidator(6)])
    starts = models.TimeField('Bắt đầu')
    ends = models.TimeField('Kết thúc')

    def __str__(self):
        return f'{self.chef} · {self.get_weekday_display()} {self.starts:%H:%M}–{self.ends:%H:%M}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['chef', 'weekday'], name='unique_chef_day'),
            models.CheckConstraint(condition=models.Q(ends__gt=models.F('starts')), name='valid_chef_hours')]


class DayOff(models.Model):
    chef = models.ForeignKey(Chef, on_delete=models.CASCADE, related_name='days_off')
    date = models.DateField('Ngày nghỉ')
    note = models.CharField('Lý do', max_length=200, blank=True)

    def clean(self):
        from datetime import datetime, time, timedelta
        from django.utils import timezone
        from django.core.exceptions import ValidationError
        if self.chef_id and self.date:
            midnight = timezone.make_aware(datetime.combine(self.date, time.min))
            if Booking.objects.filter(chef_id=self.chef_id, starts_at__gte=midnight, starts_at__lt=midnight + timedelta(days=1),
                status__in=['confirmed', 'in_progress', 'awaiting_completion']).exists():
                raise ValidationError({'date': 'Ngày này có lịch đã xác nhận; hãy xử lý lịch trước khi đặt ngày nghỉ.'})

    def __str__(self):
        return f'{self.chef} nghỉ {self.date:%d/%m/%Y}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['chef', 'date'], name='unique_chef_day_off')]


class Booking(models.Model):
    code = models.CharField('Mã lịch', max_length=20, default=booking_code, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='bookings')
    chef = models.ForeignKey(Chef, on_delete=models.PROTECT, related_name='bookings')
    package = models.ForeignKey(ServicePackage, on_delete=models.PROTECT)
    package_name = models.CharField(max_length=120)
    starts_at = models.DateTimeField('Bắt đầu', db_index=True)
    ends_at = models.DateTimeField('Kết thúc')
    people = models.PositiveIntegerField('Người lớn', validators=[MinValueValidator(1), MaxValueValidator(100)])
    children = models.PositiveIntegerField('Trẻ em (dưới 12 tuổi)', default=0, validators=[MaxValueValidator(50)])
    event = models.CharField('Loại sự kiện', max_length=100, default='Bữa cơm gia đình')
    address = models.CharField('Địa chỉ', max_length=300)
    district = models.CharField('Khu vực', max_length=80)
    phone = models.CharField('Điện thoại', max_length=10, validators=[phone_validator])
    budget = models.DecimalField('Ngân sách', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    ingredients_by_chef = models.BooleanField('Đầu bếp mua nguyên liệu', default=True)
    ingredients_available = models.TextField('Nguyên liệu đã có', blank=True)
    avoid = models.CharField('Thành phần cần tránh', max_length=500, blank=True)
    requirements = models.TextField('Yêu cầu / thực đơn', blank=True)
    status = models.CharField('Trạng thái', max_length=25, choices=BOOKING_STATES, default='requested', db_index=True)
    total = models.DecimalField('Tổng báo giá', max_digits=12, decimal_places=0, default=0)
    current_quote = models.ForeignKey('Quote', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return self.code

    @property
    def guests(self):
        return self.people + self.children

    @property
    def guests_label(self):
        return f'{self.people} người lớn' + (f', {self.children} trẻ em' if self.children else '')

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')), name='valid_booking_interval')]


class Quote(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name='quotes')
    version = models.PositiveIntegerField('Phiên bản')
    labor = models.DecimalField('Tiền công', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    ingredients = models.DecimalField('Nguyên liệu', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    travel = models.DecimalField('Di chuyển', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    surcharge = models.DecimalField('Phụ thu', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    discount = models.DecimalField('Giảm giá', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    total = models.DecimalField('Tổng', max_digits=12, decimal_places=0)
    note = models.TextField('Thực đơn / ghi chú', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.booking} · báo giá v{self.version}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['booking', 'version'], name='unique_quote_version')]


class BookingHistory(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='history')
    status = models.CharField(max_length=25, choices=BOOKING_STATES)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.booking} · {self.get_status_display()}'


    class Meta:
        ordering = ['created_at', 'id']


class BookingMenuItem(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='menu_items')
    dish = models.ForeignKey('catalog.Dish', on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=0)

    def __str__(self):
        return self.name
