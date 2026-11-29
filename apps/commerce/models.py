import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from apps.accounts.models import phone_validator

ORDER_STATES = [('pending', 'Chờ xác nhận'), ('accepted', 'Đã xác nhận'), ('preparing', 'Đang chuẩn bị'),
    ('ready_for_pickup', 'Sẵn sàng giao'), ('picked_up', 'Đã lấy món'), ('delivering', 'Đang giao'),
    ('delivered', 'Đã giao'), ('completed', 'Hoàn thành'), ('rejected', 'Bị từ chối'), ('cancelled', 'Đã hủy')]


def order_code():
    return 'DF' + uuid.uuid4().hex[:12].upper()


class Cart(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cart')
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def subtotal(self):
        return sum((item.total for item in self.items.select_related('dish').prefetch_related('options')), Decimal(0))

    def __str__(self):
        return f'Giỏ hàng của {self.user}'


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    dish = models.ForeignKey('catalog.Dish', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField('Số lượng', validators=[MinValueValidator(1), MaxValueValidator(99)])
    options = models.ManyToManyField('catalog.DishOption', blank=True)
    note = models.CharField('Ghi chú món', max_length=250, blank=True)
    person = models.CharField('Phần ăn của', max_length=40, blank=True)

    @property
    def unit_price(self):
        return self.dish.price + sum((option.price for option in self.options.all()), Decimal(0))

    @property
    def total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f'{self.dish} × {self.quantity}'


    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gte=1, quantity__lte=99), name='valid_cart_quantity')]


class Voucher(models.Model):
    code = models.CharField('Mã giảm giá', max_length=30, unique=True)
    name = models.CharField('Chương trình', max_length=120)
    description = models.TextField('Mô tả', blank=True)
    kind = models.CharField('Loại', max_length=15, choices=[('percent', 'Phần trăm'), ('fixed', 'Số tiền'), ('shipping', 'Phí giao')])
    value = models.DecimalField('Giá trị', max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    max_discount = models.DecimalField('Giảm tối đa', max_digits=12, decimal_places=0, default=50000, validators=[MinValueValidator(0)])
    min_order = models.DecimalField('Đơn tối thiểu', max_digits=12, decimal_places=0, default=0, validators=[MinValueValidator(0)])
    starts_at = models.DateTimeField('Bắt đầu')
    ends_at = models.DateTimeField('Kết thúc')
    usage_limit = models.PositiveIntegerField('Tổng lượt', default=100)
    per_user_limit = models.PositiveIntegerField('Lượt mỗi khách', default=3)
    new_customer_only = models.BooleanField('Chỉ khách mới', default=False)
    restaurant = models.ForeignKey('catalog.Restaurant', null=True, blank=True, on_delete=models.PROTECT)
    active = models.BooleanField('Đang áp dụng', default=True)

    def __str__(self):
        return self.code

    @property
    def group(self):
        """'ship' (free delivery), 'shop' (one restaurant's code) or 'platform' (DavidFood code for every shop)."""
        return 'ship' if self.kind == 'shipping' else 'shop' if self.restaurant_id else 'platform'

    @property
    def headline(self):
        """Short label like food apps show on a voucher: "Giảm 20%", "Giảm 50.000đ", "Miễn phí giao"."""
        from apps.core.money import vnd
        if self.kind == 'percent':
            return f'Giảm {self.value:g}%'
        if self.kind == 'shipping':
            return 'Miễn phí giao' if self.max_discount >= 50000 else f'Giảm phí giao tới {vnd(self.max_discount)}'
        return f'Giảm {vnd(self.value)}'

    @property
    def terms(self):
        """"Tối đa 30.000đ · Đơn từ 40.000đ · HSD 05/12" (only the conditions that apply)."""
        from django.utils import timezone
        from apps.core.money import vnd
        parts = []
        if self.kind in ('percent', 'shipping'):
            parts.append(f'Tối đa {vnd(self.max_discount)}')
        parts.append(f'Đơn từ {vnd(self.min_order)}' if self.min_order else 'Không cần đơn tối thiểu')
        if self.new_customer_only:
            parts.append('Khách mới')
        if self.restaurant_id:
            parts.append(f'Chỉ {self.restaurant.name}')
        parts.append(f'HSD {timezone.localtime(self.ends_at):%d/%m}')
        return ' · '.join(parts)


class Order(models.Model):
    code = models.CharField('Mã đơn', max_length=20, default=order_code, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='orders')
    restaurant = models.ForeignKey('catalog.Restaurant', on_delete=models.PROTECT, related_name='orders')
    shipper = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='deliveries')
    recipient = models.CharField('Người nhận', max_length=100)
    phone = models.CharField('Điện thoại', max_length=10, validators=[phone_validator])
    address = models.CharField('Địa chỉ giao', max_length=300)
    district = models.CharField('Khu vực', max_length=80)
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    note = models.TextField('Ghi chú', blank=True)
    status = models.CharField('Trạng thái', max_length=25, choices=ORDER_STATES, default='pending', db_index=True)
    subtotal = models.DecimalField('Tạm tính', max_digits=12, decimal_places=0)
    delivery_fee = models.DecimalField('Phí giao', max_digits=12, decimal_places=0)
    discount = models.DecimalField('Giảm giá', max_digits=12, decimal_places=0, default=0)
    total = models.DecimalField('Tổng tiền', max_digits=12, decimal_places=0)
    voucher = models.ForeignKey(Voucher, null=True, blank=True, on_delete=models.PROTECT)
    checkout_token = models.UUIDField('Mã chống gửi trùng', default=uuid.uuid4, unique=True)
    created_at = models.DateTimeField('Ngày tạo', auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.code

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(total__gte=0), name='order_nonnegative_total')]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    dish = models.ForeignKey('catalog.Dish', on_delete=models.PROTECT, related_name='order_items')
    name = models.CharField('Tên món tại thời điểm đặt', max_length=150)
    unit_price = models.DecimalField('Đơn giá', max_digits=12, decimal_places=0)
    quantity = models.PositiveIntegerField('Số lượng')
    options_snapshot = models.JSONField('Tùy chọn tại thời điểm đặt', default=list)
    note = models.CharField(max_length=250, blank=True)
    person = models.CharField('Phần ăn của', max_length=40, blank=True)

    @property
    def total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f'{self.name} × {self.quantity}'


class OrderHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='history')
    status = models.CharField('Trạng thái', max_length=25, choices=ORDER_STATES)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    note = models.CharField('Ghi chú', max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.order} · {self.get_status_display()}'


    class Meta:
        ordering = ['created_at', 'id']


class Payment(models.Model):
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name='payment')
    reference = models.UUIDField(default=uuid.uuid4, unique=True)
    method = models.CharField('Phương thức', max_length=15, choices=[('cod', 'Khi nhận hàng'), ('wallet', 'Ví demo'), ('qr', 'Chuyển khoản ngân hàng')])
    amount = models.DecimalField('Số tiền', max_digits=12, decimal_places=0)
    status = models.CharField('Kết quả', max_length=15, choices=[('pending', 'Chờ thanh toán'), ('verifying', 'Chờ đối soát'),
        ('success', 'Thành công'), ('failed', 'Thất bại'), ('refunded', 'Hoàn tiền')], default='pending')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.order} · {self.get_method_display()} · {self.get_status_display()}'


class PaymentEvent(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='events')
    status = models.CharField(max_length=15)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.payment} · {self.status}'


class VoucherUsage(models.Model):
    """One voucher used on one order. An order may stack one code of each group: DavidFood, the shop, free delivery."""
    voucher = models.ForeignKey(Voucher, on_delete=models.PROTECT, related_name='usages')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='voucher_usages')
    amount = models.DecimalField('Số tiền giảm', max_digits=12, decimal_places=0, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['order', 'voucher'], name='unique_voucher_per_order')]

    def __str__(self):
        return f'{self.voucher} · {self.user}'


class DeliveryProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='delivery_profile')
    available = models.BooleanField('Sẵn sàng nhận đơn', default=True)
    district = models.CharField('Khu vực nhận đơn', max_length=80, default='Cầu Giấy')
    vehicle = models.CharField('Phương tiện', max_length=80, default='Xe máy')
    # Live position while the shipper holds an active delivery (sent by the shipper's browser, cleared when idle).
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    accuracy = models.PositiveIntegerField('Sai số vị trí (m)', null=True, blank=True)
    located_at = models.DateTimeField('Cập nhật vị trí lúc', null=True, blank=True)

    def __str__(self):
        return f'Shipper {self.user}'


class DeliveryAssignment(models.Model):
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name='assignment')
    shipper = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    arrived_at = models.DateTimeField(null=True, blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    income = models.DecimalField('Thu nhập demo', max_digits=12, decimal_places=0)
    near_notified = models.BooleanField('Đã báo khách shipper sắp đến', default=False)

    def __str__(self):
        return f'{self.order} · {self.shipper}'
