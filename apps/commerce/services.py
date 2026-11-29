import uuid
from decimal import Decimal, ROUND_HALF_UP
from math import radians, sin, cos, asin, sqrt
from urllib.parse import quote, urlencode
from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.templatetags.static import static
from django.utils import timezone
from apps.catalog.models import Dish, DishOption
from apps.accounts.models import Address, User
from apps.core.models import SystemSetting
from apps.core.services import require_actor, notify, audit
from apps.core.money import vnd as vnd_text
from .models import (Cart, CartItem, Order, OrderItem, OrderHistory, Voucher, VoucherUsage,
                     Payment, PaymentEvent, DeliveryProfile, DeliveryAssignment)


def money(value):
    return Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)


def bank_configured():
    return all([settings.PAYMENT_BANK_ID, settings.PAYMENT_ACCOUNT_NO, settings.PAYMENT_ACCOUNT_NAME])


def payment_methods():
    """Methods offered at checkout: cash and bank transfer; the simulated wallet only when PAYMENT_DEMO_WALLET is on."""
    methods = {'cod': 'Tiền mặt khi nhận hàng'}
    if bank_configured():
        methods['qr'] = 'Chuyển khoản ngân hàng (VietQR)'
    if settings.PAYMENT_DEMO_WALLET:
        methods['wallet'] = 'Ví điện tử demo'
    return methods


def order_code_for(token):
    """The code an order placed with this checkout token gets, so a transfer memo shown before ordering matches the order."""
    return 'DF' + uuid.UUID(str(token)).hex[:12].upper()


def vietqr(amount, memo):
    """Bank details and a VietQR image (scannable by every Vietnamese banking app) for a transfer of `amount` with `memo`."""
    params = urlencode({'amount': int(amount), 'addInfo': memo, 'accountName': settings.PAYMENT_ACCOUNT_NAME})
    return {'bank': settings.PAYMENT_BANK_NAME, 'account_no': settings.PAYMENT_ACCOUNT_NO, 'account_name': settings.PAYMENT_ACCOUNT_NAME,
            'amount': amount, 'memo': memo,
            # the account's own QR without an amount, for when img.vietqr.io is unreachable
            'static_qr': static(settings.PAYMENT_STATIC_QR) if settings.PAYMENT_STATIC_QR else '',
            'qr_url': f'https://img.vietqr.io/image/{quote(settings.PAYMENT_BANK_ID)}-{quote(settings.PAYMENT_ACCOUNT_NO)}-compact2.png?{params}'}


def transfer_info(order):
    return vietqr(order.total, order.code)


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(lambda x: radians(float(x)), [lat1, lon1, lat2, lon2])
    value = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(min(1, value)))


def delivery_fee(distance):
    base = Decimal(SystemSetting.get_value('delivery_base', '15000'))
    threshold = Decimal(SystemSetting.get_value('delivery_free_km', '3'))
    per_km = Decimal(SystemSetting.get_value('delivery_per_km', '3000'))
    return money(base + max(Decimal(0), Decimal(str(distance)) - threshold) * per_km)


@transaction.atomic
def add_to_cart(user, dish_id, quantity=1, option_ids=None, replace=False, note='', person=''):
    require_actor(user, 'customer')
    User.objects.select_for_update().get(pk=user.pk)  # Serialize first cart creation too.
    cart, _ = Cart.objects.get_or_create(user=user)
    cart = Cart.objects.select_for_update().get(pk=cart.pk)
    dish = Dish.objects.select_related('restaurant__owner').get(pk=dish_id)
    if not dish.available or not dish.restaurant.is_open or dish.stock < quantity:
        raise ValidationError('Món ngừng bán, hết số lượng hoặc nhà hàng đang đóng cửa.')
    if not 1 <= quantity <= 99:
        raise ValidationError('Số lượng phải từ 1 đến 99.')
    options = list(DishOption.objects.filter(pk__in=option_ids or [], dish=dish, available=True))
    if len(options) != len(set(option_ids or [])):
        raise ValidationError('Tùy chọn món không hợp lệ.')
    other = cart.items.exclude(dish__restaurant=dish.restaurant).exists()
    if other and not replace:
        raise ValidationError('Giỏ chỉ chứa món của một nhà hàng. Xác nhận thay giỏ để tiếp tục.')
    if other:
        cart.items.all().delete()
    person = ' '.join(person.split())[:40]
    for item in cart.items.filter(dish=dish, note=note, person=person).prefetch_related('options'):
        if {o.pk for o in item.options.all()} == {o.pk for o in options}:
            if item.quantity + quantity > min(dish.stock, 99):
                raise ValidationError('Số lượng vượt giới hạn hoặc tồn kho.')
            item.quantity += quantity
            item.save(update_fields=['quantity'])
            return item
    item = CartItem.objects.create(cart=cart, dish=dish, quantity=quantity, note=note, person=person)
    item.options.set(options)
    from apps.intelligence.models import Interaction
    Interaction.objects.create(user=user, dish=dish, kind='cart')
    return item


def cart_summary(user):
    """What the floating cart bar shows: one restaurant, item count, subtotal and the quantity of each dish (for card badges)."""
    items = list(CartItem.objects.filter(cart__user=user).select_related('dish__restaurant').prefetch_related('options'))
    if not items:
        return None
    restaurant = items[0].dish.restaurant
    quantities = {}
    for item in items:
        quantities[item.dish_id] = quantities.get(item.dish_id, 0) + item.quantity
    return {'count': sum(quantities.values()), 'subtotal': sum((item.total for item in items), Decimal(0)),
            'restaurant': restaurant.name, 'restaurant_slug': restaurant.slug, 'quantities': quantities}


@transaction.atomic
def update_cart(user, item_id, quantity):
    require_actor(user, 'customer')
    Cart.objects.select_for_update().get(user=user)
    item = CartItem.objects.get(pk=item_id, cart__user=user)
    if quantity == 0:
        item.delete()
        return
    if not 1 <= quantity <= min(99, item.dish.stock):
        raise ValidationError('Số lượng không hợp lệ hoặc vượt tồn kho.')
    item.quantity = quantity
    item.save(update_fields=['quantity'])


VOUCHER_GROUPS = [('platform', 'Mã của DavidFood'), ('shop', 'Mã của quán'), ('ship', 'Mã miễn phí giao hàng')]
GROUP_LABEL = dict(VOUCHER_GROUPS)
GROUP_SHORT = {'platform': 'DavidFood', 'shop': 'quán', 'ship': 'phí giao'}


def voucher_discount(voucher, user, subtotal, fee, restaurant, food_left=None):
    """How much one voucher takes off. Conditions (dates, minimum order, shop, limits, new customers) are checked on
    the real order; the amount is taken from `food_left` (food still to pay after an earlier code) or from the fee."""
    now = timezone.now()
    if not voucher.active or not voucher.starts_at <= now <= voucher.ends_at:
        raise ValidationError('Mã giảm giá chưa có hiệu lực hoặc đã hết hạn.')
    if subtotal < voucher.min_order:
        raise ValidationError(f'Đơn cần đạt tối thiểu {vnd_text(voucher.min_order)}.')
    if voucher.restaurant_id and voucher.restaurant_id != restaurant.pk:
        raise ValidationError('Mã không áp dụng cho nhà hàng này.')
    if voucher.usages.count() >= voucher.usage_limit or voucher.usages.filter(user=user).count() >= voucher.per_user_limit:
        raise ValidationError('Mã đã hết lượt sử dụng.')
    if voucher.new_customer_only and Order.objects.filter(customer=user).exclude(status__in=['cancelled', 'rejected']).exists():
        raise ValidationError('Mã chỉ dành cho khách hàng mới.')
    if voucher.kind == 'shipping':
        return money(min(fee, voucher.max_discount))
    food = subtotal if food_left is None else food_left
    amount = food * voucher.value / 100 if voucher.kind == 'percent' else voucher.value
    return money(max(Decimal(0), min(amount, voucher.max_discount, food if food_left is not None else subtotal + fee)))


def parse_codes(value):
    """'FOODIE20, freeship' -> ['FOODIE20', 'FREESHIP'] (order kept, duplicates and blanks dropped, at most 6)."""
    seen = []
    for code in str(value or '').replace(';', ',').replace(' ', ',').split(','):
        code = code.strip().upper()[:30]
        if code and code not in seen:
            seen.append(code)
    return seen[:6]


def resolve_vouchers(codes):
    """Codes -> ({group: voucher}, [(code, error)]). One code per group; a later code replaces an earlier one of the
    same group (picking another DavidFood code swaps it), so the newest choice wins."""
    chosen, errors = {}, []
    qs = Voucher.objects.select_related('restaurant')
    for code in codes:
        voucher = qs.filter(code__iexact=code).first()
        if not voucher:
            errors.append((code, f'Mã {code} không tồn tại.'))
            continue
        chosen[voucher.group] = voucher
    return chosen, errors


def apply_vouchers(chosen, user, subtotal, fee, restaurant):
    """Stack the chosen vouchers like food apps: the shop code, then the DavidFood code on the food that is left,
    then the free-delivery code on the fee. Returns [(group, voucher, amount)]; raises if one is not usable."""
    lines, food_left = [], subtotal
    for group in ('shop', 'platform'):
        voucher = chosen.get(group)
        if voucher:
            amount = voucher_discount(voucher, user, subtotal, fee, restaurant, food_left=food_left)
            food_left -= amount
            lines.append((group, voucher, amount))
    if chosen.get('ship'):
        lines.append(('ship', chosen['ship'], voucher_discount(chosen['ship'], user, subtotal, fee, restaurant)))
    return lines


def voucher_options(user, subtotal, fee, restaurant, fee_known=True, chosen=None):
    """Every voucher this customer holds for this cart, grouped like food apps (DavidFood / shop / free delivery):
    what it gives ("Giảm 20% · tối đa 30.000đ"), how much it takes off THIS order next to the other chosen codes, or
    why it cannot be used yet (shown greyed out). Codes the customer can never use here are left out."""
    chosen = chosen or {}
    now = timezone.now()
    vouchers = (Voucher.objects.filter(active=True, starts_at__lte=now, ends_at__gte=now)
                .filter(Q(restaurant__isnull=True) | Q(restaurant=restaurant)).select_related('restaurant')
                .annotate(used_total=Count('usages', distinct=True), used_mine=Count('usages', filter=Q(usages__user=user), distinct=True)))
    returning = Order.objects.filter(customer=user).exclude(status__in=['cancelled', 'rejected']).exists()
    shop_amount = Decimal(0)
    if chosen.get('shop'):
        try:
            shop_amount = voucher_discount(chosen['shop'], user, subtotal, fee, restaurant, food_left=subtotal)
        except ValidationError:
            pass
    options = []
    for v in vouchers:
        if v.used_total >= v.usage_limit or v.used_mine >= v.per_user_limit or (v.new_customer_only and returning):
            continue
        group = v.group
        option = {'code': v.code, 'name': v.name, 'headline': v.headline, 'terms': v.terms, 'kind': v.kind, 'group': group,
                  'group_label': GROUP_LABEL[group], 'uses_left': v.per_user_limit - v.used_mine, 'usable': False, 'amount': 0,
                  'reason': '', 'best': False, 'capped': False, 'selected': chosen.get(group) is not None and chosen[group].pk == v.pk}
        if subtotal < v.min_order:
            option['reason'] = f'Mua thêm {vnd_text(v.min_order - subtotal)} để dùng mã'
            option['short'] = v.min_order - subtotal
        elif group == 'ship' and not fee_known:
            option['reason'] = 'Chọn địa chỉ để tính phí giao được giảm'
        else:
            food_left = subtotal - shop_amount if group == 'platform' else subtotal
            amount = voucher_discount(v, user, subtotal, fee, restaurant, food_left=None if group == 'ship' else food_left)
            option.update(usable=amount > 0, amount=amount, reason='' if amount > 0 else 'Đơn này không còn khoản nào để giảm',
                          capped=v.kind == 'percent' and food_left * v.value / 100 > v.max_discount)
        options.append(option)
    options.sort(key=lambda o: ([g for g, _ in VOUCHER_GROUPS].index(o['group']), not o['usable'], -o['amount'], o.get('short', 0)))
    for group, _ in VOUCHER_GROUPS:
        first = next((o for o in options if o['group'] == group), None)
        if first and first['usable']:
            first['best'] = True
    for o in options:
        o.pop('short', None)
    return options


def checkout_quote(user, address_id=None, voucher_code='', method='', token=None):
    """Price the current cart for the checkout page (no locks, nothing saved): what the customer will pay with the
    chosen codes (one DavidFood code + one shop code + one free-delivery code) and, for a bank transfer, the VietQR for
    exactly that amount. checkout() recomputes everything when the order is placed."""
    items = list(Cart.objects.get_or_create(user=user)[0].items.select_related('dish__restaurant').prefetch_related('options'))
    subtotal = money(sum((item.total for item in items), Decimal(0)))
    codes = parse_codes(voucher_code)
    result = {'subtotal': subtotal, 'fee': None, 'discount': Decimal(0), 'total': subtotal, 'address_error': '',
              'voucher': {'code': ','.join(codes), 'ok': False, 'message': ''}, 'qr': None, 'vouchers': [], 'applied': [], 'codes': []}
    if not items:
        return result
    restaurant = items[0].dish.restaurant
    address = Address.objects.filter(pk=address_id, user=user).first() if address_id else None
    if address:
        distance = haversine(restaurant.latitude, restaurant.longitude, address.latitude, address.longitude)
        if distance > restaurant.service_radius:
            result['address_error'] = 'Địa chỉ nằm ngoài bán kính giao hàng của nhà hàng.'
        else:
            result['fee'] = delivery_fee(distance)
    fee = result['fee'] or Decimal(0)
    chosen, errors = resolve_vouchers(codes)
    messages, usable = [message for _, message in errors], {}
    for group in ('shop', 'platform', 'ship'):          # keep each code that works; explain each one that does not
        voucher = chosen.get(group)
        if not voucher:
            continue
        try:
            if group == 'ship' and result['fee'] is None:
                raise ValidationError('Chọn địa chỉ nhận hàng để áp dụng mã miễn phí giao.')
            apply_vouchers({**usable, group: voucher}, user, subtotal, fee, restaurant)
            usable[group] = voucher
        except ValidationError as error:
            messages.append(f'{voucher.code}: ' + ' '.join(error.messages))
    lines = apply_vouchers(usable, user, subtotal, fee, restaurant)
    result['applied'] = [{'code': v.code, 'group': g, 'group_label': GROUP_LABEL[g], 'label': f'Mã {GROUP_SHORT[g]}',
                          'headline': v.headline, 'amount': amount} for g, v, amount in lines]
    result['codes'] = [line['code'] for line in result['applied']]
    result['discount'] = sum((line['amount'] for line in result['applied']), Decimal(0))
    if result['applied']:
        parts = ', '.join(f"{a['code']} ({a['headline'].lower()}) −{vnd_text(a['amount'])}" for a in result['applied'])
        result['voucher'].update(ok=True, code=','.join(result['codes']), message=f'Đã áp dụng {parts}. Tổng giảm {vnd_text(result["discount"])}.')
    if messages:
        result['voucher']['message'] = ' '.join(([result['voucher']['message']] if result['applied'] else []) + messages)
        result['voucher']['ok'] = False if not result['applied'] else result['voucher']['ok']
        result['voucher']['errors'] = messages
    result['total'] = subtotal + fee - result['discount']
    result['vouchers'] = voucher_options(user, subtotal, fee, restaurant, result['fee'] is not None, usable)
    if method == 'qr' and bank_configured() and token and result['fee'] is not None and result['total'] > 0:
        result['qr'] = vietqr(result['total'], order_code_for(token))
    return result


@transaction.atomic
def checkout(user, address_id, method, voucher_code='', note='', token=None):
    require_actor(user, 'customer')
    if settings.EMAIL_VERIFICATION and not user.email_verified:
        raise ValidationError('Vui lòng xác thực email (xem hộp thư hoặc trang tài khoản) trước khi đặt món.')
    if method not in payment_methods():
        raise ValidationError('Phương thức thanh toán không hợp lệ.')
    User.objects.select_for_update().get(pk=user.pk)
    if token:
        prior = Order.objects.filter(checkout_token=token).first()
        if prior:
            if prior.customer_id != user.pk:
                raise PermissionDenied('Mã checkout không thuộc tài khoản của bạn.')
            return prior
    address = Address.objects.get(pk=address_id, user=user)
    cart = Cart.objects.select_for_update().get(user=user)
    items = list(cart.items.select_related('dish__restaurant__owner').prefetch_related('options').order_by('dish_id'))
    if not items:
        raise ValidationError('Giỏ hàng đang trống.')
    restaurant = items[0].dish.restaurant
    if any(item.dish.restaurant_id != restaurant.pk for item in items) or not restaurant.is_open:
        raise ValidationError('Nhà hàng đang đóng cửa hoặc giỏ hàng không hợp lệ.')
    distance = haversine(restaurant.latitude, restaurant.longitude, address.latitude, address.longitude)
    if distance > restaurant.service_radius:
        raise ValidationError('Địa chỉ nằm ngoài bán kính giao hàng của nhà hàng.')
    fee, subtotal = delivery_fee(distance), Decimal(0)
    snapshots = []
    # Lock dishes in primary-key order so stock cannot be oversold by parallel checkouts.
    locked = {d.pk: d for d in Dish.objects.select_for_update().filter(pk__in=[i.dish_id for i in items]).order_by('pk')}
    quantities = {}
    for item in items:
        dish = locked[item.dish_id]
        quantities[dish.pk] = quantities.get(dish.pk, 0) + item.quantity
        options = list(DishOption.objects.select_for_update().filter(pk__in=item.options.values_list('pk', flat=True)))
        if not dish.available or quantities[dish.pk] > dish.stock or any(not o.available or o.dish_id != dish.pk for o in options):
            raise ValidationError('Món hoặc topping không còn đủ số lượng / ngừng bán.')
        price = dish.price + sum((o.price for o in options), Decimal(0))
        subtotal += price * item.quantity
        snapshots.append((item, dish, price, [{'name': o.name, 'price': str(o.price)} for o in options]))
    # Lock the chosen vouchers in primary-key order so their usage limits cannot be overrun by parallel checkouts.
    codes = parse_codes(voucher_code)
    locked_vouchers = {v.code.upper(): v for v in Voucher.objects.select_for_update().filter(code__in=codes).select_related('restaurant').order_by('pk')}
    if any(code not in locked_vouchers for code in codes):
        raise ValidationError('Mã giảm giá không tồn tại.')
    chosen = {}
    for code in codes:                                           # one per group; the later choice replaces an earlier one
        chosen[locked_vouchers[code].group] = locked_vouchers[code]
    lines = apply_vouchers(chosen, user, subtotal, fee, restaurant)
    discount = sum((amount for _, _, amount in lines), Decimal(0))
    voucher = lines[0][1] if lines else None                     # Order.voucher keeps the first code for old reports
    values = dict(customer=user, restaurant=restaurant, recipient=address.recipient, phone=address.phone,
        address=address.street, district=address.district, latitude=address.latitude, longitude=address.longitude,
        note=note, subtotal=subtotal, delivery_fee=fee, discount=discount, total=subtotal + fee - discount, voucher=voucher)
    if token:
        values['checkout_token'] = token
        values['code'] = order_code_for(token)  # the memo of the VietQR already shown on the checkout page
    order = Order.objects.create(**values)
    for item, dish, price, options in snapshots:
        OrderItem.objects.create(order=order, dish=dish, name=dish.name, unit_price=price, quantity=item.quantity,
                                 options_snapshot=options, note=item.note, person=item.person)
    for dish_id, qty in quantities.items():
        dish = locked[dish_id]
        dish.stock -= qty
        dish.save(update_fields=['stock'])
    for _, used, amount in lines:
        VoucherUsage.objects.create(voucher=used, user=user, order=order, amount=amount)
    payment = Payment.objects.create(order=order, method=method, amount=order.total)
    PaymentEvent.objects.create(payment=payment, status='pending', actor=user)
    OrderHistory.objects.create(order=order, status='pending', actor=user)
    cart.items.all().delete()
    notify(user, 'Đặt món thành công: ' + order.code, f'/don-hang/{order.pk}/')
    notify(restaurant.owner, 'Có đơn hàng mới: ' + order.code, f'/don-hang/{order.pk}/')
    audit(user, 'Tạo đơn hàng', order)
    return order


@transaction.atomic
def pay_demo(user, order_id, success):
    require_actor(user, 'customer')
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.customer_id != user.pk:
        raise PermissionDenied('Bạn không được thanh toán đơn của người khác.')
    payment = Payment.objects.select_for_update().get(order=order)
    if payment.method != 'wallet' or payment.status in ('success', 'refunded') or order.status != 'pending':
        raise ValidationError('Giao dịch không cho phép thanh toán lại.')
    payment.status = 'success' if success else 'failed'
    payment.save(update_fields=['status', 'updated_at'])
    PaymentEvent.objects.create(payment=payment, status=payment.status, actor=user)
    audit(user, 'Thanh toán mô phỏng', order, {'status': payment.status})
    return payment


def _set_payment(payment, status, actor):
    payment.status = status
    payment.save(update_fields=['status', 'updated_at'])
    PaymentEvent.objects.create(payment=payment, status=status, actor=actor)


@transaction.atomic
def report_transfer(user, order_id):
    """Customer says the bank transfer was sent; an admin must reconcile it against the bank statement."""
    require_actor(user, 'customer')
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.customer_id != user.pk:
        raise PermissionDenied('Bạn không được thanh toán đơn của người khác.')
    payment = Payment.objects.select_for_update().get(order=order)
    if payment.method != 'qr' or payment.status not in ('pending', 'failed') or order.status != 'pending':
        raise ValidationError('Đơn này không ở trạng thái chờ chuyển khoản.')
    _set_payment(payment, 'verifying', user)
    for admin in User.objects.filter(role='admin', is_active=True):
        notify(admin, f'Cần đối soát chuyển khoản {order.code} ({vnd_text(order.total)})', f'/don-hang/{order.pk}/')
    audit(user, 'Báo đã chuyển khoản', order)
    return payment


@transaction.atomic
def confirm_transfer(user, order_id, received):
    """Admin confirms (or rejects) that the transfer with the order code reached the bank account."""
    require_actor(user, 'admin')
    order = Order.objects.select_for_update().select_related('restaurant__owner').get(pk=order_id)
    payment = Payment.objects.select_for_update().get(order=order)
    if payment.method != 'qr' or payment.status not in ('pending', 'verifying'):
        raise ValidationError('Giao dịch không ở trạng thái chờ đối soát.')
    _set_payment(payment, 'success' if received else 'failed', user)
    if received:
        notify(order.customer, f'Đã nhận tiền chuyển khoản cho đơn {order.code}', f'/don-hang/{order.pk}/')
        notify(order.restaurant.owner, f'Đơn {order.code} đã thanh toán, có thể xác nhận đơn', f'/don-hang/{order.pk}/')
    else:
        notify(order.customer, f'Chưa nhận được tiền cho đơn {order.code}. Vui lòng kiểm tra lại nội dung chuyển khoản.', f'/don-hang/{order.pk}/')
    audit(user, 'Đối soát chuyển khoản', order, {'received': received})
    return payment


def visible_orders(user):
    if user.role == 'admin':
        return Order.objects.all()
    if user.role == 'restaurant':
        return Order.objects.filter(restaurant__owner=user)
    if user.role == 'shipper':
        return Order.objects.filter(shipper=user)
    return Order.objects.filter(customer=user)


@transaction.atomic
def transition_order(user, order_id, target):
    require_actor(user, 'customer', 'restaurant', 'shipper', 'admin')
    order = Order.objects.select_for_update().select_related('restaurant', 'payment').get(pk=order_id)
    graph = {'pending': ['accepted', 'rejected', 'cancelled'], 'accepted': ['preparing'], 'preparing': ['ready_for_pickup'],
             'ready_for_pickup': ['picked_up'], 'picked_up': ['delivering'], 'delivering': ['delivered'], 'delivered': ['completed']}
    if target not in graph.get(order.status, []):
        raise ValidationError('Không thể chuyển sang trạng thái này.')
    allowed = (user.role == 'admin' or
        (user.role == 'customer' and order.customer_id == user.pk and target in ('cancelled', 'completed')) or
        (user.role == 'restaurant' and order.restaurant.owner_id == user.pk and target in ('accepted', 'rejected', 'preparing', 'ready_for_pickup')) or
        (user.role == 'shipper' and order.shipper_id == user.pk and target in ('picked_up', 'delivering', 'delivered')))
    if not allowed:
        raise PermissionDenied('Bạn không được cập nhật đơn hàng này.')
    if target == 'accepted' and order.payment.method != 'cod' and order.payment.status != 'success':
        raise ValidationError('Đơn demo chưa thanh toán thành công.')
    if target in ('picked_up', 'delivering', 'delivered') and not order.shipper_id:
        raise ValidationError('Đơn chưa có người giao hàng nhận.')
    if target in ('cancelled', 'rejected'):
        for item in order.items.order_by('dish_id'):
            dish = Dish.objects.select_for_update().get(pk=item.dish_id)
            dish.stock += item.quantity
            dish.save(update_fields=['stock'])
        if order.payment.status in ('success', 'verifying'):
            if order.payment.method == 'qr':
                for admin in User.objects.filter(role='admin', is_active=True):
                    notify(admin, f'Cần hoàn {vnd_text(order.total)} cho đơn {order.code} đã chuyển khoản', f'/don-hang/{order.pk}/')
            order.payment.status = 'refunded'
            order.payment.save(update_fields=['status', 'updated_at'])
            PaymentEvent.objects.create(payment=order.payment, status='refunded', actor=user)
    if target == 'delivered':
        DeliveryAssignment.objects.filter(order=order).update(delivered_at=timezone.now())
        if order.payment.method == 'cod':
            order.payment.status = 'success'
            order.payment.save(update_fields=['status', 'updated_at'])
            PaymentEvent.objects.create(payment=order.payment, status='success', actor=user)
    order.status = target
    order.save(update_fields=['status', 'updated_at'])
    OrderHistory.objects.create(order=order, status=target, actor=user)
    link = f'/don-hang/{order.pk}/'
    notify(order.customer, customer_step_title(order, target), link)
    # The other roles on this order hear about the steps they act on or wait for.
    if target == 'ready_for_pickup':
        shippers = DeliveryProfile.objects.filter(available=True, district=order.district, user__is_active=True,
                                                  user__approval='approved').select_related('user')
        for profile in shippers:
            notify(profile.user, f'Có đơn mới cần giao: {order.code} ({order.restaurant.name})', '/giao-hang/')
    if target in ('delivered', 'completed') or (target == 'cancelled' and user.pk == order.customer_id):
        notify(order.restaurant.owner, order.code + ' · ' + order.get_status_display(), link)
    if target == 'completed' and order.shipper_id:
        notify(order.shipper, f'Khách đã xác nhận nhận đủ món: {order.code}', link)
    audit(user, 'Cập nhật đơn hàng', order, {'status': target})
    return order


ACTIVE_DELIVERY = ('ready_for_pickup', 'picked_up', 'delivering')
LOCATION_FRESH_SECONDS = 120   # older than this, the map says the signal was lost
NEAR_KM = 0.3                  # "shipper is almost there" notification
SHIPPER_KMH = 20               # city scooter, straight-line estimate


def customer_step_title(order, target):
    """What the customer reads in the toast for each step; the delivery steps name the shipper, like ShopeeFood/GrabFood."""
    shipper = order.shipper.full_name if order.shipper_id else 'Shipper'
    titles = {'picked_up': f'{shipper} đã lấy món của đơn {order.code}',
              'delivering': f'{shipper} đang trên đường giao đơn {order.code} đến bạn',
              'delivered': f'Đơn {order.code} đã được giao đến nơi. Chúc bạn ngon miệng!'}
    return titles.get(target) or order.code + ' · ' + order.get_status_display()


def update_shipper_location(user, lat, lng, accuracy=None):
    """Store the shipper's GPS fix while a delivery is active. Returns False (and stores nothing) when the shipper is idle."""
    require_actor(user, 'shipper')
    try:
        lat, lng = float(lat), float(lng)
        accuracy = None if accuracy in (None, '') else max(0, min(int(float(accuracy)), 100000))
    except (TypeError, ValueError):
        raise ValidationError('Tọa độ không hợp lệ.')
    if not (-90 <= lat <= 90 and -180 <= lng <= 180) or lat != lat or lng != lng:
        raise ValidationError('Tọa độ không hợp lệ.')
    profile, _ = DeliveryProfile.objects.get_or_create(user=user)
    active = list(Order.objects.filter(shipper=user, status__in=ACTIVE_DELIVERY))
    if not active:
        # Privacy: no position is kept outside deliveries.
        if profile.located_at:
            DeliveryProfile.objects.filter(pk=profile.pk).update(latitude=None, longitude=None, accuracy=None, located_at=None)
        return False
    DeliveryProfile.objects.filter(pk=profile.pk).update(latitude=round(lat, 7), longitude=round(lng, 7), accuracy=accuracy,
                                                         located_at=timezone.now())
    for order in active:
        if order.status == 'delivering' and haversine(lat, lng, order.latitude, order.longitude) <= NEAR_KM:
            # filter().update() is atomic: only the first fix inside the radius sends the notification.
            if DeliveryAssignment.objects.filter(order=order, near_notified=False).update(near_notified=True):
                notify(order.customer, f'Shipper sắp đến nơi, bạn chuẩn bị nhận đơn {order.code} nhé!', f'/don-hang/{order.pk}/')
    return True


def tracking_info(order):
    """Live delivery data for the order page (map, stage, distance, ETA); None when no shipper is on the way."""
    if not order.shipper_id or order.status not in ACTIVE_DELIVERY:
        return None
    profile = DeliveryProfile.objects.filter(user_id=order.shipper_id).first()
    restaurant = order.restaurant
    to_restaurant = order.status == 'ready_for_pickup'
    arrived = to_restaurant and DeliveryAssignment.objects.filter(order=order, arrived_at__isnull=False).exists()
    stage = ('Shipper đã đến nhà hàng, đang chờ lấy món' if arrived else 'Shipper đang đến nhà hàng lấy món' if to_restaurant
             else 'Shipper đã lấy món, chuẩn bị giao đến bạn' if order.status == 'picked_up' else 'Shipper đang trên đường giao đến bạn')
    data = {'stage': stage, 'to_restaurant': to_restaurant,
            'shipper': {'name': order.shipper.full_name, 'phone': order.shipper.phone, 'vehicle': profile.vehicle if profile else ''},
            'restaurant': {'name': restaurant.name, 'lat': float(restaurant.latitude), 'lng': float(restaurant.longitude)},
            'destination': {'lat': float(order.latitude), 'lng': float(order.longitude)},
            'position': None, 'remaining_km': None, 'eta_minutes': None}
    if profile and profile.located_at and profile.latitude is not None:
        age = max(0, int((timezone.now() - profile.located_at).total_seconds()))
        lat, lng = float(profile.latitude), float(profile.longitude)
        data['position'] = {'lat': lat, 'lng': lng, 'accuracy': profile.accuracy, 'at': profile.located_at.isoformat(),
                            'age': age, 'stale': age > LOCATION_FRESH_SECONDS}
        if to_restaurant:   # still has to reach the restaurant, then ride to the customer
            km = (haversine(lat, lng, restaurant.latitude, restaurant.longitude)
                  + haversine(restaurant.latitude, restaurant.longitude, order.latitude, order.longitude))
        else:
            km = haversine(lat, lng, order.latitude, order.longitude)
        data['remaining_km'] = round(km, 2)
        data['eta_minutes'] = max(1, round(km / SHIPPER_KMH * 60) + (5 if to_restaurant and not arrived else 0))
    return data


@transaction.atomic
def claim_delivery(user, order_id):
    require_actor(user, 'shipper')
    profile = DeliveryProfile.objects.select_for_update().get(user=user)
    if not profile.available:
        raise ValidationError('Hãy bật sẵn sàng nhận đơn.')
    limit = int(SystemSetting.get_value('shipper_max_active', '5'))
    if Order.objects.filter(shipper=user, status__in=ACTIVE_DELIVERY).count() >= limit:
        raise ValidationError(f'Bạn đang giữ {limit} đơn chưa giao xong. Hãy giao xong bớt đơn trước khi nhận thêm.')
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != 'ready_for_pickup' or order.shipper_id or order.district != profile.district:
        raise ValidationError('Đơn không còn khả dụng hoặc ngoài khu vực của bạn.')
    order.shipper = user
    order.save(update_fields=['shipper'])
    assignment = DeliveryAssignment.objects.create(order=order, shipper=user, income=order.delivery_fee)
    notify(order.customer, f'{user.full_name} đã nhận đơn {order.code} và đang đến nhà hàng lấy món', f'/don-hang/{order.pk}/')
    notify(order.restaurant.owner, f'{user.full_name} đã nhận giao đơn {order.code}', f'/don-hang/{order.pk}/')
    audit(user, 'Nhận đơn giao', order)
    return assignment
