from datetime import timedelta, time
from decimal import Decimal
import random
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import User, Address, Preference, PartnerApplication
from apps.catalog.models import Category, Restaurant, OpeningHour, Dish, DishOption
from apps.commerce.models import Order, OrderItem, OrderHistory, Payment, PaymentEvent, Voucher, DeliveryProfile, DeliveryAssignment
from apps.chefs.models import Chef, Availability, ServicePackage, Booking, Quote, BookingHistory, DayOff
from apps.core.models import Review, Complaint, Notification, Banner, SystemSetting
from apps.core.demo_data import CATEGORIES, RESTAURANTS, MENUS, CHEF_NAMES, slug
from apps.commerce.services import haversine, delivery_fee
from apps.core.management.commands.hanoi_refresh import STREETS, point as street_point


HOME = settings.DEFAULT_LOCATION  # ĐH Greenwich Việt Nam – cơ sở Hà Nội


def voucher_name(code, kind, percent):
    if kind == 'shipping':
        return 'Miễn phí giao demo'
    if kind == 'fixed':
        return 'Gia đình sum vầy · giảm 50.000đ'
    if code == 'NEWUSER':
        return f'Chào bạn mới · giảm {percent}%'
    return f'Bữa ngon, giá xinh · giảm {percent}%'


class Command(BaseCommand):
    help = 'Nạp dữ liệu demo tiếng Việt có thể chạy lại, chỉ dùng trong development.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Chỉ reset database hoàn toàn là dữ liệu demo chưa có giao dịch phát sinh.')

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError('Nạp dữ liệu demo yêu cầu DEBUG=True và DEMO_MODE=True.')
        if options['reset']:
            if User.objects.exclude(email__endswith='@davidfood.local').exists() or Order.objects.exclude(code__startswith='FHDEMO').exists() or Booking.objects.exclude(code__startswith='DBDEMO').exists():
                raise CommandError('Từ chối reset: có người dùng hoặc giao dịch ngoài dữ liệu seed. Dùng database trống khác.')
            # No destructive cross-table delete: resetting means refresh seeded catalog only.
            self.stdout.write('Reset an toàn: làm mới danh mục demo; bảo toàn tài khoản, mật khẩu và lịch sử.')
        random.seed(42)
        now = timezone.now()
        demo_hash = make_password('Demo@123456')

        def user(email, name, role, index):
            obj, created = User.objects.get_or_create(email=email, defaults={'username': email, 'full_name': name,
                'phone': f'09{index:08d}', 'role': role, 'approval': 'approved', 'password': demo_hash,
                'is_staff': role == 'admin', 'is_superuser': role == 'admin'})
            if obj.role != role:
                raise CommandError(f'Tài khoản {email} đã tồn tại với vai trò khác; dừng để bảo toàn dữ liệu.')
            Preference.objects.get_or_create(user=obj)
            if role == 'customer':
                street, district, lat, lng = street_point(index)
                Address.objects.get_or_create(user=obj, label='Nhà riêng', defaults={'recipient': name, 'phone': obj.phone,
                    'street': f'Số {5 + (index * 13) % 180} {street}', 'district': district, 'is_default': True,
                    'latitude': lat, 'longitude': lng})
            return obj

        user('admin@davidfood.local', 'Quản trị DavidFood', 'admin', 1)
        customers = [user('customer@davidfood.local' if i == 0 else f'khach{i:02}@davidfood.local',
            ['Nguyễn Ngọc Anh', 'Trần Minh Đức', 'Lê Thảo Linh', 'Phạm Thanh Tâm', 'Võ Gia Bảo'][i % 5] + ('' if i < 5 else f' {i + 1}'), 'customer', 100 + i) for i in range(50)]
        categories = {}
        for name, slug_name, emoji in CATEGORIES:
            categories[name], _ = Category.objects.update_or_create(slug=slug_name, defaults={'name': name, 'emoji': emoji, 'description': f'Khám phá {name.lower()} ngon mỗi ngày.'})
        settings_values = [('delivery_base', '15000', 'Phí giao cơ bản (đ)'), ('delivery_free_km', '3', 'Khoảng cách trong phí cơ bản (km)'),
            ('delivery_per_km', '3000', 'Phụ thu mỗi km (đ)'), ('booking_lead_hours', '2', 'Đặt đầu bếp trước tối thiểu (giờ)'),
            ('shipper_max_active', '5', 'Số đơn một người giao hàng giữ cùng lúc')]
        from apps.intelligence.services import WEIGHTS
        settings_values += [('weight_' + k, str(v), 'Trọng số gợi ý ' + k) for k, v in WEIGHTS.items()]
        for key, value, description in settings_values:
            SystemSetting.objects.get_or_create(key=key, defaults={'value': value, 'description': description})
        restaurants, all_dishes = [], []
        for i, (name, district, cuisine) in enumerate(RESTAURANTS):
            owner = user('restaurant@davidfood.local' if i == 0 else f'nhahang{i:02}@davidfood.local', 'Chủ ' + name, 'restaurant', 200 + i)
            restaurant, created = Restaurant.objects.get_or_create(slug=slug(name), defaults={'owner': owner, 'name': name,
                'description': f'{name} mang đến bữa ăn tươi ngon, chỉn chu và đậm vị. Nguyên liệu được chọn mỗi ngày; phục vụ tại {district}.',
                'district': STREETS[i][1], 'address': f'{12 + i * 7} {STREETS[i][0]}, {STREETS[i][1]}, Hà Nội',
                'phone': owner.phone, 'image': '/static/images/restaurant.jpg', 'cuisine': cuisine, 'approved': True,
                # real streets around ĐH Greenwich Hà Nội (Cầu Giấy)
                'latitude': Decimal(str(STREETS[i][2])), 'longitude': Decimal(str(STREETS[i][3]))})
            restaurants.append(restaurant)
            for day in range(7):
                OpeningHour.objects.get_or_create(restaurant=restaurant, weekday=day, defaults={'opens': time(0), 'closes': time(23, 59, 59)})
            for j, (dish_name, price, image, ingredients) in enumerate(MENUS[i]):
                # one photo per dish (scripts/fetch_dish_images.py); the group photo only when it has not been fetched
                photo = f'/static/images/dishes/{slug(dish_name)}.jpg'
                if not (settings.BASE_DIR / 'static' / photo.removeprefix('/static/')).exists():
                    photo = f'/static/images/{image}.jpg'
                vegetarian = i == 13 or dish_name in ['Cơm đậu hũ sốt nấm', 'Salad quinoa rau củ', 'Bowl đậu hũ nấm', 'Súp bí đỏ kem dừa', 'Lẩu nấm chay', 'Mì cay nấm chay', 'Nước ép cam cà rốt', 'Pizza nấm rau củ', 'Maki bơ dưa leo']
                category = categories[cuisine]
                if image in ('drink', 'coffee'):
                    category = categories['Đồ uống']
                elif image in ('dessert', 'cake'):
                    category = categories['Tráng miệng']
                allergens = ', '.join(x for x in ['tôm', 'cua', 'cá', 'trứng', 'sữa', 'đậu nành', 'bột mì', 'đậu phộng', 'hạt điều'] if x in ingredients)
                dish, created = Dish.objects.get_or_create(slug=slug(dish_name), defaults={'restaurant': restaurant, 'category': category,
                    'name': dish_name, 'description': f'{dish_name} được chế biến từ {ingredients}. Một lựa chọn thơm ngon từ {name}, chuẩn bị khi nhận đơn.',
                    'price': price, 'original_price': price + 10000 if j % 3 == 0 else None, 'image': photo,
                    'ingredients': ingredients, 'allergens': allergens, 'ingredients_complete': True, 'vegetarian': vegetarian,
                    'calories': 160 + (i * 29 + j * 35) % 600, 'taste': 'Cay' if 'cay' in dish_name.lower() else 'Thanh đạm' if vegetarian else 'Đậm đà',
                    'prep_minutes': 15 + j % 4 * 5, 'stock': 200, 'meal': 'sáng,trưa,tối'})
                if options['reset']:
                    Dish.objects.filter(pk=dish.pk).update(price=price, image=photo)
                all_dishes.append(dish)
                if image in ('rice', 'pho', 'noodles', 'chicken'):
                    DishOption.objects.get_or_create(dish=dish, name='Phần lớn', defaults={'price': 10000})
                    DishOption.objects.get_or_create(dish=dish, name='Thêm rau', defaults={'price': 5000})
        shippers = []
        for i in range(10):
            shipper = user('shipper@davidfood.local' if i == 0 else f'shipper{i:02}@davidfood.local', f'Người giao hàng {i + 1}', 'shipper', 300 + i)
            DeliveryProfile.objects.get_or_create(user=shipper, defaults={'district': HOME['district']})
            shippers.append(shipper)
        chefs = []
        for i, name in enumerate(CHEF_NAMES):
            chef_user = user('chef@davidfood.local' if i == 0 else f'chef{i:02}@davidfood.local', name, 'chef', 400 + i)
            specialty = ['Món Việt · Tiệc gia đình', 'Món Âu · Tiệc sinh nhật', 'Cỗ chay · Đền chùa · Ăn chay'][i % 3]
            vegetarian_type = ['capable', '', 'pure'][i % 3]
            chef, _ = Chef.objects.get_or_create(user=chef_user, defaults={'name': name, 'slug': slug(name), 'vegetarian_type': vegetarian_type,
                'image': '/static/images/chef.jpg' if i % 2 == 0 else '/static/images/chef2.jpg',
                'bio': f'Với {5 + i % 10} năm kinh nghiệm, {name} chăm chút từng món ăn để bữa cơm trở thành khoảnh khắc sum vầy. Chuyên {specialty.lower()}.',
                'specialty': specialty, 'years': 5 + i % 10, 'districts': ','.join(settings.SERVICE_AREAS), 'base_price': 300000 + i % 4 * 50000, 'approved': True})
            if vegetarian_type and not chef.vegetarian_type:
                Chef.objects.filter(pk=chef.pk).update(vegetarian_type=vegetarian_type)
            chefs.append(chef)
            for day in range(7):
                Availability.objects.get_or_create(chef=chef, weekday=day, defaults={'starts': time(6), 'ends': time(23)})
            for name, minimum, maximum, price, hours in [('Bữa cơm gia đình', 2, 5, 300000, 2), ('Tiệc gia đình', 6, 12, 700000, 3), ('Bữa ăn Healthy', 1, 5, 400000, 2)]:
                ServicePackage.objects.get_or_create(chef=chef, name=name, defaults={'min_people': minimum, 'max_people': maximum,
                    'price': price, 'duration_hours': hours, 'description': 'Thực đơn thiết kế theo khẩu vị, phục vụ tận nhà. Nguyên liệu báo riêng.'})
            chef.signature_dishes.set(all_dishes[i * 3:i * 3 + 3])
            DayOff.objects.get_or_create(chef=chef, date=timezone.localdate() + timedelta(days=20 + i), defaults={'note': 'Ngày nghỉ demo'})
        voucher_codes = ['FOODIE20', 'FREESHIP', 'NEWUSER', 'FAMILY50', 'BEPVUI', 'ANNGON10', 'TRUA15', 'TOI20', 'CHAY10', 'HEALTHY15', 'WEEKEND', 'SUMVAY', 'MONVIET', 'BANMOI', 'FOODIE30']
        for i, code in enumerate(voucher_codes):
            kind = 'shipping' if code == 'FREESHIP' else 'fixed' if code == 'FAMILY50' else 'percent'
            percent = int(''.join(c for c in code if c.isdigit()) or 20)   # the number in the code is the discount (ANNGON10 = 10%)
            Voucher.objects.get_or_create(code=code, defaults={'name': voucher_name(code, kind, percent),
                'description': 'Áp dụng khi đơn đủ điều kiện. Một mã cho một đơn đặt món.', 'kind': kind,
                'value': 50000 if kind == 'fixed' else percent, 'max_discount': 50000, 'min_order': 200000 if kind == 'fixed' else 50000,
                'starts_at': now - timedelta(days=5), 'ends_at': now + timedelta(days=90), 'usage_limit': 500, 'per_user_limit': 3, 'new_customer_only': i == 2})
        order_paths = [['pending'], ['pending', 'accepted'], ['pending', 'accepted', 'preparing'],
            ['pending', 'accepted', 'preparing', 'ready_for_pickup'], ['pending', 'accepted', 'preparing', 'ready_for_pickup', 'picked_up', 'delivering'],
            ['pending', 'accepted', 'preparing', 'ready_for_pickup', 'picked_up', 'delivering', 'delivered', 'completed'], ['pending', 'cancelled']]
        complete_orders = []
        for i in range(200):
            restaurant = restaurants[i % 15]
            customer = customers[0] if i % 4 == 0 else customers[i % 50]
            dish = all_dishes[(i % 15) * 9 + i % 9]
            qty = 1 + i % 3
            path = order_paths[5] if i < 90 else order_paths[i % len(order_paths)]
            subtotal = dish.price * qty
            home = customer.addresses.first()
            fee = delivery_fee(haversine(restaurant.latitude, restaurant.longitude, home.latitude, home.longitude))
            code = f'FHDEMO{i + 1:05d}'
            # The demo shipper keeps the delivery history; orders still on the road are spread over the other
            # shippers so no one holds more than the active-delivery limit (shipper_max_active).
            courier = None if len(path) < 6 else shippers[0] if path[-1] == 'completed' else shippers[1 + i % (len(shippers) - 1)]
            order, created = Order.objects.get_or_create(code=code, defaults={'customer': customer, 'restaurant': restaurant,
                'recipient': customer.full_name, 'phone': customer.phone, 'address': home.street, 'district': home.district,
                'latitude': home.latitude, 'longitude': home.longitude, 'subtotal': subtotal, 'delivery_fee': fee, 'total': subtotal + fee,
                'status': path[-1], 'shipper': courier})
            if created:
                created_at = now - timedelta(days=i % 30, hours=i % 8)
                Order.objects.filter(pk=order.pk).update(created_at=created_at)
                OrderItem.objects.create(order=order, dish=dish, name=dish.name, unit_price=dish.price, quantity=qty)
                payment = Payment.objects.create(order=order, method='cod', amount=order.total, status='success' if order.status == 'completed' else 'pending')
                PaymentEvent.objects.create(payment=payment, status=payment.status, actor=customer)
                for step, status in enumerate(path):
                    actor = customer if status in ('pending', 'cancelled', 'completed') else courier if status in ('picked_up', 'delivering', 'delivered') else restaurant.owner
                    history = OrderHistory.objects.create(order=order, status=status, actor=actor)
                    OrderHistory.objects.filter(pk=history.pk).update(created_at=created_at + timedelta(minutes=step * 5))
                if order.shipper:
                    DeliveryAssignment.objects.create(order=order, shipper=order.shipper, income=fee, delivered_at=created_at + timedelta(minutes=35) if order.status == 'completed' else None)
            if order.status == 'completed':
                complete_orders.append(order)
        complete_bookings = []
        for i in range(80):
            chef = chefs[i % 15]
            package = chef.packages.first()
            customer = customers[0] if i % 3 == 0 else customers[i % 50]
            start = timezone.make_aware(__import__('datetime').datetime.combine(timezone.localdate() + timedelta(days=(i // 15 + 1) if i >= 40 else -(i // 15 + 1)), time(10)))
            status = 'completed' if i < 40 else ['requested', 'quoted', 'confirmed', 'cancelled'][i % 4]
            booking, created = Booking.objects.get_or_create(code=f'DBDEMO{i + 1:05d}', defaults={'customer': customer, 'chef': chef,
                'package': package, 'package_name': package.name, 'starts_at': start, 'ends_at': start + timedelta(hours=2), 'people': 4,
                'address': customer.addresses.first().street, 'district': customer.addresses.first().district, 'phone': customer.phone, 'budget': 1000000, 'status': status, 'total': 600000 if status != 'requested' else 0,
                'requirements': 'Một bữa cơm gia đình ấm cúng, 3 món và canh.'})
            if created:
                path = ['requested']
                if status != 'requested':
                    quote = Quote.objects.create(booking=booking, version=1, labor=package.price, ingredients=300000, travel=0, surcharge=0, discount=0, total=package.price + 300000, note='Thực đơn: cơm, món mặn, rau, canh. Nguyên liệu tươi mỗi ngày.')
                    booking.current_quote = quote
                    booking.total = quote.total
                    booking.save(update_fields=['current_quote', 'total'])
                    path += ['quoted']
                if status == 'completed':
                    path += ['confirmed', 'in_progress', 'awaiting_completion', 'completed']
                elif status in ('confirmed', 'cancelled'):
                    path += [status]
                for step, state in enumerate(path):
                    history = BookingHistory.objects.create(booking=booking, status=state, actor=chef.user if state in ('quoted', 'in_progress', 'awaiting_completion') else customer)
                    BookingHistory.objects.filter(pk=history.pk).update(created_at=start - timedelta(days=1) + timedelta(minutes=step * 10))
            if booking.status == 'completed':
                complete_bookings.append(booking)
        for i, order in enumerate(complete_orders[:75]):
            Review.objects.get_or_create(order=order, defaults={'user': order.customer, 'stars': 4 + i % 2,
                'content': ['Món ăn thơm ngon, đóng gói cẩn thận. Sẽ đặt lại!', 'Phần ăn vừa đủ, giao đúng địa chỉ. Cả nhà rất thích.', 'Nguyên liệu tươi, món ăn nóng và hợp khẩu vị.'][i % 3]})
        for i, booking in enumerate(complete_bookings[:25]):
            Review.objects.get_or_create(booking=booking, defaults={'user': booking.customer, 'stars': 4 + i % 2, 'content': 'Đầu bếp tận tâm, thực đơn hợp khẩu vị gia đình. Bếp được dọn gọn sau khi nấu.'})
        for i in range(20):
            order = complete_orders[i]
            Complaint.objects.get_or_create(order=order, user=order.customer, kind='late', defaults={'content': 'Đơn giao chậm hơn dự kiến, mong được giải thích thêm.', 'status': 'resolved' if i < 10 else 'new',
                'response': 'Cảm ơn bạn đã phản hồi. Chúng tôi đã ghi nhận để cải thiện thời gian phục vụ.' if i < 10 else ''})
        for i in range(100):
            recipient = customers[i % 50]
            Notification.objects.get_or_create(user=recipient, title=f'Bữa ngon demo #{i + 1} đã sẵn sàng', defaults={'body': 'Cảm ơn bạn đã lựa chọn DavidFood.', 'link': '/don-hang-cua-toi/', 'read': i % 3 == 0})
        for i in range(6):
            Banner.objects.get_or_create(title=['Hôm nay ăn gì?', 'Bữa ngon, giá xinh', 'Đầu bếp đến tận nhà', 'Ăn xanh mỗi ngày', 'Gia đình sum vầy', 'Thử một món mới'][i], defaults={'subtitle': 'Ăn ngon mỗi ngày cùng DavidFood.',
                'image': '/static/images/' + ['hero', 'burger', 'chef', 'salad', 'rice', 'sushi'][i] + '.jpg', 'link': ['/mon-an/', '/khuyen-mai/', '/dau-bep/', '/mon-an/?vegetarian=1', '/dau-bep/', '/mon-an/'][i], 'position': i})
        pending = user('pending@davidfood.local', 'Đối tác chờ duyệt', 'restaurant', 999)
        if not PartnerApplication.objects.filter(user=pending).exists():
            pending.approval = 'pending'
            pending.save(update_fields=['approval'])
            PartnerApplication.objects.create(user=pending, introduction='Nhà hàng mới đăng ký, chờ quản trị viên xét duyệt.')
        counts = {'Danh mục': Category.objects.count(), 'Nhà hàng': Restaurant.objects.count(), 'Món ăn': Dish.objects.count(),
            'Khách hàng': User.objects.filter(role='customer').count(), 'Đầu bếp': Chef.objects.count(), 'Gói': ServicePackage.objects.count(),
            'Shipper': DeliveryProfile.objects.count(), 'Đơn': Order.objects.count(), 'Booking': Booking.objects.count(),
            'Đánh giá': Review.objects.count(), 'Voucher': Voucher.objects.count(), 'Thông báo': Notification.objects.count(), 'Khiếu nại': Complaint.objects.count()}
        for label, count in counts.items():
            self.stdout.write(f'{label}: {count}')
        self.stdout.write(self.style.SUCCESS('Nạp dữ liệu thành công. Mật khẩu demo: Demo@123456. Chạy lại không tạo bản ghi trùng.'))
