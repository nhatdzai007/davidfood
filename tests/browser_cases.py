"""Actual browser E2E on isolated MySQL test DB. Run explicitly, separate from fast suite."""
import os
import re
from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from playwright.sync_api import sync_playwright, expect
from apps.accounts.models import PartnerApplication
from apps.commerce import services as orders
from apps.chefs import services as chefs
from apps.commerce.models import Order
from apps.chefs.models import Booking
from apps.core.models import Review
from .base import fixture

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.runtime/browsers'))


class BrowserTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()

    def setUp(self):
        for key, value in fixture().items():
            setattr(self, key, value)
        self.contexts = []
        self.context = self.new_context()
        self.page = self.context.new_page()

    def tearDown(self):
        for context in self.contexts:
            context.close()
        super().tearDown()

    def new_context(self, width=1366):
        context = self.browser.new_context(viewport={'width': width, 'height': 900})
        context.route('https://fonts.googleapis.com/**', lambda route: route.abort())
        self.contexts.append(context)
        return context

    def login(self, page, user):
        page.goto(self.live_server_url + reverse('login'))
        page.locator('#id_username').fill(user.email)
        page.locator('#id_password').fill('Secret@12345')
        page.get_by_role('button', name='Đăng nhập', exact=True).click()
        page.wait_for_url(self.live_server_url + reverse('account'))

    def create_order(self):
        orders.add_to_cart(self.customer, self.dish.pk)
        return orders.checkout(self.customer, self.address.pk, 'cod')

    def prepare_order(self):
        order = self.create_order()
        for status in ('accepted', 'preparing', 'ready_for_pickup'):
            orders.transition_order(self.users['restaurant'], order.pk, status)
        return order

    def browser_checkout(self, page, method='wallet'):
        page.goto(self.live_server_url + reverse('dishes') + '?q=Cơm+gà')
        page.locator('.food-name').filter(has_text='Cơm gà').click()
        page.get_by_role('button', name='Thêm vào giỏ hàng', exact=True).click()
        expect(page.locator('.cart-bar')).to_be_visible()  # stays on the dish page; the floating bar leads to checkout
        page.locator('.cart-bar-checkout').click()
        page.locator('#id_address').select_option(str(self.address.pk))
        page.locator(f'input[name="method"][value="{method}"]').check()
        page.get_by_role('button', name='Xác nhận đặt món', exact=True).click()
        page.wait_for_url('**/don-hang/*/')
        return Order.objects.get(customer=self.customer)

    def test_e2e_01_customer_checkout_payment(self):
        self.login(self.page, self.customer)
        order = self.browser_checkout(self.page)
        self.page.get_by_role('button', name='Mô phỏng thành công').click()
        expect(self.page.locator('.status-badge.success')).to_have_text('Thành công')
        order.refresh_from_db()
        self.assertEqual(order.payment.status, 'success')
        self.assertEqual(order.items.first().name, 'Cơm gà')

    def test_e2e_01b_checkout_voucher_total_and_vietqr(self):
        self.context.route('https://img.vietqr.io/**', lambda route: route.abort())  # no network in tests; the src is checked
        orders.add_to_cart(self.customer, self.dish.pk, 2)  # 100.000đ + 15.000đ delivery
        self.login(self.page, self.customer)
        page = self.page
        page.goto(self.live_server_url + reverse('checkout'))
        page.locator('#id_address').select_option(str(self.address.pk))
        total = page.locator('.summary-panel .summary-row.total strong')
        expect(total).to_have_text('115.000đ')
        expect(page.locator('#qrPanel')).to_be_hidden()
        page.locator('input[name="method"][value="qr"]').check()
        expect(page.locator('#qrPanel')).to_be_visible()
        expect(page.locator('#qrPanel .qr-amount')).to_have_text('115.000đ')
        expect(page.locator('.voucher-group[data-g=platform] .voucher-opt[data-code="TEST20"]')).to_contain_text('Giảm 20%')
        page.get_by_label('Nhập mã giảm giá').fill('TEST20')   # typed codes join the chosen ones (hidden field `voucher`)
        page.get_by_role('button', name='Áp dụng').click()
        expect(page.locator('.voucher-message')).to_contain_text('Đã áp dụng TEST20')
        expect(page.locator('.voucher-opt[data-code="TEST20"]')).to_have_class(re.compile('applied'))
        expect(page.locator('[data-discount-lines]')).to_contain_text('−20.000đ')
        expect(total).to_have_text('95.000đ')
        expect(page.locator('#qrPanel .qr-amount')).to_have_text('95.000đ')
        self.assertIn('amount=95000', page.locator('#qrPanel img').get_attribute('src'))
        memo = page.locator('[data-qr="memo"]').inner_text()
        if os.getenv('CHECKOUT_SCREENSHOT'):
            page.screenshot(path=os.environ['CHECKOUT_SCREENSHOT'], full_page=True)
        page.get_by_role('button', name='Xác nhận đặt món', exact=True).click()
        page.wait_for_url('**/don-hang/*/')
        order = Order.objects.get(customer=self.customer)
        self.assertEqual((order.code, order.total, order.payment.method), (memo, 95000, 'qr'))

    def test_e2e_01c_static_qr_when_vietqr_unreachable(self):
        from django.test import override_settings
        self.context.route('https://img.vietqr.io/**', lambda route: route.abort())
        orders.add_to_cart(self.customer, self.dish.pk, 2)
        with override_settings(PAYMENT_BANK_ID='970422', PAYMENT_ACCOUNT_NO='0925140305', PAYMENT_ACCOUNT_NAME='NGUYEN MINH NHAT',
                               PAYMENT_BANK_NAME='MB Bank', PAYMENT_STATIC_QR='images/payment/vietqr-default.png'):
            self.login(self.page, self.customer)
            page = self.page
            page.goto(self.live_server_url + reverse('checkout'))
            expect(page.locator('input[name="method"][value="cod"]')).to_be_checked()  # cash is the default
            page.locator('#id_address').select_option(str(self.address.pk))
            page.locator('input[name="method"][value="qr"]').check()
            expect(page.locator('#qrPanel .qr-fallback-note')).to_be_visible()
            expect(page.locator('#qrPanel img')).to_have_attribute('src', '/static/images/payment/vietqr-default.png')
            expect(page.locator('[data-qr="bank"]')).to_have_text('MB Bank')
            expect(page.locator('[data-qr="account_no"]')).to_have_text('0925140305')
            expect(page.locator('#qrPanel .qr-amount')).to_have_text('115.000đ')
            if os.getenv('CHECKOUT_SCREENSHOT'):
                page.screenshot(path=os.environ['CHECKOUT_SCREENSHOT'].replace('.png', '-fallback.png'), full_page=True)

    def test_e2e_02_restaurant_progress(self):
        order = self.create_order()
        self.login(self.page, self.users['restaurant'])
        self.page.goto(self.live_server_url + reverse('order_detail', args=[order.pk]))
        for label in ('Chấp nhận đơn', 'Bắt đầu chế biến', 'Món đã sẵn sàng'):
            self.page.get_by_role('button', name=label, exact=True).click()
        expect(self.page.locator('.dashboard-header .status-badge')).to_have_text('Sẵn sàng giao')
        order.refresh_from_db()
        self.assertEqual(order.status, 'ready_for_pickup')

    def test_e2e_03_shipper_delivers(self):
        order = self.prepare_order()
        self.login(self.page, self.users['shipper'])
        self.page.goto(self.live_server_url + reverse('delivery_dashboard'))
        self.page.get_by_role('button', name='Nhận đơn giao', exact=True).click()
        for label in ('Đã đến nhà hàng', 'Đã lấy món', 'Bắt đầu giao', 'Đã giao thành công'):
            self.page.get_by_role('button', name=label, exact=True).click()
        expect(self.page.locator('.dashboard-header .status-badge')).to_have_text('Đã giao')
        customer_page = self.new_context().new_page()
        self.login(customer_page, self.customer)
        customer_page.goto(self.live_server_url + reverse('order_detail', args=[order.pk]))
        customer_page.get_by_role('button', name='Xác nhận đã nhận đủ món', exact=True).click()
        customer_page.locator('#review_stars').fill('5')
        customer_page.locator('#review_content').first.fill('Món ngon, giao tận nhà đúng giờ!')
        customer_page.get_by_role('button', name='Gửi đánh giá', exact=True).click()
        self.assertTrue(Review.objects.filter(order=order, stars=5).exists())

    def test_e2e_04_chef_booking_quote_completion(self):
        self.login(self.page, self.customer)
        self.page.goto(self.live_server_url + reverse('chef_detail', args=[self.chef.slug]))
        self.page.get_by_role('link', name='Chọn gói này', exact=True).click()
        self.page.locator('#id_requirements').fill('Cơm gà, rau luộc và canh nấm.')
        self.page.get_by_role('button', name='Tiếp tục', exact=True).click()
        self.page.locator('#id_starts_at').fill(self.start.strftime('%Y-%m-%dT%H:%M'))
        self.page.locator('#id_people').fill('4')
        self.page.get_by_role('button', name='Tiếp tục', exact=True).click()
        self.page.locator('#id_budget').fill('1000000')
        self.page.get_by_role('button', name='Tiếp tục', exact=True).click()
        self.page.get_by_role('button', name='Gửi yêu cầu đặt lịch', exact=True).click()
        self.page.wait_for_url('**/lich-dat/*/')
        booking = Booking.objects.get(customer=self.customer)
        chef_page = self.new_context().new_page()
        self.login(chef_page, self.users['chef'])
        chef_page.goto(self.live_server_url + reverse('booking_detail', args=[booking.pk]))
        chef_page.locator('#id_labor').fill('300000')
        chef_page.locator('#id_ingredients').fill('200000')
        chef_page.locator('#id_note').fill('Thực đơn đã trao đổi, nguyên liệu mua trong ngày.')
        chef_page.get_by_role('button', name='Gửi báo giá cho khách', exact=True).click()
        self.page.reload()
        self.page.get_by_role('button', name='Chấp nhận báo giá & xác nhận lịch', exact=True).click()
        self.page.get_by_role('button', name='Xác nhận', exact=True).click()
        expect(self.page.locator('.dashboard-header .status-badge')).to_have_text('Đã xác nhận')
        # Service can only start from 1 hour before the appointment: simulate that the day has come.
        from django.utils import timezone
        from datetime import timedelta
        Booking.objects.filter(pk=booking.pk).update(starts_at=timezone.now() + timedelta(minutes=30), ends_at=timezone.now() + timedelta(hours=2, minutes=30))
        chef_page.reload()
        chef_page.get_by_role('button', name='Bắt đầu phục vụ', exact=True).click()
        chef_page.get_by_role('button', name='Đã hoàn tất, gửi khách xác nhận', exact=True).click()
        self.page.reload()
        self.page.get_by_role('button', name='Xác nhận dịch vụ hoàn thành', exact=True).click()
        expect(self.page.locator('.dashboard-header .status-badge')).to_have_text('Hoàn thành')

    def test_e2e_05_recommendation_reasons_and_cart(self):
        self.login(self.page, self.customer)
        self.page.goto(self.live_server_url + reverse('recommendations'))
        self.page.locator('#id_budget').fill('100000')
        self.page.locator('#id_avoid').fill('đậu nành')
        self.page.get_by_role('button', name='Gợi ý món phù hợp với tôi', exact=True).click()
        expect(self.page.locator('.match-score').first).to_contain_text('Phù hợp')
        expect(self.page.locator('.reasons').first).to_contain_text('Trong ngân sách')
        self.page.locator('.recommendation-item .add-button').first.click()
        expect(self.page.locator('.cart-bar [data-cart-bar="count"]').first).to_have_text('1')
        self.assertTrue(self.customer.cart.items.exists())

    def test_e2e_05b_several_dishes_one_restaurant_then_pay_once(self):
        """ShopeeFood-style: keep adding on the restaurant page, other restaurant asks first, then one checkout."""
        self.login(self.page, self.customer)
        page = self.page
        page.goto(self.live_server_url + reverse('restaurant_detail', args=[self.dish.restaurant.slug]))
        expect(page.locator('.cart-bar')).to_be_hidden()
        page.locator(f'form[data-dish="{self.dish.pk}"] .add-button').click()
        expect(page.locator('.cart-bar [data-cart-bar="count"]').first).to_have_text('1')
        page.locator(f'form[data-dish="{self.vegan.pk}"] .add-button').click()
        page.locator(f'form[data-dish="{self.vegan.pk}"] .add-button').click()
        bar = page.locator('.cart-bar')
        expect(bar.locator('[data-cart-bar="count"]').first).to_have_text('3')
        expect(bar.locator('[data-cart-bar="subtotal"]')).to_have_text('110.000đ')
        expect(bar.locator('[data-cart-bar="restaurant"]')).to_have_text('Nhà hàng A')
        expect(page.locator(f'form[data-dish="{self.vegan.pk}"] .in-cart')).to_have_text('2')
        self.assertIn(reverse('restaurant_detail', args=[self.dish.restaurant.slug]), page.url)  # never left the menu
        # A dish of another restaurant: asked first; keeping the cart changes nothing.
        page.goto(self.live_server_url + reverse('restaurant_detail', args=[self.other_dish.restaurant.slug]))
        page.locator(f'form[data-dish="{self.other_dish.pk}"] .add-button').click()
        popup = page.locator('.swal2-popup')
        expect(popup).to_contain_text('Bạn đang đặt Cơm gà (và 1 món khác) của Nhà hàng A')
        expect(popup).to_contain_text('để đặt Phở bò của Nhà hàng B')
        expect(popup).not_to_contain_text('undefined')
        page.get_by_role('button', name='Giữ giỏ hiện tại').click()
        expect(bar.locator('[data-cart-bar="restaurant"]')).to_have_text('Nhà hàng A')
        self.assertEqual(sum(i.quantity for i in self.customer.cart.items.all()), 3)
        # Back to the first restaurant's cart, pay once for all three dishes.
        page.locator('.cart-bar-checkout').click()
        page.wait_for_url('**/thanh-toan/')
        page.locator('#id_address').select_option(str(self.address.pk))
        page.get_by_role('button', name='Xác nhận đặt món', exact=True).click()
        page.wait_for_url('**/don-hang/*/')
        order = Order.objects.get(customer=self.customer)
        self.assertEqual(sorted((i.name, i.quantity) for i in order.items.all()), [('Cơm gà', 1), ('Cơm rau', 2)])

    def test_e2e_05c_switch_restaurant_after_confirming(self):
        orders.add_to_cart(self.customer, self.dish.pk)
        self.login(self.page, self.customer)
        page = self.page
        page.goto(self.live_server_url + reverse('restaurant_detail', args=[self.other_dish.restaurant.slug]))
        page.locator(f'form[data-dish="{self.other_dish.pk}"] .add-button').click()
        page.get_by_role('button', name='Xóa giỏ & đặt món mới').click()
        expect(page.locator('.cart-bar [data-cart-bar="restaurant"]')).to_have_text('Nhà hàng B')
        expect(page.locator('.cart-bar [data-cart-bar="count"]').first).to_have_text('1')
        self.assertEqual([i.dish_id for i in self.customer.cart.items.all()], [self.other_dish.pk])

    def test_e2e_05d_customer_follows_the_shipper_live(self):
        """Shipper's phone shares GPS while delivering; the customer's order page shows the position moving."""
        order = self.prepare_order()                                   # ready for pickup, no shipper yet
        customer_page = self.page
        self.login(customer_page, self.customer)
        customer_page.goto(self.live_server_url + reverse('order_detail', args=[order.pk]))
        expect(customer_page.locator('[data-track]')).to_have_count(0)
        # The shipper's browser has a (fake) GPS about 2 km north of the customer.
        shipper_context = self.browser.new_context(viewport={'width': 390, 'height': 800}, permissions=['geolocation'],
                                                   geolocation={'latitude': 10.7949, 'longitude': 106.7009, 'accuracy': 12})
        shipper_context.route('https://fonts.googleapis.com/**', lambda route: route.abort())
        self.contexts.append(shipper_context)
        shipper_page = shipper_context.new_page()
        self.login(shipper_page, self.users['shipper'])
        shipper_page.goto(self.live_server_url + reverse('delivery_dashboard'))
        expect(shipper_page.locator('[data-shipper-gps]')).to_have_count(0)      # idle: nothing is shared
        shipper_page.get_by_role('button', name='Nhận đơn giao').click()
        shipper_page.wait_for_url('**/don-hang/*/')
        expect(shipper_page.locator('[data-shipper-gps]')).to_contain_text('Đang chia sẻ vị trí với khách', timeout=15000)
        # The customer's page notices the shipper, reloads itself and shows the panel with the live position.
        panel = customer_page.locator('[data-track]')
        expect(panel).to_be_visible(timeout=20000)
        expect(panel.locator('[data-track-stage]')).to_have_text('Shipper đang đến nhà hàng lấy món')
        expect(panel).to_have_attribute('data-lat', '10.7949', timeout=15000)
        expect(panel.locator('[data-track-eta]')).to_contain_text('Còn khoảng 2,0 km')
        expect(customer_page.locator('#trackMap .track-pin.rider')).to_be_visible(timeout=15000)
        # The shipper picks up, starts delivering and rides closer: the marker follows without a manual refresh.
        orders.transition_order(self.users['shipper'], order.pk, 'picked_up')
        orders.transition_order(self.users['shipper'], order.pk, 'delivering')
        shipper_context.set_geolocation({'latitude': 10.7859, 'longitude': 106.7009, 'accuracy': 10})
        expect(panel.locator('[data-track-stage]')).to_have_text('Shipper đang trên đường giao đến bạn', timeout=20000)
        expect(panel).to_have_attribute('data-lat', '10.7859', timeout=30000)
        expect(panel.locator('[data-track-eta]')).to_contain_text('Còn khoảng 1,0 km')
        if os.getenv('TRACK_SCREENSHOT'):
            customer_page.wait_for_timeout(2500)
            customer_page.screenshot(path=os.environ['TRACK_SCREENSHOT'], full_page=True)
            shipper_page.screenshot(path=os.environ['TRACK_SCREENSHOT'].replace('.png', '-shipper.png'))

    def test_e2e_06_admin_approves_partner(self):
        partner = self.users['restaurant2']
        partner.approval = 'pending'
        partner.save()
        PartnerApplication.objects.create(user=partner)
        self.login(self.page, self.users['admin'])
        self.page.goto(self.live_server_url + reverse('admin_dashboard'))
        self.page.get_by_role('button', name='Phê duyệt', exact=True).click()
        partner.refresh_from_db()
        self.assertEqual(partner.approval, 'approved')
        partner_page = self.new_context().new_page()
        self.login(partner_page, partner)
        response = partner_page.goto(self.live_server_url + reverse('restaurant_dashboard'))
        self.assertEqual(response.status, 200)

    def test_e2e_07_other_user_transaction_denied(self):
        order = self.create_order()
        self.login(self.page, self.users['customer2'])
        response = self.page.goto(self.live_server_url + reverse('order_detail', args=[order.pk]))
        self.assertEqual(response.status, 404)
        self.assertNotIn(order.recipient, self.page.locator('main').inner_text())

    def test_e2e_10_mobile_checkout(self):
        mobile = self.new_context(390).new_page()
        self.login(mobile, self.customer)
        order = self.browser_checkout(mobile, 'cod')
        measurement = mobile.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
        self.assertLessEqual(measurement['scroll'], measurement['width'])
        self.assertEqual(order.status, 'pending')

    def test_e2e_11_mobile_sign_up_with_email_code(self):
        # Phone-sized screen: the "Xác thực" button sits right above the bottom nav. Tapping it straight after typing the
        # code must submit the form (the nav, hidden while typing, used to reappear mid-tap and swallow the tap).
        import re
        from django.core import mail
        context = self.browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        context.route('https://fonts.googleapis.com/**', lambda route: route.abort())
        self.contexts.append(context)
        page = context.new_page()
        page.goto(self.live_server_url + reverse('register'))
        for name, value in [('full_name', 'Khách Mới'), ('email', 'khach.moi@gmail.com'), ('phone', '0987654321'),
                            ('password1', 'Matkhau@2026x'), ('password2', 'Matkhau@2026x')]:
            page.locator(f'[name={name}]').fill(value)
        page.get_by_role('button', name='Tạo tài khoản').click()
        page.wait_for_url(self.live_server_url + reverse('verify_pending'))
        code = re.search(r'\b(\d{6})\b', mail.outbox[-1].subject).group(1)
        page.locator('[name=code]').fill(code)
        page.get_by_role('button', name='Xác thực', exact=True).click()
        page.wait_for_url(self.live_server_url + reverse('account'))
        expect(page.locator('.messages')).to_contain_text('Xác thực email thành công')

    def test_e2e_13b_register_without_email_code(self):
        """Site default: a new e-mail opens the account straight away and the customer is logged in."""
        from django.test import override_settings
        with override_settings(EMAIL_VERIFICATION=False):
            page = self.page
            page.goto(self.live_server_url + reverse('register'))
            for name, value in [('full_name', 'Khách Nhanh'), ('email', 'khach.nhanh@gmail.com'), ('phone', '0987650000'),
                                ('password1', 'Matkhau@2026x'), ('password2', 'Matkhau@2026x')]:
                page.locator(f'[name={name}]').fill(value)
            page.get_by_role('button', name='Tạo tài khoản').click()
            page.wait_for_url(self.live_server_url + reverse('account'))
            expect(page.locator('.swal2-popup')).to_contain_text('Đăng ký thành công!')
            expect(page.locator('.messages')).to_contain_text('tài khoản khach.nhanh@gmail.com đã được tạo')

    def concurrent_posts(self, specifications):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from urllib.request import Request, urlopen
        from urllib.parse import urlencode
        barrier = Barrier(len(specifications))
        def post(spec):
            url, cookies, data = spec
            barrier.wait(timeout=10)
            request = Request(url, data=urlencode(data).encode(), method='POST', headers={
                'Cookie': cookies, 'Referer': self.live_server_url,
                'Content-Type': 'application/x-www-form-urlencoded',
            })
            with urlopen(request, timeout=15) as response:
                return response.status
        with ThreadPoolExecutor(max_workers=len(specifications)) as pool:
            return list(pool.map(post, specifications))

    def browser_post_spec(self, page, context, path, data):
        csrf = page.locator('input[name=csrfmiddlewaretoken]').first.get_attribute('value')
        cookies = '; '.join(c['name'] + '=' + c['value'] for c in context.cookies())
        return self.live_server_url + path, cookies, {'csrfmiddlewaretoken': csrf, **data}

    def test_e2e_08_two_authenticated_shippers_race(self):
        order = self.prepare_order()
        specifications = []
        for role in ['shipper', 'shipper2']:
            context = self.new_context()
            page = context.new_page()
            self.login(page, self.users[role])
            page.goto(self.live_server_url + reverse('delivery_dashboard'))
            expect(page.get_by_role('button', name='Nhận đơn giao', exact=True)).to_be_visible()
            specifications.append(self.browser_post_spec(page, context, reverse('delivery_claim', args=[order.pk]), {}))
        self.assertEqual(self.concurrent_posts(specifications), [200, 200])
        order.refresh_from_db()
        self.assertIn(order.shipper_id, [self.users['shipper'].pk, self.users['shipper2'].pk])
        from apps.commerce.models import DeliveryAssignment
        self.assertEqual(DeliveryAssignment.objects.filter(order=order).count(), 1)

    def test_e2e_09_two_authenticated_confirmations_race(self):
        specifications = []
        booking_ids = []
        for _ in range(2):
            booking = chefs.request_booking(self.customer, self.package.pk, self.start, 4, 'Đường A', 'Quận 1', self.customer.phone, 1000000)
            quote = chefs.send_quote(self.users['chef'], booking.pk, 300000, 200000)
            booking_ids.append(booking.pk)
            context = self.new_context()
            page = context.new_page()
            self.login(page, self.customer)
            page.goto(self.live_server_url + reverse('booking_detail', args=[booking.pk]))
            expect(page.get_by_role('button', name='Chấp nhận báo giá & xác nhận lịch', exact=True)).to_be_visible()
            specifications.append(self.browser_post_spec(page, context, reverse('confirm_booking', args=[booking.pk]), {'quote_id': quote.pk}))
        self.assertEqual(self.concurrent_posts(specifications), [200, 200])
        self.assertEqual(Booking.objects.filter(pk__in=booking_ids, status='confirmed').count(), 1)
        self.assertEqual(Booking.objects.filter(pk__in=booking_ids, status='quoted').count(), 1)

    def test_ui_responsive_all_primary_pages(self):
        routes = ['home', 'dishes', 'restaurants', 'chefs', 'recommendations', 'promotions', 'login']
        results = []
        for width in (360, 375, 390, 768, 1024, 1366, 1920):
            self.page.set_viewport_size({'width': width, 'height': 900})
            for route in routes:
                response = self.page.goto(self.live_server_url + reverse(route))
                self.assertEqual(response.status, 200, f'{route} {width}')
                self.page.wait_for_load_state('networkidle')
                measurement = self.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
                broken = self.page.locator('img').evaluate_all('(imgs)=>imgs.filter(i=>i.complete && i.naturalWidth===0).map(i=>i.src)')
                results.append({'page': route, 'width': width, 'overflow': measurement['scroll'] > width, 'broken_images': broken})
                self.assertLessEqual(measurement['scroll'], width, f'{route} overflow {width}')
                self.assertFalse(broken, f'{route} broken image')
        import json
        (ROOT / 'docs/UI_TEST_RESULTS.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')

    def test_ui_responsive_authenticated_pages(self):
        order = self.create_order()
        booking = chefs.request_booking(self.customer, self.package.pk, self.start, 4, 'Đường A', 'Quận 1', self.customer.phone, 1000000)
        orders.add_to_cart(self.customer, self.dish.pk)
        result = []
        for role, routes in {
            'customer': [reverse('account'), reverse('cart'), reverse('checkout'), reverse('order_detail', args=[order.pk]), reverse('book_chef', args=[self.chef.slug]), reverse('booking_detail', args=[booking.pk])],
            'restaurant': [reverse('restaurant_dashboard'), reverse('restaurant_menu')],
            'chef': [reverse('chef_dashboard'), reverse('chef_calendar'), reverse('packages')],
            'shipper': [reverse('delivery_dashboard')],
            'admin': [reverse('admin_dashboard'), reverse('manage_list', args=['order'])],
        }.items():
            context = self.new_context()
            page = context.new_page()
            self.login(page, self.users[role])
            for width in (360, 375, 390, 768, 1024, 1366, 1920):
                page.set_viewport_size({'width': width, 'height': 900})
                for route in routes:
                    response = page.goto(self.live_server_url + route)
                    self.assertEqual(response.status, 200)
                    measurement = page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
                    result.append({'role': role, 'path': route, 'width': width, 'overflow': measurement['scroll'] > width})
                    self.assertLessEqual(measurement['scroll'], width, f'{role} {route} overflow {width}')
        import json
        (ROOT / 'docs/UI_AUTH_TEST_RESULTS.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
