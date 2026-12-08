"""Regressions for the issues found in the role-by-role QA passes (Nov 2026, docs/BAO_CAO_KIEM_THU.md): first round,
then live partner notifications, the chef-busy check and the display fixes of the second round."""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.chefs.services import BUSY_MESSAGE, confirm_booking
from apps.commerce import services as orders
from apps.core.models import SystemSetting
from apps.core.money import vnd
from apps.core.templatetags.foodie import number
from apps.core.templatetags.foodie import vnd as vnd_filter

from .base import BusinessCase


class PartnerNavigationTests(BusinessCase):
    def page(self, role, path='/'):
        self.client.force_login(self.users[role])
        return self.client.get(path)

    def test_partners_do_not_see_customer_only_links(self):
        for role in ('restaurant', 'chef', 'shipper', 'admin'):
            html = self.page(role).content.decode()
            self.assertNotIn(f'href="{reverse("cart")}"', html, role)
            self.assertNotIn(f'href="{reverse("complaints")}"', html, role)
            self.assertIn('Trang quản lý', html, role)

    def test_chef_has_no_orders_link(self):
        self.assertNotIn(f'href="{reverse("orders")}"', self.page('chef').content.decode())

    def test_customer_keeps_cart_and_support_links(self):
        html = self.page('customer').content.decode()
        self.assertIn(f'href="{reverse("cart")}"', html)
        self.assertIn(f'href="{reverse("complaints")}"', html)

    def test_chef_booking_buttons_only_for_customers(self):
        path = reverse('chef_detail', args=[self.chef.slug])
        book = reverse('book_chef', args=[self.chef.slug])
        self.assertNotIn(book, self.page('restaurant', path).content.decode())
        self.assertIn(book, self.page('customer', path).content.decode())

    def test_add_to_cart_hidden_for_partners(self):
        path = reverse('dish_detail', args=[self.dish.slug])
        add = reverse('add_cart', args=[self.dish.pk])
        self.assertNotIn(add, self.page('chef', path).content.decode())
        self.assertIn(add, self.page('customer', path).content.decode())

    def test_rejected_partner_is_told_so(self):
        chef = self.users['chef']
        chef.approval = 'rejected'
        chef.save()
        response = self.page('chef', reverse('chef_dashboard'))
        self.assertContains(response, 'đã bị từ chối', status_code=403)
        self.assertNotContains(self.page('chef', reverse('account')), 'Mở trang quản lý')


class ShipperLimitTests(BusinessCase):
    def test_shipper_cannot_hold_more_than_limit(self):
        SystemSetting.objects.update_or_create(key='shipper_max_active', defaults={'value': '1'})
        first, second = self.ready_order(), self.ready_order()
        orders.claim_delivery(self.users['shipper'], first.pk)
        with self.assertRaisesMessage(ValidationError, 'chưa giao xong'):
            orders.claim_delivery(self.users['shipper'], second.pk)
        orders.claim_delivery(self.users['shipper2'], second.pk)


class ReviewDisplayTests(BusinessCase):
    def test_existing_review_is_shown_and_editable(self):
        order = self.completed_order()
        self.client.force_login(self.customer)
        self.client.post(reverse('review_order', args=[order.pk]), {'stars': 4, 'content': 'Ngon'})
        response = self.client.get(reverse('order_detail', args=[order.pk]))
        self.assertContains(response, 'Bạn đã đánh giá 4/5 sao')
        self.assertContains(response, 'Cập nhật đánh giá')


class MoneyFormatTests(BusinessCase):
    def test_vietnamese_thousands_separator(self):
        self.assertEqual(vnd(59000), '59.000đ')
        self.assertEqual(vnd_filter('1250000'), '1.250.000đ')
        self.assertEqual(number(1250), '1.250')
        self.assertEqual(vnd_filter(None), '0đ')


class PartnerNotificationTests(BusinessCase):
    def test_new_order_reaches_restaurant_list_and_live_toast(self):
        self.client.force_login(self.users['restaurant'])
        latest = self.client.get(reverse('notification_count')).json()['latest']
        order = self.new_order()
        data = self.client.get(reverse('notification_count'), {'since': latest}).json()
        self.assertGreaterEqual(data['unread'], 1)
        self.assertEqual([n['title'] for n in data['new']], ['Có đơn hàng mới: ' + order.code])
        self.assertEqual(data['new'][0]['link'], f'/don-hang/{order.pk}/')
        self.assertContains(self.client.get(reverse('restaurant_dashboard')), order.code)
        # the next poll does not pop the same toast again
        again = self.client.get(reverse('notification_count'), {'since': data['latest']}).json()
        self.assertEqual(again['new'], [])

    def test_other_restaurant_gets_nothing(self):
        self.client.force_login(self.users['restaurant2'])
        latest = self.client.get(reverse('notification_count')).json()['latest']
        self.new_order()
        self.assertEqual(self.client.get(reverse('notification_count'), {'since': latest}).json()['new'], [])

    def test_new_booking_reaches_chef(self):
        self.client.force_login(self.users['chef'])
        latest = self.client.get(reverse('notification_count')).json()['latest']
        booking = self.new_booking()
        data = self.client.get(reverse('notification_count'), {'since': latest}).json()
        self.assertEqual([n['title'] for n in data['new']], ['Yêu cầu đầu bếp mới: ' + booking.code])
        self.assertContains(self.client.get(reverse('chef_dashboard')), booking.code)

    def test_page_carries_role_for_poll_speed(self):
        self.client.force_login(self.users['restaurant'])
        self.assertContains(self.client.get('/'), 'data-role="restaurant"')


class ChefBusyTests(BusinessCase):
    def setUp(self):
        super().setUp()
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)  # the chef is now booked 10:00–12:00 in two days

    def check(self, starts):
        return self.client.get(reverse('check_chef_slot', args=[self.chef.slug]),
                               {'package': self.package.pk, 'starts_at': starts.strftime('%Y-%m-%dT%H:%M')}).json()

    def test_check_reports_busy_slot_with_the_day_schedule(self):
        data = self.check(timezone.localtime(self.start) + timedelta(hours=1))
        self.assertFalse(data['ok'])
        self.assertTrue(data['busy_conflict'])
        self.assertEqual(data['message'], BUSY_MESSAGE)
        # [SỬA] Lịch 10:00–12:00 giờ hiển thị bận đến 12:30 (cộng 30 phút sau khi kết ca).
        self.assertEqual(data['busy'], [{'from': '10:00', 'to': '12:30'}])

    def test_check_free_slot(self):
        data = self.check(timezone.localtime(self.start) + timedelta(hours=3))
        self.assertTrue(data['ok'])
        self.assertIn('còn trống', data['message'])

    def test_requested_only_bookings_do_not_block(self):
        # an unconfirmed request does not hold the chef; another customer may still ask for that time
        self.new_booking(starts_at=self.start + timedelta(hours=4))
        self.assertTrue(self.check(timezone.localtime(self.start) + timedelta(hours=4))['ok'])

    def test_submit_on_busy_time_shows_message_next_to_time_field(self):
        self.client.force_login(self.customer)
        starts = timezone.localtime(self.start)
        response = self.client.post(reverse('book_chef', args=[self.chef.slug]), {
            'package': self.package.pk, 'event': 'Bữa cơm gia đình', 'starts_at': starts.strftime('%Y-%m-%dT%H:%M'), 'people': 3,
            'children': 0, 'address': 'Đường A', 'district': 'Quận 1', 'phone': self.customer.phone, 'budget': 1000000})
        self.assertEqual(response.status_code, 200)
        self.assertIn(BUSY_MESSAGE, response.context['form'].errors['starts_at'])
        self.assertContains(response, BUSY_MESSAGE)

    def test_service_raises_busy_code(self):
        with self.assertRaises(ValidationError) as ctx:
            self.new_booking()
        self.assertEqual(ctx.exception.code, 'busy')



# [THÊM] Test cho luật cộng 30 phút sau khi kết ca.
# Lịch đã xác nhận: 10:00–12:00 (gói 2 giờ), nên đầu bếp bận tới 12:30:
# khách sau chỉ đặt được từ 12:30, không được bắt đầu trong 12:00–12:29.
class ChefTravelGapTests(BusinessCase):
    def confirm_first(self):
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)   # đầu bếp bận 10:00–12:00

    def at(self, hours, minutes=0):
        return self.start + timedelta(hours=hours, minutes=minutes)   # self.start là 10:00

    # --- Lịch mới nằm SAU lịch cũ ---

    def test_booking_right_at_end_of_shift_is_rejected(self):
        self.confirm_first()
        with self.assertRaises(ValidationError) as ctx:
            self.new_booking(starts_at=self.at(2))                     # 12:00, vừa kết ca
        self.assertEqual(ctx.exception.code, 'busy')

    def test_booking_inside_the_30_minutes_is_rejected(self):
        self.confirm_first()
        with self.assertRaises(ValidationError) as ctx:
            self.new_booking(starts_at=self.at(2, 29))                 # 12:29, mới kết ca 29 phút
        self.assertEqual(ctx.exception.code, 'busy')

    def test_booking_exactly_30_minutes_after_is_allowed(self):
        self.confirm_first()
        self.new_booking(starts_at=self.at(2, 30))                     # 12:30, vừa đủ 30 phút

    # --- Lịch mới nằm TRƯỚC lịch cũ: không cộng gì ---

    def test_booking_ending_right_before_is_allowed(self):
        self.confirm_first()
        self.new_booking(starts_at=self.at(-2))                        # 8:00–10:00, chỉ tính 30 phút SAU kết ca

    # --- Ô kiểm tra giờ trống trên form đặt lịch ---

    def test_live_check_uses_travel_gap(self):
        self.confirm_first()
        url = reverse('check_chef_slot', args=[self.chef.slug])
        def check(starts):
            return self.client.get(url, {'package': self.package.pk,
                                         'starts_at': timezone.localtime(starts).strftime('%Y-%m-%dT%H:%M')}).json()
        self.assertFalse(check(self.at(2, 15))['ok'])
        self.assertTrue(check(self.at(2, 30))['ok'])

    # --- Chốt lịch cũng phải tuân theo luật 30 phút ---

    def test_cannot_confirm_two_bookings_without_the_30_minutes(self):
        first, first_quote = self.quoted_booking()
        second, second_quote = self.quoted_booking(starts_at=self.at(2, 15))   # cả hai mới là yêu cầu, chưa chặn nhau
        confirm_booking(self.customer, first.pk, first_quote.pk)
        with self.assertRaises(ValidationError) as ctx:
            confirm_booking(self.customer, second.pk, second_quote.pk)
        self.assertEqual(ctx.exception.code, 'busy')


class DisplayFixTests(BusinessCase):
    def test_weekdays_have_names(self):
        page = self.client.get(reverse('restaurant_detail', args=[self.r.slug])).content.decode()
        self.assertIn('Chủ nhật', page)
        self.assertNotIn('Ngày 8', page)
        self.assertIn('Thứ Hai', self.client.get(reverse('chef_detail', args=[self.chef.slug])).content.decode())

    def test_password_too_short_in_vietnamese(self):
        from django.contrib.auth.password_validation import validate_password
        with self.assertRaises(ValidationError) as ctx:
            validate_password('Ab@1')
        self.assertIn('Mật khẩu quá ngắn. Mật khẩu phải có ít nhất 10 ký tự.', ctx.exception.messages)

    def test_min_value_message_has_no_stray_space(self):
        from apps.chefs.forms import PackageForm
        form = PackageForm({'name': 'x', 'description': 'y', 'min_people': 1, 'max_people': 2, 'duration_hours': 2, 'price': -5, 'active': True},
                           instance=self.package.__class__(chef=self.chef))
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['price'], ['Giá trị phải lớn hơn hoặc bằng 0.'])

    def test_logged_in_user_skips_login_form(self):
        self.client.force_login(self.customer)
        self.assertRedirects(self.client.get(reverse('login')), '/tai-khoan/', fetch_redirect_response=False)

    def test_pending_booking_says_waiting_for_quote(self):
        self.new_booking()
        self.client.force_login(self.customer)
        page = self.client.get(reverse('bookings')).content.decode()
        self.assertIn('Chờ báo giá', page)
        self.assertNotIn('>0đ<', page)

    def test_admin_names_are_readable(self):
        order = self.new_order()
        payment = order.payment
        self.assertNotIn('object (', str(payment))
        self.assertIn(order.code, str(payment))

    def test_partner_header_has_no_delivery_picker_or_newcomer_banner(self):
        self.client.force_login(self.users['restaurant'])
        page = self.client.get('/').content.decode()
        self.assertNotIn('FOODIE20', page)
        self.assertNotIn('class="location-strip"', page)
        self.client.force_login(self.customer)
        self.assertContains(self.client.get('/'), 'FOODIE20')  # no order yet
        self.new_order()
        self.assertNotContains(self.client.get('/'), 'FOODIE20')

    def test_header_uses_default_address(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get('/'), '123 Đường demo, Quận 1')

    def test_review_and_complaint_forms_have_distinct_ids(self):
        order = self.completed_order()
        self.client.force_login(self.customer)
        page = self.client.get(reverse('order_detail', args=[order.pk])).content.decode()
        self.assertEqual(page.count('id="review_content"'), 1)
        self.assertEqual(page.count('id="complaint_content"'), 1)
        self.assertNotIn('id="id_content"', page)

    def test_profile_forms_do_not_ask_for_image_paths(self):
        from apps.catalog.forms import DishForm
        from apps.chefs.forms import ChefForm
        self.assertNotIn('image', ChefForm().fields)
        self.assertNotIn('image', DishForm().fields)
        self.assertEqual(DishForm().fields['category'].empty_label, 'Chọn danh mục')


class OrderCrossRoleNotificationTests(BusinessCase):
    """Each role hears about the order steps it has to act on."""
    def titles(self, user):
        from apps.core.models import Notification
        return list(Notification.objects.filter(user=user).values_list('title', flat=True))

    def test_shippers_in_the_area_are_told_when_an_order_is_ready(self):
        from apps.commerce.models import DeliveryProfile
        DeliveryProfile.objects.filter(user=self.users['shipper2']).update(district='Quận 7')   # other area
        order = self.ready_order()
        self.assertIn(f'Có đơn mới cần giao: {order.code} (Nhà hàng A)', self.titles(self.users['shipper']))
        self.assertFalse(any(order.code in t for t in self.titles(self.users['shipper2'])))

    def test_restaurant_and_shipper_follow_the_delivery(self):
        order = self.completed_order()
        owner = self.titles(self.users['restaurant'])
        self.assertIn(f'Người dùng 3 đã nhận giao đơn {order.code}', owner)
        self.assertIn(f'{order.code} · Đã giao', owner)
        self.assertIn(f'{order.code} · Hoàn thành', owner)
        self.assertIn(f'Khách đã xác nhận nhận đủ món: {order.code}', self.titles(self.users['shipper']))


class NoDefaultPositionTests(BusinessCase):
    """The site never assumes the visitor is at the demo-data centre (ĐH Greenwich)."""
    def test_new_address_needs_a_real_pin(self):
        from apps.accounts.models import Address
        self.client.force_login(self.customer)
        data = {'label': 'Nhà riêng', 'recipient': 'Khách', 'phone': '0912345678', 'street': '1 Láng Hạ', 'district': 'Láng'}
        response = self.client.post(reverse('addresses'), data)
        self.assertContains(response, 'Hãy ghim vị trí trên bản đồ')
        self.assertFalse(Address.objects.filter(street='1 Láng Hạ').exists())
        self.client.post(reverse('addresses'), {**data, 'latitude': '21.0136', 'longitude': '105.8125'})
        saved = Address.objects.get(street='1 Láng Hạ')
        self.assertEqual((float(saved.latitude), float(saved.longitude)), (21.0136, 105.8125))

    def test_address_page_does_not_start_at_greenwich(self):
        self.client.force_login(self.customer)
        page = self.client.get(reverse('addresses')).content.decode()
        self.assertNotIn('21.024114', page)
