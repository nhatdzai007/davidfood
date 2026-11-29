"""Move every location still in Saigon (older demo data) to real streets in Hà Nội, around ĐH Greenwich (Cầu Giấy),
rename the Saigon-style demo dishes/restaurants, and give each demo dish its own photo.

    python manage.py hanoi_refresh --dry-run   # only count what would change
    python manage.py hanoi_refresh

Safe to run again: rows already in Hà Nội are left alone (a row counts as "in Saigon" when its latitude is south of
16°N or its text names a Saigon district). Order and booking history is kept; only addresses and coordinates change.
"""
import re
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Address, User
from apps.catalog.models import Dish, Restaurant
from apps.chefs.models import Booking, Chef
from apps.commerce.models import DeliveryProfile, Order, OrderItem
from apps.core.demo_data import MENUS, RENAMED, RESTAURANTS, slug

# Real streets near ĐH Greenwich Hà Nội: (street, district value used by the site, lat, lng), geocoded 2026-11-28.
STREETS = [
    ('Phố Duy Tân', 'Dịch Vọng', 21.02998, 105.79020), ('Phố Dương Đình Nghệ', 'Yên Hòa', 21.02332, 105.79002),
    ('Phố Trần Thái Tông', 'Dịch Vọng', 21.03119, 105.78836), ('Phố Trung Kính', 'Yên Hòa', 21.02297, 105.79031),
    ('Phố Nguyễn Khang', 'Cầu Giấy', 21.02923, 105.80014), ('Phố Xuân Thủy', 'Cầu Giấy', 21.03802, 105.78409),
    ('Đường Hoàng Quốc Việt', 'Nghĩa Đô', 21.04621, 105.79030), ('Phố Nguyễn Phong Sắc', 'Nghĩa Đô', 21.04376, 105.79039),
    ('Phố Trần Duy Hưng', 'Yên Hòa', 21.00993, 105.79638), ('Phố Nguyễn Chánh', 'Yên Hòa', 21.01677, 105.78845),
    ('Phố Mạc Thái Tổ', 'Yên Hòa', 21.01903, 105.79235), ('Phố Chùa Láng', 'Láng', 21.02315, 105.80187),
    ('Phố Nguyễn Văn Huyên', 'Cầu Giấy', 21.03650, 105.79709), ('Phố Tô Hiệu', 'Nghĩa Đô', 21.04284, 105.79708),
    ('Phố Trần Quốc Hoàn', 'Dịch Vọng', 21.04164, 105.78839), ('Phố Tôn Thất Thuyết', 'Dịch Vọng', 21.02782, 105.78728),
    ('Phố Yên Hòa', 'Yên Hòa', 21.02296, 105.79270), ('Phố Nghĩa Tân', 'Nghĩa Đô', 21.04346, 105.79166),
    ('Phố Trần Đăng Ninh', 'Cầu Giấy', 21.03588, 105.79378), ('Phố Phạm Văn Bạch', 'Cầu Giấy', 21.02453, 105.78936),
    ('Phố Nguyễn Chí Thanh', 'Láng', 21.02136, 105.80592), ('Phố Kim Mã', 'Ba Đình', 21.03020, 105.81289),
    ('Phố Hoàng Đạo Thúy', 'Yên Hòa', 21.00823, 105.80162), ('Phố Phạm Hùng', 'Từ Liêm', 21.02899, 105.77717),
    ('Phố Thái Hà', 'Đống Đa', 21.01541, 105.81662),
]
SAIGON = ['Quận 1', 'Quận 3', 'Quận 5', 'Quận 7', 'Quận 10', 'Bình Thạnh', 'Phú Nhuận', 'Gò Vấp', 'Tân Bình', 'Thủ Đức',
          'Hồ Chí Minh', 'TP.HCM', 'TPHCM', 'Sài Gòn', 'Saigon']
SOUTH = Decimal('16')
STATIC = Path(settings.BASE_DIR) / 'static'


def text_q(*fields):
    q = Q()
    for field in fields:
        for word in SAIGON:
            q |= Q(**{f'{field}__icontains': word})
    return q


def point(index, spread=Decimal('0.0006')):
    """A spot on street `index` (small deterministic offset so customers on one street are not on one dot)."""
    street, district, lat, lng = STREETS[index % len(STREETS)]
    k = index // len(STREETS)
    offset = Decimal(k % 5 - 2) * spread
    return street, district, (Decimal(str(lat)) + offset).quantize(Decimal('0.0000001')), (Decimal(str(lng)) - offset).quantize(Decimal('0.0000001'))


class Command(BaseCommand):
    help = 'Chuyển toàn bộ địa chỉ còn ở Sài Gòn ra Hà Nội, đổi tên món kiểu miền Nam và gán ảnh riêng cho từng món.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        with transaction.atomic():
            report = self.refresh()
            if options['dry_run']:
                transaction.set_rollback(True)
        for label, count in report.items():
            self.stdout.write(f'{label}: {count}')
        self.stdout.write(self.style.SUCCESS('Chạy thử, chưa ghi gì.' if options['dry_run'] else 'Đã cập nhật dữ liệu sang Hà Nội.'))

    def refresh(self):
        report = {}
        # --- restaurants: rename + real Hà Nội address
        names = dict(RENAMED)
        moved = 0
        for r in Restaurant.objects.filter(name__in=list(names)):
            old = r.name
            r.name = names[old]
            r.description = r.description.replace(old, r.name)
            r.save(update_fields=['name', 'description'])
            User.objects.filter(pk=r.owner_id, full_name=f'Chủ {old}').update(full_name=f'Chủ {r.name}')
        partners = Restaurant.objects.filter(Q(latitude__lt=SOUTH) | text_q('address', 'district', 'description')).order_by('pk')
        for i, r in enumerate(partners):
            street, district, lat, lng = point(i, Decimal('0'))
            r.address = f'{12 + i * 7} {street}'  # templates and the PDF append the district themselves
            r.district, r.latitude, r.longitude = district, lat, lng
            r.description = re.sub(r'phục vụ tại [^.]+', f'phục vụ tại {district}', r.description)
            for word in sorted(SAIGON, key=len, reverse=True):
                r.description = r.description.replace(word, 'Hà Nội')
            r.save(update_fields=['address', 'district', 'latitude', 'longitude', 'description'])
            moved += 1
        report['Nhà hàng chuyển ra Hà Nội'] = moved
        # Earlier runs wrote "<số> <phố>, <phường>, Hà Nội" into address, so pages showed the ward twice.
        fixed = 0
        for r in Restaurant.objects.filter(address__endswith=', Hà Nội'):
            suffix = f', {r.district}, Hà Nội'
            if r.address.endswith(suffix):
                r.address = r.address[:-len(suffix)]
                r.save(update_fields=['address'])
                fixed += 1
        report['Địa chỉ nhà hàng bỏ phường lặp'] = fixed
        # Old notifications still carry the previous brand name.
        from apps.core.models import Notification
        renamed = 0
        for n in Notification.objects.filter(Q(title__contains='FoodieHome') | Q(body__contains='FoodieHome')):
            n.title, n.body = n.title.replace('FoodieHome', 'DavidFood'), n.body.replace('FoodieHome', 'DavidFood')
            n.save(update_fields=['title', 'body'])
            renamed += 1
        report['Thông báo đổi tên FoodieHome → DavidFood'] = renamed
        # Demo logins follow the project name: x@foodiehome.local -> x@davidfood.local (password unchanged).
        moved = 0
        for u in User.objects.filter(email__endswith='@foodiehome.local'):
            new_email = u.email[:-len('@foodiehome.local')] + '@davidfood.local'
            if not User.objects.filter(email__iexact=new_email).exists():
                u.email = new_email
                u.username = new_email if u.username.endswith('@foodiehome.local') else u.username
                u.save(update_fields=['email', 'username'])
                moved += 1
        report['Email demo đổi sang @davidfood.local'] = moved
        # Shop vouchers (each restaurant's own codes) and a delivery-fee code, so checkout can stack
        # one DavidFood code + one shop code + one free-delivery code like food apps.
        from datetime import timedelta
        from apps.commerce.models import Voucher
        start, end = timezone.now() - timedelta(days=1), timezone.now() + timedelta(days=60)
        created = 0
        for r in Restaurant.objects.filter(source='partner', approved=True).order_by('pk'):
            initials = ''.join(w[0] for w in slug(r.name).split('-') if w).upper()[:5]
            for suffix, values in (('10', dict(kind='percent', value=10, max_discount=20000, min_order=80000,
                                               name=f'{r.name} giảm 10%', description='Mã riêng của quán, dùng cùng mã DavidFood và mã freeship.')),
                                   ('15K', dict(kind='fixed', value=15000, max_discount=15000, min_order=150000,
                                                name=f'{r.name} giảm 15.000đ', description='Mã riêng của quán cho đơn từ 150.000đ.'))):
                _, made = Voucher.objects.get_or_create(code=f'{initials}{suffix}', defaults=dict(
                    restaurant=r, starts_at=start, ends_at=end, usage_limit=500, per_user_limit=3, **values))
                created += made
        _, made = Voucher.objects.get_or_create(code='SHIP15K', defaults=dict(
            name='Giảm phí giao 15.000đ', description='Giảm tới 15.000đ phí giao, không cần đơn tối thiểu.', kind='shipping',
            value=0, max_discount=15000, min_order=0, starts_at=start, ends_at=end, usage_limit=1000, per_user_limit=5))
        report['Mã giảm giá của quán / freeship mới'] = created + made
        # --- customer addresses
        moved = 0
        for i, a in enumerate(Address.objects.filter(Q(latitude__lt=SOUTH) | text_q('street', 'district')).order_by('pk')):
            street, district, lat, lng = point(i)
            a.street, a.district, a.latitude, a.longitude = f'Số {5 + (i * 13) % 180} {street}', district, lat, lng
            a.save(update_fields=['street', 'district', 'latitude', 'longitude'])
            moved += 1
        report['Địa chỉ khách hàng'] = moved
        # --- orders follow the customer's (now Hà Nội) default address
        moved = 0
        for order in Order.objects.filter(Q(latitude__lt=SOUTH) | text_q('address', 'district')).select_related('customer'):
            home = order.customer.addresses.order_by('-is_default', 'pk').first()
            if home:
                order.address, order.district, order.latitude, order.longitude = home.street, home.district, home.latitude, home.longitude
            else:
                street, district, lat, lng = point(order.pk)
                order.address, order.district, order.latitude, order.longitude = f'Số {order.pk % 90 + 3} {street}', district, lat, lng
            order.save(update_fields=['address', 'district', 'latitude', 'longitude'])
            moved += 1
        report['Đơn hàng'] = moved
        moved = 0
        for booking in Booking.objects.filter(text_q('address', 'district')).select_related('customer'):
            home = booking.customer.addresses.order_by('-is_default', 'pk').first()
            street, district, _, _ = point(booking.pk)
            booking.address, booking.district = (home.street, home.district) if home else (f'Số {booking.pk % 90 + 3} {street}', district)
            booking.save(update_fields=['address', 'district'])
            moved += 1
        report['Lịch đặt đầu bếp'] = moved
        areas = settings.SERVICE_AREAS
        moved = 0
        for i, profile in enumerate(DeliveryProfile.objects.filter(text_q('district')).order_by('pk')):
            profile.district = areas[i % len(areas)]
            profile.save(update_fields=['district'])
            moved += 1
        report['Khu vực shipper'] = moved
        report['Khu vực phục vụ của đầu bếp'] = Chef.objects.filter(text_q('districts', 'bio')).update(districts=','.join(areas))
        # --- dishes: Hà Nội names, menu details and one photo per dish
        menu = {dish[0]: (dish, RESTAURANTS[i][0]) for i, items in enumerate(MENUS) for dish in items}
        renamed = photos = 0
        for dish in Dish.objects.filter(name__in=list(names)):
            new = names[dish.name]
            if new not in menu or Dish.objects.filter(slug=slug(new)).exclude(pk=dish.pk).exists():
                continue
            (_, price, _, ingredients), restaurant = menu[new]
            OrderItem.objects.filter(dish=dish, name=dish.name).update(name=new)
            dish.description = f'{new} được chế biến từ {ingredients}. Một lựa chọn thơm ngon từ {restaurant}, chuẩn bị khi nhận đơn.'
            dish.name, dish.slug, dish.ingredients, dish.price = new, slug(new), ingredients, price
            dish.taste = 'Cay' if 'cay' in new.lower() else dish.taste
            dish.save(update_fields=['name', 'slug', 'description', 'ingredients', 'price', 'taste'])
            renamed += 1
        # descriptions name the restaurant ("… từ Cơm Tấm Sườn Nướng"): follow the restaurant's new name
        restaurant_names = {old: new for old, new in names.items() if any(old == r[0] for r in RESTAURANTS) or new in {r[0] for r in RESTAURANTS}}
        for old, new in restaurant_names.items():
            for dish in Dish.objects.filter(description__contains=old):
                dish.description = dish.description.replace(old, new)
                dish.save(update_fields=['description'])
        for dish in Dish.objects.filter(description__icontains='Sài Gòn'):
            dish.description = dish.description.replace('Sài Gòn', 'Hà Nội')
            dish.save(update_fields=['description'])
        for dish in Dish.objects.filter(name__in=list(menu)):
            image = f'/static/images/dishes/{slug(dish.name)}.jpg'
            if dish.image != image and (STATIC / 'images/dishes' / f'{slug(dish.name)}.jpg').exists():
                dish.image = image
                dish.save(update_fields=['image'])
                photos += 1
        report['Món đổi tên'] = renamed
        report['Món nhận ảnh riêng'] = photos
        return report
