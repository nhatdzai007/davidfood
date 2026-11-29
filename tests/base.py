from datetime import timedelta, time, datetime
from django.test import TestCase
from django.utils import timezone
from apps.accounts.models import User, Address, Preference
from apps.catalog.models import Category, Restaurant, OpeningHour, Dish, DishOption
from apps.commerce.models import Voucher, DeliveryProfile
from apps.chefs.models import Chef, ServicePackage, Availability


def fixture():
    users = {}
    for i, role in enumerate(['customer', 'restaurant', 'chef', 'shipper', 'admin', 'customer', 'restaurant', 'shipper', 'chef']):
        user = User.objects.create_user(username=f'user{i}', email=f'u{i}@example.com', password='Secret@12345',
            full_name=f'Người dùng {i}', phone=f'09123456{i:02}', role=role, approval='approved')
        users[role if role not in users else role + '2'] = user
        Preference.objects.create(user=user)
    customer = users['customer']
    # The test world sits around one point; coordinates are explicit so it doesn't depend on the site's default location.
    address = Address.objects.create(user=customer, recipient='Khách hàng', phone=customer.phone, street='123 Đường demo', district='Quận 1',
                                     latitude='10.7769', longitude='106.7009', is_default=True)
    address2 = Address.objects.create(user=users['customer2'], recipient='Khách khác', phone=users['customer2'].phone, street='Địa chỉ khác',
                                      district='Quận 1', latitude='10.7769', longitude='106.7009')
    category = Category.objects.create(name='Cơm', slug='com', emoji='🍚')
    vegan_category = Category.objects.create(name='Đồ chay', slug='do-chay', emoji='🥬')
    r = Restaurant.objects.create(owner=users['restaurant'], name='Nhà hàng A', slug='nha-hang-a', description='Bếp ngon', address='Đường A', district='Quận 1',
        phone='0900000000', image='/static/images/rice.jpg', latitude='10.7769', longitude='106.7009', approved=True)
    r2 = Restaurant.objects.create(owner=users['restaurant2'], name='Nhà hàng B', slug='nha-hang-b', description='Bếp B', address='Đường B', district='Quận 3',
        phone='0900000001', image='/static/images/pho.jpg', latitude='10.7769', longitude='106.7009', approved=True)
    for restaurant in [r, r2]:
        for weekday in range(7):
            OpeningHour.objects.create(restaurant=restaurant, weekday=weekday, opens=time(0), closes=time(23, 59, 59))
    dish = Dish.objects.create(restaurant=r, category=category, name='Cơm gà', slug='com-ga', price=50000, description='Món ngon', image='/static/images/chicken.jpg',
        ingredients='gà, gạo, nước tương', allergens='đậu nành', ingredients_complete=True, calories=450)
    vegan = Dish.objects.create(restaurant=r, category=vegan_category, name='Cơm rau', slug='com-rau', price=30000, description='Món chay', image='/static/images/vegan.jpg',
        ingredients='gạo, rau', ingredients_complete=True, vegetarian=True, taste='Thanh đạm', calories=220)
    expensive = Dish.objects.create(restaurant=r, category=category, name='Cơm đặc biệt', slug='com-dac-biet', price=200000, description='Món đặc biệt', image='/static/images/rice.jpg', ingredients='gạo, bò', ingredients_complete=True)
    unknown = Dish.objects.create(restaurant=r, category=category, name='Món chưa khai báo', slug='mon-chua-khai-bao', price=20000, description='Thiếu thành phần', image='/static/images/rice.jpg')
    other_dish = Dish.objects.create(restaurant=r2, category=category, name='Phở bò', slug='pho-bo', price=60000, description='Phở', image='/static/images/pho.jpg', ingredients='bò, bánh phở', ingredients_complete=True)
    option = DishOption.objects.create(dish=dish, name='Thêm rau', price=5000)
    other_option = DishOption.objects.create(dish=vegan, name='Thêm nấm', price=7000)
    now = timezone.now()
    voucher = Voucher.objects.create(code='TEST20', name='Giảm 20%', kind='percent', value=20, max_discount=30000,
        min_order=40000, starts_at=now-timedelta(days=1), ends_at=now+timedelta(days=1), usage_limit=5, per_user_limit=2)
    chef = Chef.objects.create(user=users['chef'], name='Đầu bếp A', slug='dau-bep-a', image='/static/images/chef.jpg', bio='Kinh nghiệm', specialty='Món Việt',
        districts='Quận 1,Quận 3', base_price=300000, approved=True)
    chef2 = Chef.objects.create(user=users['chef2'], name='Đầu bếp B', slug='dau-bep-b', image='/static/images/chef2.jpg', bio='Kinh nghiệm', specialty='Healthy',
        districts='Quận 1', base_price=400000, approved=True)
    for c in [chef, chef2]:
        for day in range(7):
            Availability.objects.create(chef=c, weekday=day, starts=time(6), ends=time(23))
    package = ServicePackage.objects.create(chef=chef, name='Bữa cơm gia đình', description='Bữa ngon', min_people=2, max_people=5, duration_hours=2, price=300000)
    package2 = ServicePackage.objects.create(chef=chef2, name='Healthy', description='Bữa ngon', min_people=1, max_people=5, duration_hours=2, price=400000)
    for role in ('shipper', 'shipper2'):
        DeliveryProfile.objects.create(user=users[role], district='Quận 1')
    start = timezone.make_aware(datetime.combine(timezone.localdate()+timedelta(days=2), time(10)))
    return locals()


class BusinessCase(TestCase):
    def setUp(self):
        for key, value in fixture().items():
            setattr(self, key, value)

    def new_order(self, method='cod', **kwargs):
        from apps.commerce.services import add_to_cart, checkout
        add_to_cart(self.customer, self.dish.pk, 1)
        return checkout(self.customer, self.address.pk, method, **kwargs)

    def ready_order(self):
        from apps.commerce.services import transition_order
        order = self.new_order()
        for status in ['accepted', 'preparing', 'ready_for_pickup']:
            transition_order(self.users['restaurant'], order.pk, status)
        order.refresh_from_db()
        return order

    def completed_order(self):
        from apps.commerce.services import transition_order, claim_delivery
        order = self.ready_order()
        claim_delivery(self.users['shipper'], order.pk)
        for status in ['picked_up', 'delivering', 'delivered']:
            transition_order(self.users['shipper'], order.pk, status)
        transition_order(self.customer, order.pk, 'completed')
        order.refresh_from_db()
        return order

    def new_booking(self, **kwargs):
        from apps.chefs.services import request_booking
        values = dict(starts_at=self.start, people=4, address='Đường A', district='Quận 1', phone=self.customer.phone, budget=1000000)
        values.update(kwargs)
        return request_booking(self.customer, self.package.pk, **values)

    def quoted_booking(self, **kwargs):
        from apps.chefs.services import send_quote
        booking = self.new_booking(**kwargs)
        quote = send_quote(self.users['chef'], booking.pk, 300000, 200000, 20000)
        booking.refresh_from_db()
        return booking, quote
