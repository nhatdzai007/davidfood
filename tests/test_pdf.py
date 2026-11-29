"""PDF export: invoice, booking receipt and revenue report, with the same visibility rules as the HTML pages."""
from django.urls import reverse
from .base import BusinessCase


class PdfExportTests(BusinessCase):
    def assert_pdf(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))
        self.assertGreater(len(response.content), 1000)

    def test_customer_downloads_own_invoice(self):
        order = self.new_order()
        self.client.force_login(self.customer)
        response = self.client.get(reverse('order_pdf', args=[order.pk]))
        self.assert_pdf(response)
        self.assertIn(order.code, response['Content-Disposition'])

    def test_invoice_hidden_from_other_customer_and_other_restaurant(self):
        order = self.new_order()
        for user in (self.users['customer2'], self.users['restaurant2']):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('order_pdf', args=[order.pk])).status_code, 404)

    def test_restaurant_and_admin_can_download_invoice(self):
        order = self.new_order()
        for user in (self.users['restaurant'], self.users['admin']):
            self.client.force_login(user)
            self.assert_pdf(self.client.get(reverse('order_pdf', args=[order.pk])))

    def test_invoice_requires_login(self):
        order = self.new_order()
        response = self.client.get(reverse('order_pdf', args=[order.pk]))
        self.assertEqual(response.status_code, 302)

    def test_booking_receipt_with_and_without_quote(self):
        plain = self.new_booking()
        quoted, _ = self.quoted_booking(starts_at=self.start.replace(hour=15))
        self.client.force_login(self.customer)
        for booking in (plain, quoted):
            self.assert_pdf(self.client.get(reverse('booking_pdf', args=[booking.pk])))
        self.client.force_login(self.users['chef'])
        self.assert_pdf(self.client.get(reverse('booking_pdf', args=[quoted.pk])))

    def test_booking_receipt_hidden_from_other_chef(self):
        booking = self.new_booking()
        self.client.force_login(self.users['chef2'])
        self.assertEqual(self.client.get(reverse('booking_pdf', args=[booking.pk])).status_code, 404)

    def test_report_pdf_for_partners_and_admin(self):
        self.completed_order()
        for role in ('admin', 'restaurant', 'chef', 'shipper'):
            self.client.force_login(self.users[role])
            response = self.client.get(reverse('report_pdf'))
            self.assert_pdf(response)
            self.assertIn('attachment', response['Content-Disposition'])

    def test_report_pdf_forbidden_for_customer(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('report_pdf')).status_code, 403)

    def test_invoice_text_keeps_vietnamese(self):
        from apps.core.pdf import order_invoice
        order = self.completed_order()
        content = order_invoice(order)
        # The font is embedded as a subset; a Vietnamese-capable TrueType font must be present in the file.
        self.assertIn(b'DejaVuSans', content)


class PwaTests(BusinessCase):
    def test_manifest_lists_installable_icons(self):
        import json
        response = self.client.get(reverse('manifest'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('application/manifest+json', response['Content-Type'])
        data = json.loads(response.content.decode('utf-8'))
        self.assertEqual(data['display'], 'standalone')
        self.assertEqual(data['short_name'], 'DavidFood')
        sizes = {icon['sizes'] for icon in data['icons']}
        self.assertTrue({'192x192', '512x512'} <= sizes)
        self.assertTrue(any(icon.get('purpose') == 'maskable' for icon in data['icons']))

    def test_service_worker_served_from_root_and_never_caches_pages(self):
        response = self.client.get('/sw.js')
        self.assertEqual(response.status_code, 200)
        self.assertIn('javascript', response['Content-Type'])
        self.assertEqual(response['Service-Worker-Allowed'], '/')
        body = response.content.decode('utf-8')
        self.assertIn(reverse('offline'), body)
        self.assertIn("request.method !== 'GET'", body)

    def test_offline_page_has_no_personal_data(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse('offline'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.customer.full_name)
        self.assertContains(response, 'ngoại tuyến')

    def test_pages_link_manifest(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, reverse('manifest'))
        self.assertContains(response, 'js/pwa.js')

    def test_service_worker_works_with_hashed_static_files(self):
        """Production (collectstatic manifest) has no entry for '': the worker must not ask static('') for the prefix."""
        from unittest import mock
        def strict_static(path):
            if not path:
                raise ValueError("Missing staticfiles manifest entry for ''")
            return '/static/' + path
        with mock.patch('apps.core.pwa.static', side_effect=strict_static):
            response = self.client.get('/sw.js')
        self.assertEqual(response.status_code, 200)
        self.assertIn('const STATIC_PREFIX = "/static/"', response.content.decode('utf-8'))
