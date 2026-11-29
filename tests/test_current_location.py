"""Lists use the visitor's CURRENT position (cookie df_loc from static/js/geo.js); there is no fixed default location."""
from django.test import SimpleTestCase
from django.test.client import RequestFactory

from apps.catalog.models import Restaurant
from apps.catalog.selectors import search_dishes
from apps.core.location import COOKIE, current_location, visitor_location
from .base import BusinessCase


class CookieParsingTests(SimpleTestCase):
    def loc(self, value):
        request = RequestFactory().get('/')
        if value is not None:
            request.COOKIES[COOKIE] = value
        return current_location(request)

    def test_valid_and_rounded(self):
        self.assertEqual(self.loc('21.0289123_105.7991876'), (21.029, 105.799))
        self.assertEqual(self.loc('21.0289,105.7992'), (21.029, 105.799))  # older comma form

    def test_invalid_values_are_ignored(self):
        for value in (None, '', 'abc', '21.0', '91_10', '10_181', '0_0', '1_2_3x'):
            self.assertIsNone(self.loc(value), value)


class CurrentLocationListsTests(BusinessCase):
    def setUp(self):
        super().setUp()
        # A is ~0.5 km from the visitor, B ~10 km
        Restaurant.objects.filter(pk=self.r.pk).update(latitude='21.0300', longitude='105.8000')
        Restaurant.objects.filter(pk=self.r2.pk).update(latitude='21.1200', longitude='105.8000')

    def near_r2(self):
        self.client.cookies[COOKIE] = '21.120_105.800'

    def test_header_reflects_current_location(self):
        self.assertContains(self.client.get('/'), 'Chọn địa chỉ giao hàng')
        self.assertContains(self.client.get('/'), 'data-has-location="no"')
        self.near_r2()
        page = self.client.get('/')
        self.assertContains(page, 'data-has-location="yes"')
        self.assertContains(page, 'Vị trí hiện tại')
        self.assertNotContains(page, 'Cầu Giấy, Hà Nội</small>')

    def test_restaurants_nearest_first_with_distance(self):
        self.client.cookies[COOKIE] = '21.026_105.800'
        page = self.client.get('/nha-hang/')
        names = [r.name for r in page.context['page_obj']]
        self.assertEqual(names[:2], ['Nhà hàng A', 'Nhà hàng B'])
        self.near_r2()
        page = self.client.get('/nha-hang/')
        self.assertEqual([r.name for r in page.context['page_obj']][:2], ['Nhà hàng B', 'Nhà hàng A'])
        self.assertContains(page, 'distance-chip')
        self.assertContains(page, 'vị trí hiện tại của bạn')

    def test_home_restaurants_follow_the_visitor(self):
        self.near_r2()
        page = self.client.get('/')
        self.assertEqual(page.context['restaurants'][0].name, 'Nhà hàng B')
        self.assertContains(page, 'distance-chip')
        # template tags split over two lines used to be printed as raw text on the home page
        self.assertNotContains(page, '{% include')
        self.assertNotContains(page, '{{')

    def test_dish_distance_sort_uses_current_position(self):
        self.near_r2()
        page = self.client.get('/mon-an/', {'sort': 'distance'})
        self.assertEqual(page.context['page_obj'][0].restaurant.name, 'Nhà hàng B')

    def test_no_position_means_no_distance_sort_instead_of_a_fixed_default(self):
        results = search_dishes({'sort': 'distance'})
        self.assertFalse(any(hasattr(d, 'distance_km') for d in results))
        self.assertEqual(self.client.get('/mon-an/', {'sort': 'distance'}).status_code, 200)

    def test_saved_address_is_the_fallback_for_customers(self):
        self.client.force_login(self.customer)
        self.address.latitude, self.address.longitude = '21.1200', '105.8000'
        self.address.save()
        request = RequestFactory().get('/')
        request.user = self.customer
        self.assertEqual(visitor_location(request)[2], 'address')
        page = self.client.get('/nha-hang/')
        self.assertEqual([r.name for r in page.context['page_obj']][0], 'Nhà hàng B')
        self.assertContains(page, 'địa chỉ giao hàng đã lưu')
