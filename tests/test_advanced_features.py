"""Advanced features added on 2026-11-28: admin monthly charts, chef/restaurant filters, chef month calendar
with drag & drop days off, and the MySQL-backed /api/chat history."""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.chefs.models import Availability, DayOff
from apps.chefs.services import confirm_booking
from apps.intelligence.chat_service import DatabaseHistoryStore
from apps.intelligence.models import ApiChatHistory
from .base import BusinessCase


class AdminChartTests(BusinessCase):
    def test_admin_dashboard_has_monthly_customer_and_top_restaurant_charts(self):
        order = self.completed_order()
        self.client.force_login(self.users['admin'])
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)
        monthly, customers, top = response.context['monthly_chart'], response.context['customer_chart'], response.context['top_restaurant_chart']
        self.assertEqual(len(monthly['labels']), 12)
        self.assertEqual(monthly['labels'][-1], timezone.localdate().strftime('%m/%Y'))
        self.assertEqual(monthly['food'][-1], float(order.subtotal))
        self.assertEqual(sum(customers['values']), 2)  # the two fixture customers joined this month
        self.assertEqual(top['labels'], ['Nhà hàng A'])
        self.assertEqual(top['orders'], [1])
        for element in ('adminMonthlyChart', 'adminCustomerChart', 'adminTopRestaurantChart'):
            self.assertContains(response, element)

    def test_cancelled_orders_are_not_revenue(self):
        from apps.commerce.services import transition_order
        order = self.new_order()
        transition_order(self.customer, order.pk, 'cancelled')
        self.client.force_login(self.users['admin'])
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(sum(response.context['monthly_chart']['food']), 0)
        self.assertEqual(response.context['top_restaurant_chart']['labels'], [])


class ChefFilterTests(BusinessCase):
    def names(self, **params):
        response = self.client.get(reverse('chefs'), params)
        self.assertEqual(response.status_code, 200)
        return [chef.name for chef in response.context['page_obj']]

    def test_free_on_date_excludes_day_off_booked_and_non_working_chefs(self):
        day = self.start.date() if timezone.is_naive(self.start) else timezone.localtime(self.start).date()
        self.assertEqual(self.names(date=day.isoformat()), ['Đầu bếp A', 'Đầu bếp B'])
        DayOff.objects.create(chef=self.chef2, date=day)
        self.assertEqual(self.names(date=day.isoformat()), ['Đầu bếp A'])
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)
        self.assertEqual(self.names(date=day.isoformat()), [])
        # A chef without working hours on that weekday is not free either.
        DayOff.objects.filter(chef=self.chef2).delete()
        Availability.objects.filter(chef=self.chef2, weekday=day.weekday()).delete()
        self.assertEqual(self.names(date=day.isoformat()), [])

    def test_past_or_invalid_date_is_ignored(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.assertEqual(len(self.names(date=yesterday.isoformat())), 2)
        self.assertEqual(len(self.names(date='not-a-date')), 2)

    def test_sorting_and_rating_filter(self):
        self.assertEqual(self.names(sort='price_desc'), ['Đầu bếp B', 'Đầu bếp A'])
        self.assertEqual(self.names(sort='price_asc'), ['Đầu bếp A', 'Đầu bếp B'])
        self.assertEqual(self.names(min_rating='4'), [])  # no reviews yet
        self.assertEqual(len(self.names(min_rating='abc')), 0)

    def test_filters_survive_pagination_links(self):
        response = self.client.get(reverse('chefs'), {'sort': 'price_desc', 'page': 1})
        self.assertEqual(response.context['query_string'], 'sort=price_desc')


class RestaurantFilterTests(BusinessCase):
    def names(self, **params):
        response = self.client.get(reverse('restaurants'), params)
        self.assertEqual(response.status_code, 200)
        return [r.name for r in response.context['page_obj']]

    def test_cuisine_and_name_sort(self):
        self.r2.cuisine = 'Món Âu'
        self.r2.save()
        self.assertEqual(self.names(cuisine='Món Âu'), ['Nhà hàng B'])
        self.assertEqual(self.names(sort='name'), ['Nhà hàng A', 'Nhà hàng B'])

    def test_open_now_hides_closed_or_paused_restaurants(self):
        self.assertEqual(len(self.names(open_now='1')), 2)
        self.r2.accepting_orders = False
        self.r2.save()
        self.assertEqual(self.names(open_now='1'), ['Nhà hàng A'])

    def test_min_rating_without_reviews(self):
        self.assertEqual(self.names(min_rating='3'), [])


class ChefCalendarTests(BusinessCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.users['chef'])
        self.day = timezone.localdate() + timedelta(days=5)

    def test_month_grid_shows_bookings_and_days_off(self):
        DayOff.objects.create(chef=self.chef, date=self.day, note='Về quê')
        response = self.client.get(reverse('chef_calendar'), {'month': self.day.strftime('%Y-%m')})
        self.assertEqual(response.status_code, 200)
        cells = [cell for week in response.context['weeks'] for cell in week]
        self.assertEqual(len(cells) % 7, 0)
        target = next(cell for cell in cells if cell['date'] == self.day)
        self.assertEqual(target['dayoff'].note, 'Về quê')
        self.assertContains(response, 'data-dayoff-move')

    def test_invalid_month_falls_back_to_current(self):
        response = self.client.get(reverse('chef_calendar'), {'month': '2026-13'})
        self.assertEqual(response.context['current_month'], timezone.localdate().strftime('%Y-%m'))

    def test_drop_token_adds_day_off_and_keeps_month(self):
        month = self.day.strftime('%Y-%m')
        response = self.client.post(reverse('chef_calendar'), {'date': self.day.isoformat(), 'note': '', 'month': month})
        self.assertRedirects(response, reverse('chef_calendar') + '?month=' + month)
        self.assertTrue(DayOff.objects.filter(chef=self.chef, date=self.day).exists())

    def test_move_day_off(self):
        day_off = DayOff.objects.create(chef=self.chef, date=self.day)
        target = self.day + timedelta(days=1)
        self.client.post(reverse('move_dayoff', args=[day_off.pk]), {'date': target.isoformat()})
        day_off.refresh_from_db()
        self.assertEqual(day_off.date, target)

    def test_move_rejects_past_booked_and_duplicate_dates(self):
        day_off = DayOff.objects.create(chef=self.chef, date=self.day)
        other = DayOff.objects.create(chef=self.chef, date=self.day + timedelta(days=1))
        booking, quote = self.quoted_booking()
        confirm_booking(self.customer, booking.pk, quote.pk)
        booked_day = timezone.localtime(booking.starts_at).date()
        for target in (timezone.localdate() - timedelta(days=1), booked_day, other.date, 'xx'):
            self.client.post(reverse('move_dayoff', args=[day_off.pk]), {'date': str(target)})
            day_off.refresh_from_db()
            self.assertEqual(day_off.date, self.day)

    def test_cannot_move_another_chefs_day_off(self):
        foreign = DayOff.objects.create(chef=self.chef2, date=self.day)
        response = self.client.post(reverse('move_dayoff', args=[foreign.pk]), {'date': (self.day + timedelta(days=2)).isoformat()})
        self.assertEqual(response.status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.date, self.day)

    def test_move_requires_post_and_chef_role(self):
        day_off = DayOff.objects.create(chef=self.chef, date=self.day)
        self.assertEqual(self.client.get(reverse('move_dayoff', args=[day_off.pk])).status_code, 405)
        self.client.force_login(self.customer)
        response = self.client.post(reverse('move_dayoff', args=[day_off.pk]), {'date': (self.day + timedelta(days=1)).isoformat()})
        self.assertIn(response.status_code, (302, 403))
        day_off.refresh_from_db()
        self.assertEqual(day_off.date, self.day)


class DatabaseHistoryStoreTests(BusinessCase):
    def test_history_is_persisted_trimmed_and_hashed(self):
        store = DatabaseHistoryStore(max_messages=3)
        store.append('127.0.0.1:sess-0001', {'role': 'user', 'content': 'a'}, {'role': 'assistant', 'content': 'b'})
        store.append('127.0.0.1:sess-0001', {'role': 'user', 'content': 'c'}, {'role': 'assistant', 'content': 'd'})
        # A fresh store (as after a server restart) still sees the conversation.
        self.assertEqual([m['content'] for m in DatabaseHistoryStore().get('127.0.0.1:sess-0001')], ['b', 'c', 'd'])
        self.assertEqual(DatabaseHistoryStore().get('10.0.0.2:sess-0001'), [])
        row = ApiChatHistory.objects.get()
        self.assertNotIn('127.0.0.1', row.key)
        self.assertEqual(len(row.key), 64)
        store.clear('127.0.0.1:sess-0001')
        self.assertEqual(len(store), 0)

    def test_old_sessions_are_purged(self):
        store = DatabaseHistoryStore(max_age_days=7)
        store.append('ip:old-session', {'role': 'user', 'content': 'x'})
        ApiChatHistory.objects.update(updated_at=timezone.now() - timedelta(days=8))
        store._last_purge = None
        store.append('ip:new-session', {'role': 'user', 'content': 'y'})
        self.assertEqual(store.get('ip:old-session'), [])
        self.assertEqual(len(store), 1)
