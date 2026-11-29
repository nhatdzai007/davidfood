from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.test import TransactionTestCase
from django.db import close_old_connections, connections
from django.core.exceptions import ValidationError
from apps.accounts.models import User
from apps.commerce.models import Order, DeliveryAssignment, VoucherUsage
from apps.commerce import services as orders
from apps.chefs import services as chefs
from apps.chefs.models import Booking
from .base import fixture


class ConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.data = fixture()

    def race(self, operations):
        barrier = Barrier(len(operations))
        def run(operation):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                operation()
                return 'success'
            except ValidationError:
                return 'rejected'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
            return list(pool.map(run, operations))

    def ready(self):
        d = self.data
        orders.add_to_cart(d['customer'], d['dish'].pk)
        order = orders.checkout(d['customer'], d['address'].pk, 'cod')
        for state in ['accepted', 'preparing', 'ready_for_pickup']:
            orders.transition_order(d['users']['restaurant'], order.pk, state)
        return order

    def test_two_shippers_only_one_claim(self):
        order = self.ready()
        users = self.data['users']
        result = self.race([lambda: orders.claim_delivery(User.objects.get(pk=users['shipper'].pk), order.pk),
                            lambda: orders.claim_delivery(User.objects.get(pk=users['shipper2'].pk), order.pk)])
        self.assertCountEqual(result, ['success', 'rejected'])
        self.assertEqual(DeliveryAssignment.objects.filter(order=order).count(), 1)

    def test_two_overlapping_booking_confirmations(self):
        d = self.data
        bookings = []
        for _ in range(2):
            booking = chefs.request_booking(d['customer'], d['package'].pk, d['start'], 4, 'Đường A', 'Quận 1', d['customer'].phone, 1000000)
            quote = chefs.send_quote(d['users']['chef'], booking.pk, 300000, 200000)
            bookings.append((booking.pk, quote.pk))
        def confirm(pair):
            return chefs.confirm_booking(User.objects.get(pk=d['customer'].pk), pair[0], pair[1])
        result = self.race([lambda: confirm(bookings[0]), lambda: confirm(bookings[1])])
        self.assertCountEqual(result, ['success', 'rejected'])
        self.assertEqual(Booking.objects.filter(status='confirmed').count(), 1)

    def test_last_voucher_use_atomic(self):
        d = self.data
        voucher = d['voucher']
        voucher.usage_limit = 1
        voucher.save()
        orders.add_to_cart(d['customer'], d['dish'].pk)
        orders.add_to_cart(d['users']['customer2'], d['other_dish'].pk)
        result = self.race([
            lambda: orders.checkout(User.objects.get(pk=d['customer'].pk), d['address'].pk, 'cod', voucher_code='TEST20'),
            lambda: orders.checkout(User.objects.get(pk=d['users']['customer2'].pk), d['address2'].pk, 'cod', voucher_code='TEST20'),
        ])
        self.assertCountEqual(result, ['success', 'rejected'])
        self.assertEqual(VoucherUsage.objects.filter(voucher=voucher).count(), 1)

    def test_last_stock_cannot_be_oversold(self):
        d = self.data
        d['dish'].stock = 1
        d['dish'].save()
        orders.add_to_cart(d['customer'], d['dish'].pk)
        orders.add_to_cart(d['users']['customer2'], d['dish'].pk)
        result = self.race([
            lambda: orders.checkout(User.objects.get(pk=d['customer'].pk), d['address'].pk, 'cod'),
            lambda: orders.checkout(User.objects.get(pk=d['users']['customer2'].pk), d['address2'].pk, 'cod'),
        ])
        self.assertCountEqual(result, ['success', 'rejected'])
        d['dish'].refresh_from_db()
        self.assertEqual(d['dish'].stock, 0)
        self.assertEqual(Order.objects.count(), 1)
