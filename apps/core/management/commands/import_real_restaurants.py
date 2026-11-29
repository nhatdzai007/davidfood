"""List real eateries around the default location (ĐH Greenwich Việt Nam – Hà Nội) from OpenStreetMap.

Names, addresses and coordinates are real OpenStreetMap data (© OpenStreetMap contributors, ODbL). These places are
*not* DavidFood partners: they are imported as listing-only (source='osm', accepting_orders=False) with no menu, no
prices and no guessed opening hours, and the site labels them "Quán thực tế · chưa hợp tác với DavidFood".
Food-delivery marketplaces (ShopeeFood, GrabFood…) are not scraped: their terms forbid automated collection.
"""
import re
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import Address, User
from apps.catalog import nearby
from apps.catalog.models import Restaurant
from apps.chefs.models import Booking, Chef
from apps.commerce.models import DeliveryProfile, Order

OWNER_EMAIL = 'doitac.osm@davidfood.local'
# cuisine tag -> label shown on the card
LABELS = {c: label for c, (label, *_rest) in nearby.CUISINES.items()}
KIND_LABEL = {'cafe': 'Cà phê', 'ice_cream': 'Kem & tráng miệng', 'fast_food': 'Ăn nhanh', 'restaurant': 'Món Việt', 'food_court': 'Khu ẩm thực'}
KIND_IMAGE = {'cafe': 'coffee', 'ice_cream': 'dessert', 'fast_food': 'burger', 'restaurant': 'rice', 'food_court': 'rice'}
CUISINE_IMAGE = {'pho': 'pho', 'noodle': 'noodles', 'hotpot': 'soup', 'barbecue': 'bbq', 'chicken': 'chicken', 'fried_chicken': 'chicken',
                 'burger': 'burger', 'pizza': 'pizza', 'korean': 'korean', 'japanese': 'sushi', 'sushi': 'sushi', 'ramen': 'noodles',
                 'seafood': 'seafood', 'vegetarian': 'vegan', 'coffee_shop': 'coffee', 'bubble_tea': 'drink', 'cake': 'cake',
                 'sandwich': 'bread', 'steak_house': 'bbq'}
OSM_PREFIX = {'node': 'n', 'way': 'w', 'relation': 'r'}


def slug_for(place):
    """Unique, stable slug within SlugField's 50 chars: '<name>-<n|w|r><osm id>' (node 1 and way 1 differ)."""
    osm_type, osm_id = place['id'].split('/')
    suffix = f"-{OSM_PREFIX.get(osm_type, 'n')}{osm_id}"
    name = slugify(place['name'].replace('đ', 'd').replace('Đ', 'D')) or 'quan'
    return name[:50 - len(suffix)].strip('-') + suffix


def area_of(district):
    """Map OSM's 'Phường Yên Hoà' / 'Quận Cầu Giấy' onto a service area name; fall back to the default district."""
    name = re.sub(r'^(phường|quận|huyện|thị xã|xã)\s+', '', (district or '').strip(), flags=re.I)
    name = name.replace('Hoà', 'Hòa').replace('hoà', 'hòa')
    for area in settings.SERVICE_AREAS:
        if nearby._plain(area) == nearby._plain(name):
            return area
    return settings.DEFAULT_LOCATION['district']


class Command(BaseCommand):
    help = 'Nhập quán ăn thực tế quanh ĐH Greenwich Hà Nội từ OpenStreetMap (chỉ hiển thị thông tin, không nhận đơn).'

    def add_arguments(self, parser):
        parser.add_argument('--radius', type=int, default=1500, help='Bán kính (m) quanh vị trí mặc định, mặc định 1500')
        parser.add_argument('--limit', type=int, default=40, help='Số quán tối đa được nhập, mặc định 40')
        parser.add_argument('--relocate-demo', action='store_true',
                            help='Chuyển dữ liệu mẫu (tài khoản @davidfood.local) đang ở TP.HCM ra khu vực Greenwich Hà Nội')
        parser.add_argument('--dry-run', action='store_true', help='Chỉ in danh sách, không ghi vào database')

    def handle(self, *args, **options):
        if options['relocate_demo'] and not options['dry_run']:
            with transaction.atomic():  # independent of OSM: works even when no map server is reachable
                self._relocate_demo()
        home = settings.DEFAULT_LOCATION
        self.stdout.write(f"Đang lấy quán thật quanh {home['name']} ({home['address']}), bán kính {options['radius']} m…")
        try:
            places = nearby.real_places(home['lat'], home['lng'], options['radius'])  # Overpass -> Photon -> snapshot
        except ConnectionError as error:
            raise CommandError(f'Không kết nối được OpenStreetMap và chưa có snapshot: {error}. '
                               'Chạy "python manage.py snapshot_real_places --retry-minutes 30" khi có mạng.')
        if places and places[0].get('from_snapshot'):
            self.stdout.write(f"(Máy chủ OSM không truy cập được – dùng snapshot lấy lúc {places[0]['from_snapshot']})")
        places = [p for p in places if p['kind'] in nearby.KINDS and p.get('address')][:options['limit']]
        self.stdout.write(f'Tìm thấy {len(places)} quán có địa chỉ.')
        if options['dry_run']:
            for p in places:
                self.stdout.write(f"  {p['distance']:>4} km  {p['name']}  –  {p['address']}")
            return
        with transaction.atomic():
            created = self._import(places)
        self.stdout.write(self.style.SUCCESS(f'Xong: thêm mới {created} quán, cập nhật {len(places) - created} quán '
                                             '(chỉ hiển thị, không nhận đơn). Nguồn: © OpenStreetMap contributors.'))

    def _owner(self):
        owner = User.objects.filter(email=OWNER_EMAIL).first()
        if owner:
            return owner
        phone = next(f'0999{n:06d}' for n in range(1000) if not User.objects.filter(phone=f'0999{n:06d}').exists())
        owner = User(email=OWNER_EMAIL, username=OWNER_EMAIL, full_name='Dữ liệu OpenStreetMap', phone=phone,
                     role='restaurant', approval='approved', email_verified=True)
        owner.set_unusable_password()
        owner.save()
        return owner

    def _import(self, places):
        owner, created_count = self._owner(), 0
        for place in places:
            cuisine = next((c for c in place['cuisines'] if c in CUISINE_IMAGE), None)
            label = place.get('cuisine_label') or LABELS.get(cuisine) or KIND_LABEL.get(place['kind'], 'Quán ăn')
            restaurant, created = Restaurant.objects.update_or_create(slug=slug_for(place), defaults={
                'owner': owner, 'name': place['name'][:120], 'source': 'osm', 'osm_url': place['osm_url'],
                'approved': True, 'accepting_orders': False,
                'description': (f"Quán ăn thực tế tại {place['address']}. Thông tin từ OpenStreetMap (© OpenStreetMap "
                                "contributors, ODbL). Quán chưa hợp tác với DavidFood nên không đặt món qua website."),
                'address': place['address'][:250], 'district': area_of(place.get('district')),
                'phone': (place.get('phone') or '')[:20],
                'image': f"/static/images/{CUISINE_IMAGE.get(cuisine) or KIND_IMAGE.get(place['kind'], 'rice')}.jpg",
                'cuisine': label[:80],
                'latitude': Decimal(str(round(place['lat'], 7))), 'longitude': Decimal(str(round(place['lng'], 7))),
                'service_radius': 0})
            created_count += created
            self.stdout.write(f"  {'+' if created else '~'} {restaurant.name} ({label}) – {restaurant.address}")
        return created_count

    def _relocate_demo(self):
        home = settings.DEFAULT_LOCATION
        lat, lng = Decimal(str(home['lat'])), Decimal(str(home['lng']))
        areas = settings.SERVICE_AREAS
        moved = 0
        for i, r in enumerate(Restaurant.objects.filter(owner__email__endswith='@davidfood.local', latitude__lt=15).order_by('pk')):
            r.latitude, r.longitude = lat + Decimal(i % 5 - 2) * Decimal('0.002'), lng + Decimal(i // 5 - 1) * Decimal('0.002')
            r.district = areas[i % 5]
            r.address = f"{12 + i * 7} {['Duy Tân', 'Dương Đình Nghệ', 'Trần Thái Tông', 'Trung Kính'][i % 4]}, Cầu Giấy, Hà Nội"
            r.save(update_fields=['latitude', 'longitude', 'district', 'address'])
            moved += 1
        street = home['address']
        n_addr = Address.objects.filter(user__email__endswith='@davidfood.local', latitude__lt=15).update(
            latitude=lat, longitude=lng, district=home['district'], street=street)
        n_order = Order.objects.filter(code__startswith='FHDEMO', latitude__lt=15).update(
            latitude=lat, longitude=lng, district=home['district'], address=street)
        n_book = Booking.objects.filter(code__startswith='DBDEMO').exclude(district__in=areas).update(district=home['district'], address=street)
        n_ship = DeliveryProfile.objects.filter(user__email__endswith='@davidfood.local').update(district=home['district'])
        n_chef = Chef.objects.filter(user__email__endswith='@davidfood.local').update(districts=','.join(areas))
        self.stdout.write(f'Đã chuyển dữ liệu mẫu ra Hà Nội: {moved} nhà hàng, {n_addr} địa chỉ khách, {n_order} đơn, '
                          f'{n_book} lịch đầu bếp, {n_ship} shipper, {n_chef} đầu bếp.')
