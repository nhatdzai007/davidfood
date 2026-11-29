import uuid
from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone
from django.urls import reverse
from apps.commerce import services as svc
from apps.commerce.models import Cart, Order, VoucherUsage
from .base import BusinessCase


class CartCheckoutTests(BusinessCase):
    def test_add_cart_persisted(self):
        item = svc.add_to_cart(self.customer, self.dish.pk, 2)
        self.assertEqual(item.cart.user, self.customer)
        self.assertEqual(item.quantity, 2)

    def test_cart_options_price(self):
        item = svc.add_to_cart(self.customer, self.dish.pk, 2, [self.option.pk])
        self.assertEqual(item.total, Decimal(110000))

    def test_same_cart_item_merges(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1)
        svc.add_to_cart(self.customer, self.dish.pk, 2)
        self.assertEqual(self.customer.cart.items.count(), 1)
        self.assertEqual(self.customer.cart.items.first().quantity, 3)

    def test_distinct_options_separate_items(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1)
        svc.add_to_cart(self.customer, self.dish.pk, 1, [self.option.pk])
        self.assertEqual(self.customer.cart.items.count(), 2)

    def test_other_restaurant_requires_confirmation(self):
        svc.add_to_cart(self.customer, self.dish.pk)
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.other_dish.pk)
        self.assertEqual(self.customer.cart.items.first().dish, self.dish)

    def test_other_restaurant_replace(self):
        svc.add_to_cart(self.customer, self.dish.pk)
        svc.add_to_cart(self.customer, self.other_dish.pk, replace=True)
        self.assertEqual(self.customer.cart.items.count(), 1)
        self.assertEqual(self.customer.cart.items.first().dish, self.other_dish)

    def test_zero_quantity_rejected(self):
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk, 0)

    def test_negative_quantity_rejected(self):
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk, -1)

    def test_excess_quantity_rejected(self):
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk, 100)

    def test_sold_out_rejected(self):
        self.dish.stock = 0
        self.dish.save()
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk)

    def test_unavailable_dish_rejected(self):
        self.dish.available = False
        self.dish.save()
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk)

    def test_closed_restaurant_rejected(self):
        self.r.accepting_orders = False
        self.r.save()
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk)

    def test_unapproved_restaurant_rejected(self):
        self.r.approved = False
        self.r.save()
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk)

    def test_foreign_option_rejected(self):
        with self.assertRaises(ValidationError):
            svc.add_to_cart(self.customer, self.dish.pk, option_ids=[self.other_option.pk])

    def test_update_quantity(self):
        item = svc.add_to_cart(self.customer, self.dish.pk)
        svc.update_cart(self.customer, item.pk, 3)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

    def test_delete_cart_item(self):
        item = svc.add_to_cart(self.customer, self.dish.pk)
        svc.update_cart(self.customer, item.pk, 0)
        self.assertFalse(self.customer.cart.items.exists())

    def test_cart_subtotal(self):
        svc.add_to_cart(self.customer, self.dish.pk, 2)
        svc.add_to_cart(self.customer, self.vegan.pk)
        self.assertEqual(self.customer.cart.subtotal, 130000)

    def test_checkout_empty_rejected(self):
        Cart.objects.create(user=self.customer)
        with self.assertRaises(ValidationError):
            svc.checkout(self.customer, self.address.pk, 'cod')

    def test_checkout_creates_snapshots_and_clears_cart(self):
        order = self.new_order()
        self.assertEqual(order.items.first().name, 'Cơm gà')
        self.assertEqual(order.status, 'pending')
        self.assertEqual(order.total, order.subtotal + order.delivery_fee)
        self.assertFalse(self.customer.cart.items.exists())
        self.assertEqual(order.history.count(), 1)

    def test_checkout_deducts_stock(self):
        self.new_order()
        self.dish.refresh_from_db()
        self.assertEqual(self.dish.stock, 99)

    def test_checkout_reprices_server_side(self):
        svc.add_to_cart(self.customer, self.dish.pk)
        self.dish.price = 70000
        self.dish.save()
        order = svc.checkout(self.customer, self.address.pk, 'cod')
        self.assertEqual(order.subtotal, 70000)

    def test_old_order_snapshot_unchanged(self):
        order = self.new_order()
        self.dish.price = 99000
        self.dish.name = 'Tên mới'
        self.dish.save()
        item = order.items.first()
        self.assertEqual(item.unit_price, 50000)
        self.assertEqual(item.name, 'Cơm gà')

    def test_checkout_options_snapshot(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1, [self.option.pk])
        order = svc.checkout(self.customer, self.address.pk, 'cod')
        self.assertEqual(order.items.first().unit_price, 55000)
        self.assertEqual(order.items.first().options_snapshot[0]['name'], 'Thêm rau')

    def test_checkout_foreign_address_rejected(self):
        svc.add_to_cart(self.customer, self.dish.pk)
        from apps.accounts.models import Address
        with self.assertRaises(Address.DoesNotExist):
            svc.checkout(self.customer, self.address2.pk, 'cod')

    def test_checkout_idempotent_token(self):
        token = uuid.uuid4()
        order = self.new_order(token=token)
        again = svc.checkout(self.customer, self.address.pk, 'cod', token=token)
        self.assertEqual(order.pk, again.pk)
        self.assertEqual(Order.objects.count(), 1)

    def test_checkout_foreign_token_denied(self):
        token = uuid.uuid4()
        self.new_order(token=token)
        with self.assertRaises(PermissionDenied):
            svc.checkout(self.users['customer2'], self.address2.pk, 'cod', token=token)

    def test_checkout_stock_rechecked(self):
        svc.add_to_cart(self.customer, self.dish.pk, 2)
        self.dish.stock = 1
        self.dish.save()
        with self.assertRaises(ValidationError):
            svc.checkout(self.customer, self.address.pk, 'cod')
        self.assertEqual(Order.objects.count(), 0)
        self.assertTrue(self.customer.cart.items.exists())

    def test_checkout_unavailable_option_rechecked(self):
        svc.add_to_cart(self.customer, self.dish.pk, option_ids=[self.option.pk])
        self.option.available = False
        self.option.save()
        with self.assertRaises(ValidationError):
            svc.checkout(self.customer, self.address.pk, 'cod')

    def test_checkout_radius_enforced(self):
        self.address.latitude = '21.0285'
        self.address.longitude = '105.8542'
        self.address.save()
        with self.assertRaises(ValidationError):
            self.new_order()

    def test_unknown_payment_method_rejected(self):
        with self.assertRaises(ValidationError):
            self.new_order(method='real-card')


class VoucherPaymentTests(BusinessCase):
    def test_percentage_discount(self):
        order = self.new_order(voucher_code='TEST20')
        self.assertEqual(order.discount, 10000)
        self.assertTrue(VoucherUsage.objects.filter(order=order).exists())

    def test_fixed_discount_capped(self):
        self.voucher.kind, self.voucher.value = 'fixed', 100000
        self.voucher.save()
        self.assertEqual(self.new_order(voucher_code='TEST20').discount, 30000)

    def test_shipping_discount(self):
        self.voucher.kind = 'shipping'
        self.voucher.save()
        order = self.new_order(voucher_code='TEST20')
        self.assertEqual(order.discount, order.delivery_fee)

    def test_expired_voucher_rejected(self):
        self.voucher.ends_at = timezone.now() - timedelta(seconds=1)
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_future_voucher_rejected(self):
        self.voucher.starts_at = timezone.now() + timedelta(hours=1)
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_inactive_voucher_rejected(self):
        self.voucher.active = False
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_voucher_minimum_order(self):
        self.voucher.min_order = 100000
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_voucher_total_limit(self):
        self.voucher.usage_limit = 1
        self.voucher.save()
        self.new_order(voucher_code='TEST20')
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_voucher_per_customer_limit(self):
        self.voucher.per_user_limit = 1
        self.voucher.save()
        self.new_order(voucher_code='TEST20')
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_voucher_wrong_restaurant(self):
        self.voucher.restaurant = self.r2
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_new_customer_voucher(self):
        self.new_order()
        self.voucher.new_customer_only = True
        self.voucher.save()
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20')

    def test_unknown_voucher_rejected(self):
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='MISSING')

    def test_payment_success_saved(self):
        order = self.new_order(method='wallet')
        payment = svc.pay_demo(self.customer, order.pk, True)
        self.assertEqual(payment.status, 'success')
        self.assertEqual(payment.events.count(), 2)

    def test_payment_failure_saved_and_retry(self):
        order = self.new_order(method='wallet')
        self.assertEqual(svc.pay_demo(self.customer, order.pk, False).status, 'failed')
        self.assertEqual(svc.pay_demo(self.customer, order.pk, True).status, 'success')

    def test_success_payment_cannot_repeat(self):
        order = self.new_order(method='wallet')
        svc.pay_demo(self.customer, order.pk, True)
        with self.assertRaises(ValidationError):
            svc.pay_demo(self.customer, order.pk, True)

    def test_payment_foreign_user_denied(self):
        order = self.new_order(method='wallet')
        with self.assertRaises(PermissionDenied):
            svc.pay_demo(self.users['customer2'], order.pk, True)

    def test_cod_cannot_simulate_wallet(self):
        order = self.new_order()
        with self.assertRaises(ValidationError):
            svc.pay_demo(self.customer, order.pk, True)

    def test_unpaid_order_cannot_be_accepted(self):
        order = self.new_order(method='wallet')
        with self.assertRaises(ValidationError):
            svc.transition_order(self.users['restaurant'], order.pk, 'accepted')

    def test_cancel_paid_order_refunds_demo(self):
        order = self.new_order(method='wallet')
        svc.pay_demo(self.customer, order.pk, True)
        svc.transition_order(self.customer, order.pk, 'cancelled')
        order.refresh_from_db()
        self.assertEqual(order.payment.status, 'refunded')

    def test_haversine_identical_points_zero(self):
        self.assertAlmostEqual(svc.haversine(10, 106, 10, 106), 0)

    def test_haversine_known_distance(self):
        self.assertAlmostEqual(svc.haversine(0, 0, 0, 1), 111.195, places=2)

    def test_delivery_base_fee(self):
        self.assertEqual(svc.delivery_fee(2), 15000)

    def test_delivery_extra_distance(self):
        self.assertEqual(svc.delivery_fee(5), 21000)


class CheckoutQuoteTests(BusinessCase):
    """The checkout page shows the final amount (after voucher) and a VietQR for exactly that amount."""

    def setUp(self):
        super().setUp()
        svc.add_to_cart(self.customer, self.dish.pk, 2)  # 100.000đ, same spot as the restaurant -> base fee 15.000đ
        self.token = uuid.uuid4()

    def test_total_without_voucher(self):
        q = svc.checkout_quote(self.customer, self.address.pk)
        self.assertEqual((q['subtotal'], q['fee'], q['discount'], q['total']), (100000, 15000, 0, 115000))

    def test_voucher_lowers_total(self):
        q = svc.checkout_quote(self.customer, self.address.pk, 'test20')
        self.assertTrue(q['voucher']['ok'])
        self.assertEqual((q['discount'], q['total']), (20000, 95000))

    def test_unknown_voucher_keeps_total(self):
        q = svc.checkout_quote(self.customer, self.address.pk, 'NOPE')
        self.assertFalse(q['voucher']['ok'])
        self.assertIn('không tồn tại', q['voucher']['message'])
        self.assertEqual(q['total'], 115000)

    def test_qr_only_for_bank_transfer_with_address(self):
        self.assertIsNone(svc.checkout_quote(self.customer, self.address.pk, method='cod', token=self.token)['qr'])
        self.assertIsNone(svc.checkout_quote(self.customer, None, method='qr', token=self.token)['qr'])

    def test_qr_amount_and_memo_match_placed_order(self):
        q = svc.checkout_quote(self.customer, self.address.pk, 'TEST20', 'qr', self.token)
        self.assertEqual(q['qr']['amount'], 95000)
        self.assertIn('amount=95000', q['qr']['qr_url'])
        order = svc.checkout(self.customer, self.address.pk, 'qr', 'TEST20', token=self.token)
        self.assertEqual(order.code, q['qr']['memo'])
        self.assertEqual(order.total, q['qr']['amount'])
        self.assertEqual(svc.transfer_info(order)['qr_url'], q['qr']['qr_url'])

    def test_quote_endpoint(self):
        self.client.force_login(self.customer)
        self.client.get(reverse('checkout'))  # creates the session checkout token
        data = self.client.get(reverse('checkout_quote'), {'address': self.address.pk, 'voucher': 'TEST20', 'method': 'qr'}).json()
        self.assertEqual((data['total'], data['total_text'], data['discount_text']), (95000, '95.000đ', '20.000đ'))
        self.assertEqual(data['qr']['amount_text'], '95.000đ')
        self.assertEqual(data['qr']['memo'], svc.order_code_for(self.client.session['checkout_token']))

    def test_checkout_page_shows_total_and_qr(self):
        self.client.force_login(self.customer)
        page = self.client.post(reverse('checkout'), {'address': self.address.pk, 'voucher': 'TEST20', 'method': 'qr', 'token': 'bad'})
        self.assertContains(page, '95.000đ')
        self.assertContains(page, 'img.vietqr.io')


class PaymentOptionTests(BusinessCase):
    def test_checkout_offers_cash_and_bank_transfer_as_cards(self):
        from apps.commerce.forms import CheckoutForm
        form = CheckoutForm(self.customer)
        choices = dict(form.fields['method'].choices)
        self.assertEqual(choices['cod'], 'Tiền mặt khi nhận hàng')
        self.assertIn('VietQR', choices['qr'])
        self.client.force_login(self.customer)
        svc.add_to_cart(self.customer, self.dish.pk)
        page = self.client.get(reverse('checkout'))
        self.assertContains(page, 'type="radio" name="method" value="cod"')
        self.assertRegex(page.content.decode(), r'value="cod" class="payment-radio"[^>]*checked')

    def test_static_qr_fallback_and_bank_name(self):
        from django.test import override_settings
        with override_settings(PAYMENT_STATIC_QR='images/payment/vietqr-default.png', PAYMENT_BANK_NAME='MB Bank'):
            info = svc.vietqr(Decimal(95000), 'FHTEST')
        self.assertEqual(info['bank'], 'MB Bank')
        self.assertTrue(info['static_qr'].endswith('images/payment/vietqr-default.png'))
        self.assertEqual(svc.vietqr(Decimal(1), 'X')['static_qr'], '')  # test account has no static QR

    def test_demo_wallet_off_by_default(self):
        from django.test import override_settings
        with override_settings(PAYMENT_DEMO_WALLET=False):
            self.assertEqual(list(svc.payment_methods()), ['cod', 'qr'])
            svc.add_to_cart(self.customer, self.dish.pk)
            with self.assertRaises(ValidationError):
                svc.checkout(self.customer, self.address.pk, 'wallet')
            self.client.force_login(self.customer)
            self.assertNotContains(self.client.get(reverse('checkout')), 'value="wallet"')


class FloatingCartTests(BusinessCase):
    """One restaurant per cart, several dishes, pay once (ShopeeFood/GrabFood style)."""
    json = {'HTTP_ACCEPT': 'application/json'}

    def add(self, dish, **data):
        return self.client.post(reverse('add_cart', args=[dish.pk]), {'quantity': 1, **data}, **self.json)

    def test_adding_several_dishes_stays_on_page_and_reports_the_cart(self):
        self.client.force_login(self.customer)
        self.add(self.dish)
        out = self.add(self.vegan, quantity=2).json()
        self.assertTrue(out['ok'])
        self.assertEqual(out['dish'], 'Cơm rau')
        self.assertEqual(out['cart'], {'count': 3, 'subtotal_text': '110.000đ', 'restaurant': 'Nhà hàng A', 'restaurant_slug': 'nha-hang-a',
                                       'quantities': {str(self.dish.pk): 1, str(self.vegan.pk): 2}})

    def test_other_restaurant_asks_before_emptying_the_cart(self):
        self.client.force_login(self.customer)
        self.add(self.dish)
        conflict = self.add(self.other_dish)
        self.assertEqual(conflict.status_code, 400)
        self.assertEqual({k: conflict.json()[k] for k in ('need_replace', 'current_restaurant', 'current_items', 'new_restaurant', 'new_dish')},
                         {'need_replace': True, 'current_restaurant': 'Nhà hàng A', 'current_items': ['Cơm gà'],
                          'new_restaurant': 'Nhà hàng B', 'new_dish': 'Phở bò'})
        self.assertEqual(svc.cart_summary(self.customer)['restaurant'], 'Nhà hàng A')  # nothing changed yet
        out = self.add(self.other_dish, replace='yes').json()
        self.assertEqual((out['cart']['restaurant'], out['cart']['count']), ('Nhà hàng B', 1))

    def test_cart_bar_on_pages_but_not_on_cart_or_checkout(self):
        self.client.force_login(self.customer)
        empty = self.client.get(reverse('restaurant_detail', args=['nha-hang-a'])).content.decode()
        self.assertRegex(empty, r'class="cart-bar"[^>]*hidden')
        self.assertIn('data-add-cart data-dish="%d"' % self.dish.pk, empty)
        svc.add_to_cart(self.customer, self.dish.pk, 2)
        page = self.client.get(reverse('home')).content.decode()
        self.assertNotRegex(page, r'class="cart-bar"[^>]*hidden')
        self.assertIn('data-cart-bar="restaurant">Nhà hàng A<', page)
        self.assertIn('data-cart-bar="subtotal">100.000đ<', page)
        self.assertIn(reverse('restaurant_detail', args=['nha-hang-a']), page)
        for name in ('cart', 'checkout'):
            self.assertNotIn('class="cart-bar"', self.client.get(reverse(name)).content.decode())

    def test_partners_get_no_cart_bar(self):
        self.client.force_login(self.users['restaurant'])
        self.assertNotIn('class="cart-bar"', self.client.get(reverse('home')).content.decode())
