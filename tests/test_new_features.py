from datetime import datetime, time
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.utils import timezone
from apps.chefs.offers import chef_offer
from apps.commerce import group, services as svc
from apps.commerce.models import Order
from apps.core.models import Notification
from apps.intelligence.services import dinner_after_lunch
from .base import BusinessCase


class BankTransferTests(BusinessCase):
    def test_qr_hidden_without_bank_account(self):
        with override_settings(PAYMENT_ACCOUNT_NO=''):
            self.assertNotIn('qr', svc.payment_methods())
            with self.assertRaises(ValidationError):
                self.new_order(method='qr')

    def test_transfer_info_has_amount_and_order_code(self):
        order = self.new_order(method='qr')
        info = svc.transfer_info(order)
        self.assertIn(f'amount={int(order.total)}', info['qr_url'])
        self.assertIn(order.code, info['qr_url'])
        self.assertTrue(info['qr_url'].startswith('https://img.vietqr.io/image/VCB-0123456789-'))

    def test_report_then_admin_confirms_before_restaurant_accepts(self):
        order = self.new_order(method='qr')
        self.assertEqual(svc.report_transfer(self.customer, order.pk).status, 'verifying')
        self.assertTrue(Notification.objects.filter(user=self.users['admin'], title__contains=order.code).exists())
        with self.assertRaises(ValidationError):
            svc.transition_order(self.users['restaurant'], order.pk, 'accepted')
        self.assertEqual(svc.confirm_transfer(self.users['admin'], order.pk, True).status, 'success')
        svc.transition_order(self.users['restaurant'], order.pk, 'accepted')

    def test_only_admin_confirms_transfer(self):
        order = self.new_order(method='qr')
        with self.assertRaises(PermissionDenied):
            svc.confirm_transfer(self.customer, order.pk, True)

    def test_not_received_lets_customer_report_again(self):
        order = self.new_order(method='qr')
        svc.report_transfer(self.customer, order.pk)
        self.assertEqual(svc.confirm_transfer(self.users['admin'], order.pk, False).status, 'failed')
        self.assertEqual(svc.report_transfer(self.customer, order.pk).status, 'verifying')

    def test_cannot_fake_success_on_real_transfer(self):
        order = self.new_order(method='qr')
        with self.assertRaises(ValidationError):
            svc.pay_demo(self.customer, order.pk, True)

    def test_cancel_after_transfer_asks_admin_to_refund(self):
        order = self.new_order(method='qr')
        svc.confirm_transfer(self.users['admin'], order.pk, True)
        svc.transition_order(self.customer, order.pk, 'cancelled')
        order.refresh_from_db()
        self.assertEqual(order.payment.status, 'refunded')
        self.assertTrue(Notification.objects.filter(user=self.users['admin'], title__startswith='Cần hoàn').exists())

    def test_order_page_shows_qr(self):
        order = self.new_order(method='qr')
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(f'/don-hang/{order.pk}/'), 'img.vietqr.io')


class DinnerAfterLunchTests(BusinessCase):
    def test_heavy_lunch_suggests_light_dinner_from_other_category(self):
        order = self.new_order()
        lunch = timezone.make_aware(datetime.combine(timezone.localdate(), time(12)))
        Order.objects.filter(pk=order.pk).update(created_at=lunch)
        result = dinner_after_lunch(self.customer)
        self.assertTrue(result['today'])
        names = [i['dish'].name for i in result['items']]
        self.assertIn('Cơm rau', names)
        self.assertNotIn('Cơm gà', names)
        self.assertTrue(all(i['dish'].category.slug != 'com' for i in result['items']))
        self.assertIn('nhẹ bụng', result['items'][0]['reason'])

    def test_pages_show_dinner_block(self):
        order = self.new_order()
        Order.objects.filter(pk=order.pk).update(created_at=timezone.make_aware(datetime.combine(timezone.localdate(), time(11))))
        self.client.force_login(self.customer)
        for url in ('/', '/goi-y-mon-an/'):
            self.assertContains(self.client.get(url), 'TỐI NAY ĂN GÌ?')

    def test_no_lunch_no_suggestion(self):
        order = self.new_order()
        Order.objects.filter(pk=order.pk).update(created_at=timezone.make_aware(datetime.combine(timezone.localdate(), time(20))))
        self.assertIsNone(dinner_after_lunch(self.customer))


class GroupOrderTests(BusinessCase):
    def test_same_dish_for_two_people_kept_separate_and_snapshotted(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1, person='Người 1')
        svc.add_to_cart(self.customer, self.dish.pk, 1, person='Người 2')
        self.assertEqual(self.customer.cart.items.count(), 2)
        order = svc.checkout(self.customer, self.address.pk, 'cod')
        self.assertEqual(sorted(order.items.values_list('person', flat=True)), ['Người 1', 'Người 2'])

    def test_copy_person_and_suggest_next(self):
        svc.add_to_cart(self.customer, self.dish.pk, 2, [self.option.pk], person='Người 1')
        group.copy_person(self.customer, 'Người 1', 'Người 2')
        copied = self.customer.cart.items.get(person='Người 2')
        self.assertEqual((copied.quantity, list(copied.options.all())), (2, [self.option]))
        items = list(self.customer.cart.items.select_related('dish__restaurant', 'dish__category'))
        self.assertEqual(group.next_person(group.group_items(items)), 'Người 3')
        suggested = [s['dish'] for s in group.suggestions_for_next(items)]
        self.assertTrue(suggested)
        self.assertTrue(all(d.restaurant_id == self.r.pk and d.pk != self.dish.pk for d in suggested))

    def test_assign_existing_items_then_split_bill(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1)
        group.assign_unassigned(self.customer, 'An')
        svc.add_to_cart(self.customer, self.vegan.pk, 1, person='Bình')
        order = svc.checkout(self.customer, self.address.pk, 'cod')
        self.client.force_login(self.customer)
        response = self.client.get(f'/don-hang/{order.pk}/')
        split = {row['person']: row['total'] for row in response.context['split']}
        self.assertEqual(sum(split.values()), order.total)
        self.assertGreater(split['An'], split['Bình'])

    def test_cart_page_offers_one_click_add_for_next_person(self):
        svc.add_to_cart(self.customer, self.dish.pk, 1, person='Người 1')
        self.client.force_login(self.customer)
        self.assertContains(self.client.get('/gio-hang/'), 'Cho Người 2')


class ChefOfferAndVegetarianTests(BusinessCase):
    def test_offer_compares_cost_for_people(self):
        offer = chef_offer(self.dish, 4)
        self.assertEqual(offer['package'], self.package)  # cheapest fitting package
        self.assertEqual(offer['total'], self.package.price + offer['ingredients'])
        self.assertEqual(offer['order_cost'], self.dish.price * 4)

    def test_signature_dish_chef_preferred(self):
        self.chef2.signature_dishes.add(self.dish)
        offer = chef_offer(self.dish, 4)
        self.assertEqual(offer['chef'], self.chef2)
        self.assertTrue(offer['signature'])

    def test_vegetarian_dish_only_offers_vegetarian_chefs(self):
        self.assertIsNone(chef_offer(self.vegan, 4))
        self.chef2.vegetarian_type = 'capable'
        self.chef2.save()
        self.assertEqual(chef_offer(self.vegan, 4)['chef'], self.chef2)

    def test_chef_list_filters_vegetarian_type(self):
        self.chef.vegetarian_type = 'pure'
        self.chef.save()
        self.chef2.vegetarian_type = 'capable'
        self.chef2.save()
        names = lambda q: [c.name for c in self.client.get('/dau-bep/', {'vegetarian': q}).context['page_obj']]
        self.assertEqual(names('pure'), ['Đầu bếp A'])
        self.assertEqual(names('capable'), ['Đầu bếp B'])
        self.assertEqual(len(names('any')), 2)

    def test_dish_page_shows_offer(self):
        self.assertContains(self.client.get('/mon-an/com-ga/'), 'nấu cho 4 người')
