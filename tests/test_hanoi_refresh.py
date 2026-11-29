"""manage.py hanoi_refresh moves Saigon-era demo rows to Hà Nội streets and renames Saigon-style dishes; the image
credits page lists every dish photo."""
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Dish
from apps.chefs.models import Booking
from apps.commerce.models import OrderItem
from .base import BusinessCase


class HanoiRefreshTests(BusinessCase):
    def test_moves_saigon_rows_and_keeps_hanoi_rows(self):
        # the fixtures sit in Quận 1 (10.7769, 106.7009); move restaurant B to Hà Nội first: it must stay as it is
        self.r2.latitude, self.r2.longitude, self.r2.address, self.r2.district = Decimal('21.03'), Decimal('105.79'), '1 Duy Tân', 'Cầu Giấy'
        self.r2.save()
        order = self.new_order()
        call_command('hanoi_refresh', stdout=StringIO())
        self.r.refresh_from_db()
        self.r2.refresh_from_db()
        self.address.refresh_from_db()
        order.refresh_from_db()
        self.assertGreater(self.r.latitude, 20)
        # the street only: pages and the invoice PDF append the ward themselves (it used to appear twice)
        self.assertRegex(self.r.address, r'^\d+ ')
        self.assertNotIn(self.r.district, self.r.address)
        self.assertNotIn('Hà Nội', self.r.address)
        self.assertEqual(self.r2.address, '1 Duy Tân')
        self.assertGreater(self.address.latitude, 20)
        self.assertNotIn('Quận 1', self.address.district)
        self.assertEqual((order.latitude, order.address), (self.address.latitude, self.address.street))
        before = self.address.street
        call_command('hanoi_refresh', stdout=StringIO())  # idempotent
        self.address.refresh_from_db()
        self.assertEqual(self.address.street, before)

    def test_cleans_old_duplicated_ward_and_brand(self):
        from apps.core.models import Notification
        self.r2.address, self.r2.district = '12 Phố Duy Tân, Dịch Vọng, Hà Nội', 'Dịch Vọng'
        self.r2.latitude, self.r2.longitude = Decimal('21.03'), Decimal('105.79')
        self.r2.save()
        note = Notification.objects.create(user=self.customer, title='Chào mừng', body='Cảm ơn bạn đã lựa chọn FoodieHome')
        call_command('hanoi_refresh', stdout=StringIO())
        self.r2.refresh_from_db()
        note.refresh_from_db()
        self.assertEqual(self.r2.address, '12 Phố Duy Tân')
        self.assertEqual(note.body, 'Cảm ơn bạn đã lựa chọn DavidFood')

    def test_dry_run_writes_nothing(self):
        call_command('hanoi_refresh', '--dry-run', stdout=StringIO())
        self.address.refresh_from_db()
        self.assertLess(self.address.latitude, 16)

    def test_saigon_dish_names_are_renamed_with_order_snapshots(self):
        dish = Dish.objects.create(restaurant=self.r, category=self.dish.category, name='Cơm tấm sườn nướng', slug='com-tam-suon-nuong',
                                   description='x', price=50000, image='/static/images/rice.jpg', ingredients='gạo, heo')
        order = self.new_order()
        OrderItem.objects.create(order=order, dish=dish, name=dish.name, unit_price=dish.price, quantity=1)
        call_command('hanoi_refresh', stdout=StringIO())
        dish.refresh_from_db()
        self.assertEqual(dish.name, 'Cơm sườn nướng than hoa')
        self.assertEqual(dish.slug, 'com-suon-nuong-than-hoa')
        self.assertTrue(OrderItem.objects.filter(dish=dish, name='Cơm sườn nướng than hoa').exists())

    def test_bookings_follow_customer_address(self):
        booking, _ = self.quoted_booking()
        Booking.objects.filter(pk=booking.pk).update(address='120 Nguyễn Thị Minh Khai', district='Quận 1')
        call_command('hanoi_refresh', stdout=StringIO())
        booking.refresh_from_db()
        self.address.refresh_from_db()
        self.assertEqual(booking.address, self.address.street)


class ImageCreditsPageTests(BusinessCase):
    def test_credits_page_lists_licences(self):
        page = self.client.get(reverse('image_credits'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Wikimedia Commons')
        if page.context['rows']:
            self.assertContains(page, 'CC')
        self.assertContains(self.client.get('/'), reverse('image_credits'))
