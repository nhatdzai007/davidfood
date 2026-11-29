from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone
from apps.core import money

WEEKDAYS = [(0, 'Thứ Hai'), (1, 'Thứ Ba'), (2, 'Thứ Tư'), (3, 'Thứ Năm'), (4, 'Thứ Sáu'), (5, 'Thứ Bảy'), (6, 'Chủ nhật')]


class Category(models.Model):
    name = models.CharField('Tên danh mục', max_length=80, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField('Mô tả', blank=True)
    image = models.CharField('Hình ảnh', max_length=300, blank=True)
    emoji = models.CharField('Biểu tượng', max_length=12, default='🍽️')

    def __str__(self):
        return self.name


class Restaurant(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='restaurants')
    name = models.CharField('Tên nhà hàng', max_length=120, db_index=True)
    slug = models.SlugField(unique=True)
    description = models.TextField('Giới thiệu')
    address = models.CharField('Địa chỉ', max_length=250)
    district = models.CharField('Khu vực', max_length=80, db_index=True)
    phone = models.CharField('Điện thoại', max_length=20)
    image = models.CharField('Ảnh bìa', max_length=300)
    logo = models.ImageField('Logo', upload_to='uploads/restaurants/', blank=True)
    banner = models.ImageField('Banner', upload_to='uploads/restaurants/', blank=True)
    cuisine = models.CharField('Loại hình ẩm thực', max_length=80, default='Món Việt')
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    accepting_orders = models.BooleanField('Nhận đơn', default=True)
    approved = models.BooleanField('Đã duyệt', default=False)
    service_radius = models.PositiveIntegerField('Bán kính phục vụ (km)', default=15)
    # 'osm' = a real place listed from OpenStreetMap for information only: not a partner, never takes orders.
    source = models.CharField('Nguồn dữ liệu', max_length=10, default='partner', db_index=True,
                              choices=[('partner', 'Đối tác DavidFood'), ('osm', 'Quán thực tế (OpenStreetMap)')])
    osm_url = models.URLField('Liên kết OpenStreetMap', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_listing_only(self):
        return self.source == 'osm'

    @property
    def is_open(self):
        if not self.approved or not self.accepting_orders or not self.owner.is_active or self.owner.approval != 'approved':
            return False
        now = timezone.localtime()
        return self.opening_hours.filter(weekday=now.weekday(), opens__lte=now.time(), closes__gte=now.time()).exists()

    @property
    def rating(self):
        return self.orders.filter(review__visible=True).aggregate(value=models.Avg('review__stars'))['value'] or 0

    def __str__(self):
        return self.name


class OpeningHour(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='opening_hours')
    weekday = models.PositiveSmallIntegerField('Thứ', choices=WEEKDAYS, validators=[MaxValueValidator(6)])
    opens = models.TimeField('Mở cửa')
    closes = models.TimeField('Đóng cửa')

    def __str__(self):
        return f'{self.restaurant} · {self.get_weekday_display()} {self.opens:%H:%M}–{self.closes:%H:%M}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['restaurant', 'weekday'], name='unique_restaurant_day'),
                       models.CheckConstraint(condition=models.Q(closes__gt=models.F('opens')), name='valid_opening_hours')]


class Dish(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.PROTECT, related_name='dishes')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='dishes')
    name = models.CharField('Tên món', max_length=150, db_index=True)
    slug = models.SlugField(unique=True)
    description = models.TextField('Mô tả')
    price = models.DecimalField('Giá bán', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    original_price = models.DecimalField('Giá gốc', max_digits=12, decimal_places=0, null=True, blank=True, validators=[MinValueValidator(0)])
    image = models.CharField('Ảnh minh họa', max_length=300)
    photo = models.ImageField('Tải ảnh món', upload_to='uploads/dishes/', blank=True)
    ingredients = models.TextField('Thành phần', blank=True)
    allergens = models.CharField('Dị ứng được khai báo', max_length=250, blank=True)
    ingredients_complete = models.BooleanField('Thành phần đã khai báo đầy đủ', default=False)
    taste = models.CharField('Khẩu vị', max_length=80, default='Đậm đà')
    vegetarian = models.BooleanField('Món chay', default=False)
    calories = models.PositiveIntegerField('Calo ước tính', null=True, blank=True)
    meal = models.CharField('Bữa ăn', max_length=30, default='trưa,tối')
    prep_minutes = models.PositiveIntegerField('Thời gian chuẩn bị (phút)', default=20)
    stock = models.PositiveIntegerField('Số lượng còn bán', default=100)
    available = models.BooleanField('Đang bán', default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def image_url(self):
        return self.photo.url if self.photo else self.image

    @property
    def rating(self):
        return self.order_items.filter(order__review__visible=True).aggregate(value=models.Avg('order__review__stars'))['value'] or 0

    def __str__(self):
        return self.name

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name='dish_nonnegative_price')]


class DishOption(models.Model):
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='options')
    name = models.CharField('Tùy chọn / topping', max_length=100)
    price = models.DecimalField('Phụ phí', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)], default=Decimal(0))
    available = models.BooleanField('Đang bán', default=True)

    def __str__(self):
        return f'{self.name} (+{money.vnd(self.price)})'


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user} thích {self.dish}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'dish'], name='unique_favorite')]
