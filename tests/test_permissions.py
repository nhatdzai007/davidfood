from django.urls import reverse
from apps.catalog.selectors import search_dishes
from apps.core.models import Notification
from apps.commerce.models import CartItem
from .base import BusinessCase


class ObjectPermissionTests(BusinessCase):
    def test_customer_cannot_view_other_order(self):
        order = self.new_order()
        self.client.force_login(self.users['customer2'])
        self.assertEqual(self.client.get(reverse('order_detail', args=[order.pk])).status_code, 404)

    def test_restaurant_cannot_view_other_order(self):
        order = self.new_order()
        self.client.force_login(self.users['restaurant2'])
        self.assertEqual(self.client.get(reverse('order_detail', args=[order.pk])).status_code, 404)

    def test_json_order_endpoint_checks_owner(self):
        order = self.new_order()
        self.client.force_login(self.users['customer2'])
        self.assertEqual(self.client.get(reverse('order_status', args=[order.pk])).status_code, 404)

    def test_restaurant_cannot_edit_other_dish(self):
        self.client.force_login(self.users['restaurant2'])
        self.assertEqual(self.client.get(reverse('edit_dish', args=[self.dish.pk])).status_code, 404)

    def test_chef_cannot_view_other_booking(self):
        booking = self.new_booking()
        self.client.force_login(self.users['chef2'])
        self.assertEqual(self.client.get(reverse('booking_detail', args=[booking.pk])).status_code, 404)

    def test_customer_cannot_view_other_booking(self):
        booking = self.new_booking()
        self.client.force_login(self.users['customer2'])
        self.assertEqual(self.client.get(reverse('booking_detail', args=[booking.pk])).status_code, 404)

    def test_notification_owner_enforced(self):
        item = Notification.objects.create(user=self.users['customer2'], title='Thông báo riêng')
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(reverse('read_notification', args=[item.pk])).status_code, 404)
        item.refresh_from_db()
        self.assertFalse(item.read)

    def test_mark_all_notifications_only_own(self):
        mine = Notification.objects.create(user=self.customer, title='Của tôi')
        other = Notification.objects.create(user=self.users['customer2'], title='Của người khác')
        self.client.force_login(self.customer)
        self.client.post(reverse('read_notifications'))
        mine.refresh_from_db()
        other.refresh_from_db()
        self.assertTrue(mine.read)
        self.assertFalse(other.read)

    def test_cart_item_owner_enforced(self):
        from apps.commerce.services import add_to_cart
        item = add_to_cart(self.customer, self.dish.pk)
        self.client.force_login(self.users['customer2'])
        self.assertEqual(self.client.post(reverse('update_cart', args=[item.pk]), {'quantity': 0}).status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=item.pk).exists())

    def test_mutation_get_not_allowed(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('add_cart', args=[self.dish.pk])).status_code, 405)

    def test_admin_financial_crud_blocked(self):
        self.client.force_login(self.users['admin'])
        self.assertEqual(self.client.get(reverse('manage_create', args=['order'])).status_code, 403)

    def test_locked_session_cannot_access(self):
        self.client.force_login(self.customer)
        self.customer.is_active = False
        self.customer.save()
        self.assertEqual(self.client.get(reverse('cart')).status_code, 302)

    def test_pending_partner_blocked(self):
        partner = self.users['restaurant']
        partner.approval = 'pending'
        partner.save()
        self.client.force_login(partner)
        self.assertEqual(self.client.get(reverse('restaurant_dashboard')).status_code, 403)

    def test_search_keyword(self):
        self.assertEqual(list(search_dishes({'q': 'Cơm gà'})), [self.dish])

    def test_search_price_filter(self):
        self.assertTrue(all(d.price <= 40000 for d in search_dishes({'max_price': '40000'})))

    def test_search_restaurant_filter(self):
        self.assertTrue(all(d.restaurant_id == self.r.pk for d in search_dishes({'restaurant': self.r.slug})))

    def test_search_price_sort(self):
        prices = [d.price for d in search_dishes({'sort': 'price'})]
        self.assertEqual(prices, sorted(prices))

    def test_public_home_renders(self):
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_public_dish_detail_renders(self):
        response = self.client.get(reverse('dish_detail', args=[self.dish.slug]))
        self.assertContains(response, self.dish.name)

    def test_public_chef_detail_renders(self):
        response = self.client.get(reverse('chef_detail', args=[self.chef.slug]))
        self.assertContains(response, self.package.name)

    def test_customer_checkout_http_flow(self):
        import uuid
        self.client.force_login(self.customer)
        self.client.post(reverse('add_cart', args=[self.dish.pk]), {'quantity': 2})
        response = self.client.post(reverse('checkout'), {'address': self.address.pk, 'method': 'cod', 'token': uuid.uuid4()})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.customer.orders.count(), 1)


# Independent role/route combinations exercise the actual HTTP guard, with descriptive test IDs.
for role, route in [
    ('customer', 'restaurant_dashboard'), ('customer', 'chef_dashboard'), ('customer', 'delivery_dashboard'), ('customer', 'admin_dashboard'),
    ('restaurant', 'chef_dashboard'), ('restaurant', 'delivery_dashboard'), ('restaurant', 'admin_dashboard'),
    ('chef', 'restaurant_dashboard'), ('chef', 'delivery_dashboard'), ('chef', 'admin_dashboard'), ('chef', 'restaurant_menu'),
    ('shipper', 'restaurant_dashboard'), ('shipper', 'chef_dashboard'), ('shipper', 'admin_dashboard'), ('shipper', 'restaurant_menu'),
]:
    def role_test(self, role=role, route=route):
        self.client.force_login(self.users[role])
        self.assertEqual(self.client.get(reverse(route)).status_code, 403)
    setattr(ObjectPermissionTests, f'test_{role}_denied_{route}', role_test)

for route in ['account', 'cart', 'orders', 'bookings', 'admin_dashboard', 'restaurant_dashboard', 'chef_dashboard', 'delivery_dashboard']:
    def guest_test(self, route=route):
        response = self.client.get(reverse(route))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/tai-khoan/dang-nhap/', response.url)
    setattr(ObjectPermissionTests, f'test_guest_redirected_{route}', guest_test)
