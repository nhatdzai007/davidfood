"""Location picker: geocoding helpers (upstream services mocked), their JSON endpoints, the header label cookie and
the address book's map-pinned coordinates."""
from unittest import mock
from urllib.parse import quote

from django.core.cache import cache
from django.urls import reverse

from apps.core import geocoding
from apps.core.location import COOKIE, LABEL_COOKIE
from .base import BusinessCase

PHOTON = {'features': [
    {'properties': {'name': 'Phố Phạm Văn Bạch', 'street': 'Phố Phạm Văn Bạch', 'district': 'Cầu Giấy', 'city': 'Hà Nội'},
     'geometry': {'coordinates': [105.7894, 21.0241]}},
    {'properties': {'name': 'Phố Phạm Văn Bạch', 'district': 'Cầu Giấy', 'city': 'Hà Nội'},  # same street again
     'geometry': {'coordinates': [105.7896, 21.0243]}},
    {'properties': {'name': 'Đại học Quốc gia Hà Nội', 'housenumber': '144', 'street': 'Xuân Thủy', 'district': 'Quận Cầu Giấy', 'city': 'Hà Nội'},
     'geometry': {'coordinates': [105.7826, 21.0381]}},
    {'properties': {'name': 'Ga Cầu Giấy', 'district': 'Cầu Giấy', 'city': 'Hà Nội'}, 'geometry': {'coordinates': [105.80, 21.03]}},
]}
NOMINATIM = {'category': 'amenity', 'type': 'vending_machine', 'name': 'Tủ đổi pin',
             'address': {'house_number': '2', 'road': 'Phố Phạm Văn Bạch', 'quarter': 'Kẻ Cót', 'suburb': 'Phường Cầu Giấy', 'city': 'Hà Nội'}}


def fake_get(responses):
    calls = []

    def get(url, headers=None):
        calls.append(url)
        for host, value in responses.items():
            if host in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise AssertionError(url)
    return get, calls


class GeocodingTests(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def test_search_uses_photon_dedupes_and_cleans_district(self):
        get, calls = fake_get({'photon.komoot.io': PHOTON})
        with mock.patch.object(geocoding, '_get_json', get):
            results = geocoding.search('pham van bach', 21.02, 105.79)
            again = geocoding.search('pham van bach', 21.02, 105.79)
        self.assertEqual([r['name'] for r in results], ['Phố Phạm Văn Bạch', 'Đại học Quốc gia Hà Nội', 'Ga Cầu Giấy'])
        self.assertEqual(results[1]['street'], '144 Xuân Thủy')
        self.assertEqual(results[1]['district'], 'Cầu Giấy')
        self.assertIn('lang=default', calls[0])
        self.assertEqual(again, results)
        self.assertEqual(len(calls), 1)  # second answer came from the cache

    def test_search_falls_back_to_arcgis_and_ignores_short_queries(self):
        arcgis = {'candidates': [{'address': 'Phố Phạm Văn Bạch, Cầu Giấy, Hà Nội, 11310, VNM', 'location': {'x': 105.786, 'y': 21.026},
                                  'attributes': {'PlaceName': '', 'StAddr': 'Phố Phạm Văn Bạch', 'Place_addr': 'Phố Phạm Văn Bạch, Cầu Giấy, Hà Nội, 11310, VNM'}}]}
        get, _ = fake_get({'photon.komoot.io': OSError('down'), 'geocode.arcgis.com': arcgis})
        with mock.patch.object(geocoding, '_get_json', get):
            self.assertEqual(geocoding.search('a'), [])
            results = geocoding.search('Phạm Văn Bạch')
        self.assertEqual(results[0]['address'], 'Cầu Giấy, Hà Nội')
        self.assertEqual(results[0]['district'], 'Cầu Giấy')

    def test_everything_down_returns_empty_lists(self):
        get, _ = fake_get({'photon.komoot.io': OSError('x'), 'geocode.arcgis.com': OSError('y'), 'nominatim': OSError('z')})
        with mock.patch.object(geocoding, '_get_json', get):
            self.assertEqual(geocoding.search('Hồ Gươm'), [])
            self.assertEqual(geocoding.reverse(21.0285, 105.8542)['title'], '')

    def test_reverse_prefers_street_over_street_furniture(self):
        get, _ = fake_get({'nominatim.openstreetmap.org': NOMINATIM})
        with mock.patch.object(geocoding, '_get_json', get):
            place = geocoding.reverse(21.0241, 105.7902)
        self.assertEqual(place['title'], '2 Phố Phạm Văn Bạch')
        self.assertEqual(place['district'], 'Cầu Giấy')
        self.assertEqual(place['address'], 'Kẻ Cót, Phường Cầu Giấy, Hà Nội')

    def test_reverse_uses_arcgis_when_nominatim_budget_is_taken(self):
        cache.add('geo:nominatim:busy', 1, 5)
        arcgis = {'address': {'Address': '144 Xuân Thủy', 'PlaceName': '', 'District': 'Quận Cầu Giấy', 'City': 'Hà Nội'}}
        get, calls = fake_get({'geocode.arcgis.com': arcgis})
        with mock.patch.object(geocoding, '_get_json', get):
            place = geocoding.reverse(21.0381, 105.7826)
        self.assertEqual(place['title'], '144 Xuân Thủy')
        self.assertEqual(place['district'], 'Cầu Giấy')
        self.assertFalse(any('nominatim' in url for url in calls))


class GeoEndpointTests(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def test_search_and_reverse_endpoints(self):
        with mock.patch.object(geocoding, 'search', return_value=[{'name': 'X'}]) as search:
            data = self.client.get(reverse('geo_search'), {'q': 'Hồ Gươm', 'lat': '21.03', 'lng': 'abc'}).json()
        self.assertEqual(data['results'], [{'name': 'X'}])
        search.assert_called_once_with('Hồ Gươm', None, None)
        with mock.patch.object(geocoding, 'reverse', return_value={'title': 'Phố Huế'}):
            self.assertEqual(self.client.get(reverse('geo_reverse'), {'lat': '21.01', 'lng': '105.85'}).json()['title'], 'Phố Huế')
        self.assertEqual(self.client.get(reverse('geo_reverse'), {'lat': '200', 'lng': '105'}).status_code, 400)
        self.assertEqual(self.client.get(reverse('geo_reverse'), {'lat': 'nan', 'lng': '105'}).status_code, 400)

    def test_rate_limit(self):
        with mock.patch.object(geocoding, 'search', return_value=[]):
            codes = [self.client.get(reverse('geo_search'), {'q': 'abc'}).status_code for _ in range(62)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(codes[0], 200)


class HeaderLabelTests(BusinessCase):
    def test_header_shows_picked_address_escaped(self):
        self.client.cookies[COOKIE] = '21.024_105.790'
        self.client.cookies[LABEL_COOKIE] = quote('Phố Phạm Văn Bạch, Cầu Giấy <b>')
        page = self.client.get('/')
        self.assertContains(page, 'Phố Phạm Văn Bạch, Cầu Giấy &lt;b&gt;')
        self.assertNotContains(page, 'Cầu Giấy <b>')

    def test_label_without_position_is_ignored(self):
        self.client.cookies[LABEL_COOKIE] = quote('Somewhere')
        page = self.client.get('/')
        self.assertNotContains(page, 'Somewhere')
        self.assertContains(page, 'Chọn địa chỉ giao hàng')

    def test_saved_addresses_reach_the_picker_for_customers_only(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get('/'), 'id="savedPlaces"')
        self.client.force_login(self.users['admin'])
        self.assertNotContains(self.client.get('/'), 'id="savedPlaces"')


class AddressBookMapTests(BusinessCase):
    def test_coordinates_are_hidden_fields_filled_by_the_map(self):
        self.client.force_login(self.customer)
        page = self.client.get(reverse('addresses'))
        self.assertContains(page, 'data-address-picker')
        self.assertContains(page, 'type="hidden" name="latitude"')
        self.assertNotContains(page, 'type="number" name="latitude"')
        response = self.client.post(reverse('addresses'), {
            'label': 'Công ty', 'recipient': 'Khách', 'phone': '0912345678', 'street': '144 Xuân Thủy', 'district': 'Cầu Giấy',
            'latitude': '21.0381000', 'longitude': '105.7826000'})
        self.assertRedirects(response, reverse('addresses'))
        address = self.customer.addresses.get(label='Công ty')
        self.assertEqual(str(address.latitude), '21.0381000')
        page = self.client.get(reverse('addresses'))
        self.assertContains(page, 'mlat=21.0381000&amp;mlon=105.7826000')  # coordinates are not localised with a comma
