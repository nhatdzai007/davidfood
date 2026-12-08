from datetime import timedelta
from django.core.exceptions import ValidationError, PermissionDenied
from apps.commerce import services as orders
from apps.chefs import services as chefs
from apps.chefs.models import DayOff
from apps.core.services import submit_review, submit_complaint
from apps.core.views import dashboard_data
from .base import BusinessCase


class OrderWorkflowTests(BusinessCase):
    def test_entire_order_workflow(self):
        order = self.completed_order()
        self.assertEqual(order.status, 'completed')
        self.assertEqual(order.history.count(), 8)
        self.assertEqual(order.payment.status, 'success')
        self.assertIsNotNone(order.assignment.delivered_at)

    def test_reject_order_restores_stock(self):
        order = self.new_order()
        orders.transition_order(self.users['restaurant'], order.pk, 'rejected')
        self.dish.refresh_from_db()
        self.assertEqual(self.dish.stock, 100)

    def test_cancel_order_restores_stock(self):
        order = self.new_order()
        orders.transition_order(self.customer, order.pk, 'cancelled')
        self.dish.refresh_from_db()
        self.assertEqual(self.dish.stock, 100)

    def test_order_cannot_skip_states(self):
        order = self.new_order()
        with self.assertRaises(ValidationError):
            orders.transition_order(self.users['restaurant'], order.pk, 'ready_for_pickup')

    def test_customer_cannot_accept_order(self):
        order = self.new_order()
        with self.assertRaises(PermissionDenied):
            orders.transition_order(self.customer, order.pk, 'accepted')

    def test_other_restaurant_cannot_accept(self):
        order = self.new_order()
        with self.assertRaises(PermissionDenied):
            orders.transition_order(self.users['restaurant2'], order.pk, 'accepted')

    def test_other_customer_cannot_cancel(self):
        order = self.new_order()
        with self.assertRaises(PermissionDenied):
            orders.transition_order(self.users['customer2'], order.pk, 'cancelled')

    def test_customer_cannot_cancel_preparing(self):
        order = self.ready_order()
        with self.assertRaises(ValidationError):
            orders.transition_order(self.customer, order.pk, 'cancelled')

    def test_shipper_claim_unique(self):
        order = self.ready_order()
        orders.claim_delivery(self.users['shipper'], order.pk)
        with self.assertRaises(ValidationError):
            orders.claim_delivery(self.users['shipper2'], order.pk)

    def test_unready_order_cannot_claim(self):
        order = self.new_order()
        with self.assertRaises(ValidationError):
            orders.claim_delivery(self.users['shipper'], order.pk)

    def test_unavailable_shipper_cannot_claim(self):
        profile = self.users['shipper'].delivery_profile
        profile.available = False
        profile.save()
        with self.assertRaises(ValidationError):
            orders.claim_delivery(self.users['shipper'], self.ready_order().pk)

    def test_shipper_district_enforced(self):
        profile = self.users['shipper'].delivery_profile
        profile.district = 'Quận 7'
        profile.save()
        with self.assertRaises(ValidationError):
            orders.claim_delivery(self.users['shipper'], self.ready_order().pk)

    def test_unassigned_shipper_cannot_update(self):
        order = self.ready_order()
        orders.claim_delivery(self.users['shipper'], order.pk)
        with self.assertRaises(PermissionDenied):
            orders.transition_order(self.users['shipper2'], order.pk, 'picked_up')

    def test_review_completed_order(self):
        order = self.completed_order()
        review = submit_review(self.customer, order, 5, 'Món ăn ngon!')
        self.assertEqual(review.order, order)
        self.assertEqual(self.dish.rating, 5)

    def test_review_unfinished_order_rejected(self):
        with self.assertRaises(ValidationError):
            submit_review(self.customer, self.new_order(), 5, 'Món ngon')

    def test_review_other_customers_order_denied(self):
        with self.assertRaises(PermissionDenied):
            submit_review(self.users['customer2'], self.completed_order(), 5, 'Món ngon')

    def test_review_outside_star_range(self):
        with self.assertRaises(ValidationError):
            submit_review(self.customer, self.completed_order(), 6, 'Món ngon')

    def test_review_updated_without_duplicate(self):
        order = self.completed_order()
        first = submit_review(self.customer, order, 4, 'Tốt')
        second = submit_review(self.customer, order, 5, 'Rất tốt')
        self.assertEqual(first.pk, second.pk)

    def test_complaint_persisted(self):
        order = self.new_order()
        complaint = submit_complaint(self.customer, order, 'late', 'Đơn giao chậm hơn dự kiến.')
        self.assertEqual(complaint.status, 'new')
        self.assertTrue(self.users['admin'].notifications.exists())

    def test_complaint_foreign_transaction_denied(self):
        with self.assertRaises(PermissionDenied):
            submit_complaint(self.users['customer2'], self.new_order(), 'late', 'Đơn giao chậm hơn dự kiến.')

    def test_revenue_excludes_cancelled(self):
        order = self.new_order()
        orders.transition_order(self.customer, order.pk, 'cancelled')
        data = dashboard_data(self.customer.orders.all(), self.customer.bookings.all())
        self.assertEqual(data['food_revenue'], 0)

    def test_revenue_completed_from_database(self):
        self.completed_order()
        data = dashboard_data(self.customer.orders.all(), self.customer.bookings.all())
        self.assertEqual(data['food_revenue'], 50000)
        self.assertEqual(data['completed_orders'], 1)
        self.assertEqual(data['shipping_revenue'], 15000)


class BookingWorkflowTests(BusinessCase):
    def test_booking_creates_history(self):
        booking = self.new_booking()
        self.assertEqual(booking.status, 'requested')
        self.assertEqual(booking.history.count(), 1)
        self.assertEqual(booking.ends_at - booking.starts_at, timedelta(hours=2))

    def test_booking_past_rejected(self):
        with self.assertRaises(ValidationError):
            self.new_booking(starts_at=self.start - timedelta(days=5))

    def test_booking_short_lead_rejected(self):
        from django.utils import timezone
        with self.assertRaises(ValidationError):
            self.new_booking(starts_at=timezone.now() + timedelta(hours=1))

    def test_booking_people_limit(self):
        with self.assertRaises(ValidationError):
            self.new_booking(people=9)

    def test_booking_children_count_toward_package_limit(self):
        # Gói tối đa 5 người: 3 người lớn + 3 trẻ em = 6 -> từ chối.
        with self.assertRaises(ValidationError):
            self.new_booking(people=3, children=3)

    def test_booking_stores_children(self):
        booking = self.new_booking(people=1, children=3)
        self.assertEqual(booking.guests, 4)
        self.assertEqual(booking.guests_label, '1 người lớn, 3 trẻ em')

    def test_booking_low_budget_rejected(self):
        with self.assertRaises(ValidationError):
            self.new_booking(budget=100000)

    def test_booking_district_rejected(self):
        with self.assertRaises(ValidationError):
            self.new_booking(district='Hà Nội')

    def test_booking_day_off_rejected(self):
        DayOff.objects.create(chef=self.chef, date=self.start.date())
        with self.assertRaises(ValidationError):
            self.new_booking()

    def test_booking_outside_working_hours(self):
        with self.assertRaises(ValidationError):
            self.new_booking(starts_at=self.start.replace(hour=2))

    def test_booking_unapproved_chef_rejected(self):
        self.chef.approved = False
        self.chef.save()
        with self.assertRaises(ValidationError):
            self.new_booking()

    def test_quote_breakdown_total(self):
        booking, quote = self.quoted_booking()
        self.assertEqual(quote.total, 520000)
        self.assertEqual(booking.total, quote.total)

    def test_quote_version_history(self):
        booking, quote = self.quoted_booking()
        updated = chefs.send_quote(self.users['chef'], booking.pk, 300000, 100000)
        self.assertEqual(updated.version, 2)
        self.assertEqual(booking.quotes.count(), 2)

    def test_stale_quote_confirmation_rejected(self):
        booking, old = self.quoted_booking()
        chefs.send_quote(self.users['chef'], booking.pk, 300000, 100000)
        with self.assertRaises(ValidationError):
            chefs.confirm_booking(self.customer, booking.pk, old.pk)

    def test_negative_quote_rejected(self):
        booking = self.new_booking()
        with self.assertRaises(ValidationError):
            chefs.send_quote(self.users['chef'], booking.pk, -1, 0)

    def test_quote_total_negative_rejected(self):
        with self.assertRaises(ValidationError):
            chefs.send_quote(self.users['chef'], self.new_booking().pk, 300000, 0, discount=400000)

    def test_customer_supplies_ingredients_zero_fee(self):
        booking = self.new_booking(ingredients_by_chef=False)
        with self.assertRaises(ValidationError):
            chefs.send_quote(self.users['chef'], booking.pk, 300000, 20000)

    def test_other_chef_cannot_quote(self):
        with self.assertRaises(PermissionDenied):
            chefs.send_quote(self.users['chef2'], self.new_booking().pk, 300000, 0)

    def test_confirmed_booking_blocks_overlap(self):
        a, qa = self.quoted_booking()
        b, qb = self.quoted_booking(starts_at=self.start + timedelta(hours=1))
        chefs.confirm_booking(self.customer, a.pk, qa.pk)
        with self.assertRaises(ValidationError):
            chefs.confirm_booking(self.customer, b.pk, qb.pk)

    def test_adjacent_bookings_allowed(self):
        # [SỬA] Hai lịch liền nhau giờ phải cách 30 phút (kết ca + 30 phút), nên lịch B bắt đầu
        # 12:30 thay vì 12:00. Trường hợp liền sát 12:00 bị chặn: xem ChefTravelGapTests (test_qa_fixes.py).
        a, qa = self.quoted_booking()
        b, qb = self.quoted_booking(starts_at=self.start + timedelta(hours=2, minutes=30))
        chefs.confirm_booking(self.customer, a.pk, qa.pk)
        confirmed = chefs.confirm_booking(self.customer, b.pk, qb.pk)
        self.assertEqual(confirmed.status, 'confirmed')

    def test_other_customer_cannot_confirm(self):
        booking, quote = self.quoted_booking()
        with self.assertRaises(PermissionDenied):
            chefs.confirm_booking(self.users['customer2'], booking.pk, quote.pk)

    def arrive(self, booking):
        """Move a confirmed booking to the present so the chef may start serving."""
        from django.utils import timezone
        booking.__class__.objects.filter(pk=booking.pk).update(starts_at=timezone.now(), ends_at=timezone.now() + timedelta(hours=2))

    def test_chef_cannot_start_before_appointment(self):
        booking, quote = self.quoted_booking()
        chefs.confirm_booking(self.customer, booking.pk, quote.pk)
        with self.assertRaises(ValidationError):
            chefs.transition_booking(self.users['chef'], booking.pk, 'in_progress')

    def test_entire_booking_workflow(self):
        booking, quote = self.quoted_booking()
        chefs.confirm_booking(self.customer, booking.pk, quote.pk)
        self.arrive(booking)
        chefs.transition_booking(self.users['chef'], booking.pk, 'in_progress')
        chefs.transition_booking(self.users['chef'], booking.pk, 'awaiting_completion')
        result = chefs.transition_booking(self.customer, booking.pk, 'completed')
        self.assertEqual(result.status, 'completed')
        self.assertEqual(result.history.count(), 6)
        self.assertEqual(submit_review(self.customer, result, 5, 'Đầu bếp tận tâm').booking, result)

    def test_chef_cannot_self_confirm_completion(self):
        booking, quote = self.quoted_booking()
        chefs.confirm_booking(self.customer, booking.pk, quote.pk)
        self.arrive(booking)
        chefs.transition_booking(self.users['chef'], booking.pk, 'in_progress')
        chefs.transition_booking(self.users['chef'], booking.pk, 'awaiting_completion')
        with self.assertRaises(PermissionDenied):
            chefs.transition_booking(self.users['chef'], booking.pk, 'completed')

    def test_request_quote_revision(self):
        booking, quote = self.quoted_booking()
        result = chefs.transition_booking(self.customer, booking.pk, 'requested')
        self.assertEqual(result.status, 'requested')
        self.assertEqual(result.quotes.count(), 1)

    def test_booking_invalid_state_rejected(self):
        with self.assertRaises(ValidationError):
            chefs.transition_booking(self.users['chef'], self.new_booking().pk, 'completed')
