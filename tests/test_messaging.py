"""Customer <-> restaurant / chef messages: auto-reply assistant, notifications, hand-over to a real person, privacy."""
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from apps.chefs.services import confirm_booking
from apps.core.models import Notification
from apps.messaging import services
from apps.messaging.models import Thread
from .base import BusinessCase


class MessagingCase(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.owner = self.users['restaurant']
        self.thread = services.open_thread(self.customer, restaurant=self.r)

    def ask(self, text, thread=None):
        thread = thread or self.thread
        before = thread.messages.count()
        services.send(thread, self.customer, text)
        thread.refresh_from_db()
        return [m for m in thread.messages.all()[before:]]

    def bot_says(self, text, thread=None):
        replies = [m.body for m in self.ask(text, thread) if m.kind == 'bot']
        self.assertEqual(len(replies), 1, replies)
        return replies[0]


class AutoReplyTests(MessagingCase):
    def test_greeting_hours_and_address(self):
        self.assertIn('Nhà hàng A xin chào', self.bot_says('chào quán'))
        self.assertIn('mở cả ngày', self.bot_says('quán mở cửa đến mấy giờ?'))
        self.assertIn(self.r.address, self.bot_says('quán ở đâu vậy'))

    def test_dish_price_and_link(self):
        answer = self.bot_says('cho mình hỏi cơm gà giá bao nhiêu')
        self.assertIn('Cơm gà: 50.000đ', answer)
        self.assertIn('/mon-an/com-ga/', answer)

    def test_dish_not_on_this_menu_is_a_clear_no(self):
        self.assertIn('chưa có món phở bò', self.bot_says('có phở bò không'))

    def test_ingredients_with_allergen_warning(self):
        answer = self.bot_says('cơm gà có thành phần gì, mình dị ứng')
        self.assertIn('gà, gạo, nước tương', answer)
        self.assertIn('đậu nành', answer)

    def test_order_status_uses_this_customer_order(self):
        order = self.new_order()
        answer = self.bot_says('đơn của tôi tới đâu rồi')   # "tôi" must not be read as the ingredient "tỏi"
        self.assertIn(order.code, answer)
        self.assertIn(f'/don-hang/{order.pk}/', answer)

    def test_delivery_fee_and_vouchers(self):
        self.assertIn('15.000đ cho 3 km đầu', self.bot_says('phí ship bao nhiêu'))
        self.assertIn('TEST20', self.bot_says('có mã giảm giá không'))

    def test_says_honestly_it_is_automatic(self):
        answer = self.bot_says('bạn có phải người thật không')
        self.assertIn('trợ lý trả lời tự động', answer)
        self.assertEqual(Thread.objects.get(pk=self.thread.pk).mode, 'auto')

    def test_unknown_question_escalates_but_stays_auto(self):
        answer = self.bot_says('quán có chỗ đỗ ô tô không')
        self.assertIn('chuyển tin nhắn', answer)
        self.thread.refresh_from_db()
        self.assertEqual((self.thread.mode, self.thread.needs_human), ('auto', True))
        self.assertTrue(Notification.objects.filter(user=self.owner, title__contains='chưa trả lời được').exists())


class ChefAutoReplyTests(MessagingCase):
    def setUp(self):
        super().setUp()
        self.chef_thread = services.open_thread(self.customer, chef=self.chef)

    def test_packages_and_schedule(self):
        self.assertIn('Bữa cơm gia đình: 300.000đ', self.bot_says('giá các gói thế nào', self.chef_thread))
        from django.utils import timezone
        day = timezone.localtime(self.start)
        self.assertIn('còn trống cả ngày', self.bot_says(f'ngày {day:%d/%m} có rảnh không', self.chef_thread))

    def test_busy_slot_is_reported(self):
        from django.utils import timezone
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)
        day = timezone.localtime(self.start)
        answer = self.bot_says(f'{day:%d/%m} đầu bếp có nhận lịch không', self.chef_thread)
        # [SỬA] Chatbot báo giờ bận đã cộng 30 phút sau khi kết ca (lịch 10:00–12:00 -> kín tới 12:30).
        self.assertIn('đã kín các khung 10:00–12:30', answer)


class HandOverTests(MessagingCase):
    def test_partner_is_notified_once_per_unread_burst(self):
        self.ask('chào quán')
        self.ask('quán mở cửa mấy giờ')
        titles = list(Notification.objects.filter(user=self.owner, link=services.thread_link(self.thread)).values_list('title', flat=True))
        self.assertEqual(len(titles), 1)
        self.client.force_login(self.owner)
        self.client.get(reverse('message_thread', args=[self.thread.pk]))   # partner reads
        self.ask('cảm ơn')
        self.assertEqual(Notification.objects.filter(user=self.owner, link=services.thread_link(self.thread)).count(), 2)

    def test_customer_asks_for_a_person(self):
        replies = self.ask('cho mình gặp nhân viên')
        self.assertEqual([m.kind for m in replies], ['customer', 'system'])
        self.thread.refresh_from_db()
        self.assertEqual((self.thread.mode, self.thread.needs_human), ('human', True))
        self.assertTrue(Notification.objects.filter(user=self.owner, title__contains='trò chuyện trực tiếp').exists())
        self.assertEqual([m.kind for m in self.ask('alo')], ['customer'])   # assistant now silent

    def test_complaint_goes_to_a_person_right_away(self):
        replies = self.ask('món giao tới bị nguội hết, thất vọng quá')
        self.assertEqual([m.kind for m in replies], ['customer', 'bot', 'system'])
        self.thread.refresh_from_db()
        self.assertEqual(self.thread.mode, 'human')
        self.assertTrue(Notification.objects.filter(user=self.owner, title__contains='phàn nàn').exists())

    def test_partner_reply_takes_over_and_notifies_customer(self):
        self.ask('chào quán')
        services.send(self.thread, self.owner, 'Chào bạn, mình là chủ quán đây!')
        self.thread.refresh_from_db()
        self.assertEqual(self.thread.mode, 'human')
        self.assertTrue(Notification.objects.filter(user=self.customer, title='Nhà hàng A đã trả lời bạn').exists())
        self.assertEqual([m.kind for m in self.ask('dạ chào anh')], ['customer'])

    def test_back_to_auto(self):
        services.set_mode(self.thread, self.owner, 'human')
        services.set_mode(self.thread, self.customer, 'auto')
        self.assertIn('mở cả ngày', self.bot_says('quán mở cửa mấy giờ'))

    def test_validation(self):
        with self.assertRaises(ValidationError):
            services.send(self.thread, self.customer, '   ')
        with self.assertRaises(ValidationError):
            services.send(self.thread, self.customer, 'x' * 1001)


class PrivacyAndPagesTests(MessagingCase):
    def test_only_the_two_sides_can_open_it(self):
        url = reverse('message_thread', args=[self.thread.pk])
        for outsider in (self.users['customer2'], self.users['restaurant2'], self.users['chef']):
            self.client.force_login(outsider)
            self.assertEqual(self.client.get(url).status_code, 404, outsider)
            self.assertEqual(self.client.post(reverse('message_send', args=[self.thread.pk]), {'body': 'x'}).status_code, 404)
        with self.assertRaises(PermissionDenied):
            services.send(self.thread, self.users['customer2'], 'xin chào')

    def test_partners_cannot_start_conversations(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('message_restaurant', args=[self.r2.slug])).status_code, 403)

    def test_start_reuses_one_thread_per_partner(self):
        self.client.force_login(self.customer)
        first = self.client.get(reverse('message_restaurant', args=[self.r.slug]))
        again = self.client.get(reverse('message_restaurant', args=[self.r.slug]))
        self.assertEqual(first.url, again.url)
        self.assertEqual(Thread.objects.filter(customer=self.customer, restaurant=self.r).count(), 1)

    def test_json_send_and_poll(self):
        self.client.force_login(self.customer)
        last = self.thread.messages.last().pk
        data = self.client.post(reverse('message_send', args=[self.thread.pk]), {'body': 'chào quán', 'after': last},
                                HTTP_ACCEPT='application/json').json()
        self.assertEqual([m['kind'] for m in data['messages']], ['customer', 'bot'])
        self.assertTrue(data['messages'][0]['mine'])
        self.assertEqual(data['mode'], 'auto')
        newest = data['messages'][-1]['id']
        self.assertEqual(self.client.get(reverse('message_poll', args=[self.thread.pk]), {'after': newest}).json()['messages'], [])

    def test_pages_render_with_links_and_unread(self):
        self.ask('cơm gà giá bao nhiêu')
        self.client.force_login(self.owner)
        inbox = self.client.get(reverse('messages')).content.decode()
        self.assertIn(self.customer.full_name, inbox)
        self.assertIn('msg-unread', inbox)
        page = self.client.get(reverse('message_thread', args=[self.thread.pk])).content.decode()
        self.assertIn('<a href="/mon-an/com-ga/">/mon-an/com-ga/</a>', page)
        self.assertIn('Tiếp quản', page)
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse('restaurant_detail', args=[self.r.slug])), 'Nhắn tin với nhà hàng')
        self.assertContains(self.client.get(reverse('chef_detail', args=[self.chef.slug])), 'Nhắn tin hỏi trước')

    def test_message_text_is_escaped(self):
        self.ask('<script>alert(1)</script>')
        self.client.force_login(self.customer)
        page = self.client.get(reverse('message_thread', args=[self.thread.pk])).content.decode()
        self.assertNotIn('<script>alert(1)</script>', page)
        self.assertIn('&lt;script&gt;', page)
