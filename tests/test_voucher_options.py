"""Vouchers like food apps show them: what each code gives (percent and money), how much it takes off this order,
and which codes the customer currently holds."""
from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from apps.commerce.models import Voucher, VoucherUsage
from apps.commerce.services import add_to_cart, voucher_options
from .base import BusinessCase


class VoucherOptionTests(BusinessCase):
    def setUp(self):
        super().setUp()
        now = timezone.now()
        common = dict(starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=5), usage_limit=10, per_user_limit=2)
        self.fixed = Voucher.objects.create(code='FIX15', name='Giảm thẳng', kind='fixed', value=15000, min_order=100000, **common)
        self.ship = Voucher.objects.create(code='SHIP0', name='Miễn phí giao', kind='shipping', value=0, max_discount=50000, **common)
        self.newbie = Voucher.objects.create(code='MOI', name='Khách mới', kind='percent', value=50, max_discount=40000, new_customer_only=True, **common)
        self.other = Voucher.objects.create(code='QUANB', name='Riêng quán B', kind='fixed', value=5000, restaurant=self.r2, **common)
        add_to_cart(self.customer, self.dish.pk, 1)   # 50.000đ at restaurant A

    def options(self, subtotal=Decimal(50000), fee=Decimal(15000), fee_known=True):
        return {o['code']: o for o in voucher_options(self.customer, subtotal, fee, self.r, fee_known)}

    def test_headline_and_terms(self):
        self.assertEqual(self.voucher.headline, 'Giảm 20%')
        self.assertIn('Tối đa 30.000đ', self.voucher.terms)
        self.assertIn('Đơn từ 40.000đ', self.voucher.terms)
        self.assertEqual(self.fixed.headline, 'Giảm 15.000đ')
        self.assertNotIn('Tối đa', self.fixed.terms)
        self.assertEqual(self.ship.headline, 'Miễn phí giao')

    def test_grouped_amounts_and_best_per_group(self):
        options = voucher_options(self.customer, Decimal(50000), Decimal(15000), self.r)
        groups = [o['group'] for o in options]
        self.assertEqual(groups, sorted(groups, key=['platform', 'shop', 'ship'].index))   # DavidFood, shop, free delivery
        by_code = {o['code']: o for o in options}
        self.assertEqual(by_code['MOI']['group'], 'platform')
        self.assertTrue(by_code['MOI']['best'])                       # 50% of 50.000 = 25.000, best DavidFood code
        self.assertEqual(by_code['TEST20']['amount'], Decimal(10000))
        self.assertEqual(by_code['SHIP0']['group'], 'ship')
        self.assertTrue(by_code['SHIP0']['best'])
        self.assertEqual(by_code['SHIP0']['amount'], Decimal(15000))   # the delivery fee

    def test_reasons_when_not_usable_yet(self):
        options = self.options(fee_known=False)
        self.assertFalse(options['FIX15']['usable'])
        self.assertEqual(options['FIX15']['reason'], 'Mua thêm 50.000đ để dùng mã')
        self.assertEqual(options['SHIP0']['reason'], 'Chọn địa chỉ để tính phí giao được giảm')

    def test_codes_the_customer_cannot_use_are_hidden(self):
        self.assertNotIn('QUANB', self.options())                 # another restaurant
        self.assertIn('MOI', self.options())
        for _ in range(2):
            VoucherUsage.objects.create(voucher=self.voucher, user=self.customer, order=self.new_order())
        options = self.options()
        self.assertNotIn('TEST20', options)                       # used up for this customer (2 per customer)
        self.assertNotIn('MOI', options)                          # not a new customer any more

    def test_checkout_quote_lists_vouchers_and_explains_the_applied_one(self):
        self.client.force_login(self.customer)
        data = self.client.get(reverse('checkout_quote'), {'address': self.address.pk, 'voucher': 'test20'}).json()
        self.assertTrue(data['voucher']['ok'])
        self.assertIn('giảm 20%', data['voucher']['message'])
        self.assertIn('TEST20 (giảm 20%) −10.000đ', data['voucher']['message'])
        listed = {v['code']: v for v in data['vouchers']}
        self.assertEqual(listed['TEST20']['amount_text'], '10.000đ')
        self.assertEqual(listed['TEST20']['headline'], 'Giảm 20%')
        self.assertNotIn('QUANB', listed)

    def test_cart_page_shows_best_voucher(self):
        self.client.force_login(self.customer)
        page = self.client.get(reverse('cart')).content.decode()
        self.assertIn('mã dùng được cho đơn này', page)
        self.assertIn('<b>MOI</b> · Giảm 50%', page)
        self.assertIn('Mua thêm 50.000đ để dùng mã <b>FIX15</b>', page)

    def test_promotions_page_shows_percent_and_cap(self):
        page = self.client.get(reverse('promotions')).content.decode()
        self.assertIn('Giảm 20%', page)
        self.assertIn('Tối đa 30.000đ', page)


class VoucherStackingTests(BusinessCase):
    """One DavidFood code + one shop code + one free-delivery code on the same order."""
    def setUp(self):
        super().setUp()
        now = timezone.now()
        common = dict(starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=5), usage_limit=10, per_user_limit=2)
        self.shop = Voucher.objects.create(code='QUANA5', name='Quán A tặng', kind='fixed', value=5000, restaurant=self.r, **common)
        self.ship = Voucher.objects.create(code='SHIP0', name='Freeship', kind='shipping', value=0, max_discount=50000, **common)
        self.plus = Voucher.objects.create(code='PLUS10', name='DavidFood 10%', kind='percent', value=10, max_discount=50000, **common)
        add_to_cart(self.customer, self.dish.pk, 1)   # 50.000đ, fee 15.000đ at the fixture address

    def quote(self, codes):
        from apps.commerce.services import checkout_quote
        return checkout_quote(self.customer, self.address.pk, codes)

    def test_three_codes_stack(self):
        q = self.quote('TEST20,QUANA5,SHIP0')
        self.assertEqual([a['code'] for a in q['applied']], ['QUANA5', 'TEST20', 'SHIP0'])
        amounts = {a['code']: a['amount'] for a in q['applied']}
        self.assertEqual(amounts, {'QUANA5': 5000, 'TEST20': 9000, 'SHIP0': 15000})   # 20% of the 45.000đ food left
        self.assertEqual((q['discount'], q['total']), (29000, 36000))
        selected = {o['code'] for o in q['vouchers'] if o['selected']}
        self.assertEqual(selected, {'QUANA5', 'TEST20', 'SHIP0'})

    def test_second_code_of_a_group_replaces_the_first(self):
        q = self.quote('TEST20,PLUS10')
        self.assertEqual(q['codes'], ['PLUS10'])
        self.assertEqual(q['discount'], 5000)

    def test_unusable_code_is_explained_and_others_kept(self):
        Voucher.objects.filter(pk=self.shop.pk).update(min_order=200000)
        q = self.quote('QUANA5,SHIP0')
        self.assertEqual(q['codes'], ['SHIP0'])
        self.assertIn('QUANA5: Đơn cần đạt tối thiểu 200.000đ.', q['voucher']['message'])
        greyed = {o['code']: o for o in q['vouchers']}['QUANA5']
        self.assertFalse(greyed['usable'])
        self.assertEqual(greyed['reason'], 'Mua thêm 150.000đ để dùng mã')

    def test_checkout_records_each_voucher(self):
        order = self.new_order(voucher_code='TEST20,QUANA5,SHIP0')   # new_order adds a 2nd portion: food 100.000đ
        self.assertEqual((order.discount, order.total), (39000, 76000))
        usages = {u.voucher.code: u.amount for u in order.voucher_usages.select_related('voucher')}
        self.assertEqual(usages, {'QUANA5': 5000, 'TEST20': 19000, 'SHIP0': 15000})   # 20% of the 95.000đ left

    def test_checkout_rejects_unusable_code(self):
        from django.core.exceptions import ValidationError
        Voucher.objects.filter(pk=self.ship.pk).update(active=False)
        with self.assertRaises(ValidationError):
            self.new_order(voucher_code='TEST20,SHIP0')

    def test_order_page_lists_every_code(self):
        order = self.new_order(voucher_code='TEST20,QUANA5,SHIP0')
        self.client.force_login(self.customer)
        page = self.client.get(reverse('order_detail', args=[order.pk])).content.decode()
        for text in ('QUANA5', 'TEST20', 'SHIP0', '−19.000đ', '−5.000đ', '−15.000đ'):
            self.assertIn(text, page)
