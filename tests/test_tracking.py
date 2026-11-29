"""Live delivery tracking: the shipper's browser posts its GPS position, the customer's order page reads it."""
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from apps.commerce import services as svc
from apps.commerce.models import DeliveryProfile
from apps.core.models import Notification
from .base import BusinessCase

HOME = (10.7769, 106.7009)      # the fixture's restaurant and customer address
FAR = (10.7949, 106.7009)       # about 2 km north


class ShipperLocationTests(BusinessCase):
    def setUp(self):
        super().setUp()
        self.shipper = self.users['shipper']

    def claimed(self, *steps):
        order = self.ready_order()
        svc.claim_delivery(self.shipper, order.pk)
        for step in steps:
            svc.transition_order(self.shipper, order.pk, step)
        order.refresh_from_db()
        return order

    def titles(self, user):
        return list(Notification.objects.filter(user=user).values_list('title', flat=True))

    def test_position_is_not_kept_while_idle(self):
        self.assertFalse(svc.update_shipper_location(self.shipper, *FAR, 15))
        self.assertIsNone(DeliveryProfile.objects.get(user=self.shipper).located_at)
        order = self.claimed()
        self.assertTrue(svc.update_shipper_location(self.shipper, *FAR, 15))
        for step in ('picked_up', 'delivering', 'delivered'):
            svc.transition_order(self.shipper, order.pk, step)
        self.assertFalse(svc.update_shipper_location(self.shipper, *FAR, 15))   # delivery over: the stored fix is wiped
        profile = DeliveryProfile.objects.get(user=self.shipper)
        self.assertEqual((profile.latitude, profile.located_at), (None, None))

    def test_invalid_coordinates_and_other_roles_are_rejected(self):
        self.claimed()
        for lat, lng in ((91, 106), ('abc', 106), (10, 181), (None, None), (float('nan'), 106)):
            with self.assertRaises(ValidationError):
                svc.update_shipper_location(self.shipper, lat, lng)
        self.client.force_login(self.shipper)
        url = reverse('delivery_location')
        self.assertEqual(self.client.post(url, {'lat': 'x', 'lng': '1'}).status_code, 400)
        self.assertEqual(self.client.post(url, {'lat': FAR[0], 'lng': FAR[1], 'accuracy': '12.6'}).json(), {'ok': True, 'tracking': True})
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(url, {'lat': 10, 'lng': 106}).status_code, 403)

    def test_customer_sees_position_distance_and_eta(self):
        order = self.claimed()
        self.client.force_login(self.customer)
        status = reverse('order_status', args=[order.pk])
        waiting = self.client.get(status).json()['tracking']
        self.assertEqual((waiting['stage'], waiting['position'], waiting['shipper']['name']),
                         ('Shipper đang đến nhà hàng lấy món', None, self.shipper.full_name))
        svc.update_shipper_location(self.shipper, *FAR, 18)
        info = self.client.get(status).json()['tracking']
        self.assertEqual((info['position']['lat'], info['position']['lng'], info['position']['accuracy'], info['position']['stale']),
                         (FAR[0], FAR[1], 18, False))
        self.assertAlmostEqual(info['remaining_km'], 2.0, delta=0.05)     # to the restaurant, then on to the customer (same point here)
        self.assertEqual(info['eta_minutes'], 11)                         # 2 km at 20 km/h = 6 min, + 5 min pick-up
        svc.transition_order(self.shipper, order.pk, 'picked_up')
        svc.transition_order(self.shipper, order.pk, 'delivering')
        info = self.client.get(status).json()['tracking']
        self.assertEqual((info['stage'], info['to_restaurant'], info['eta_minutes']), ('Shipper đang trên đường giao đến bạn', False, 6))
        page = self.client.get(reverse('order_detail', args=[order.pk]))
        self.assertContains(page, 'data-track ')
        self.assertContains(page, 'id="trackData"')

    def test_old_position_is_marked_stale(self):
        order = self.claimed('picked_up', 'delivering')
        svc.update_shipper_location(self.shipper, *FAR)
        DeliveryProfile.objects.filter(user=self.shipper).update(located_at=timezone.now() - timedelta(minutes=5))
        order.refresh_from_db()
        position = svc.tracking_info(order)['position']
        self.assertTrue(position['stale'])
        self.assertGreaterEqual(position['age'], 300)

    def test_no_tracking_before_a_shipper_or_after_delivery(self):
        order = self.ready_order()
        self.assertIsNone(svc.tracking_info(order))
        self.client.force_login(self.customer)
        self.assertNotContains(self.client.get(reverse('order_detail', args=[order.pk])), 'data-track ')
        done = self.completed_order()
        self.assertIsNone(svc.tracking_info(done))

    def test_other_customers_cannot_read_the_position(self):
        order = self.claimed('picked_up', 'delivering')
        svc.update_shipper_location(self.shipper, *FAR)
        self.client.force_login(self.users['customer2'])
        self.assertEqual(self.client.get(reverse('order_status', args=[order.pk])).status_code, 404)

    def test_customer_notifications_name_the_shipper_and_the_step(self):
        order = self.claimed('picked_up', 'delivering')
        titles = self.titles(self.customer)
        name = self.shipper.full_name
        self.assertIn(f'{name} đã nhận đơn {order.code} và đang đến nhà hàng lấy món', titles)
        self.assertIn(f'{name} đã lấy món của đơn {order.code}', titles)
        self.assertIn(f'{name} đang trên đường giao đơn {order.code} đến bạn', titles)

    def test_almost_there_notification_fires_once_within_300_m(self):
        order = self.claimed('picked_up', 'delivering')
        near = f'Shipper sắp đến nơi, bạn chuẩn bị nhận đơn {order.code} nhé!'
        svc.update_shipper_location(self.shipper, *FAR)
        self.assertNotIn(near, self.titles(self.customer))
        svc.update_shipper_location(self.shipper, HOME[0] + 0.001, HOME[1])     # ~110 m away
        svc.update_shipper_location(self.shipper, HOME[0] + 0.0005, HOME[1])
        self.assertEqual(self.titles(self.customer).count(near), 1)

    def test_gps_chip_only_while_delivering(self):
        self.client.force_login(self.shipper)
        self.assertNotContains(self.client.get(reverse('delivery_dashboard')), 'data-shipper-gps')
        self.claimed()
        self.assertContains(self.client.get(reverse('delivery_dashboard')), 'data-shipper-gps')
