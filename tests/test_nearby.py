import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.catalog import nearby
from apps.catalog.models import Dish, OpeningHour, Restaurant

FAKE = [
    {'type': 'node', 'id': 1, 'lat': 10.7801, 'lon': 106.7008, 'tags': {'amenity': 'fast_food', 'name': 'KFC', 'cuisine': 'fried_chicken'}},
    {'type': 'way', 'id': 2, 'center': {'lat': 10.7772, 'lon': 106.7012}, 'tags': {'amenity': 'restaurant', 'name': 'Phở 2000', 'cuisine': 'vietnamese'}},
    {'type': 'way', 'id': 3, 'tags': {'amenity': 'cafe', 'name': 'Không có tọa độ'}},
]
HOME = settings.DEFAULT_LOCATION
REAL_OVERPASS = nearby._overpass  # before OfflineMixin replaces it


def cell_key(lat, lng, radius):
    clat, clng = nearby._cell(lat, lng)
    return f"nearby:osm:{clat:.3f}:{clng:.3f}:{next(b for b in nearby.BUCKETS if radius <= b)}"


def photon_feature(name, kind, lat, lng, osm_id, street='Dương Đình Nghệ', number='68', district='Cầu Giấy'):
    return {'geometry': {'coordinates': [lng, lat]}, 'properties': {
        'name': name, 'osm_value': kind, 'osm_type': 'N', 'osm_id': osm_id, 'street': street, 'housenumber': number,
        'district': district, 'city': 'Hà Nội'}}


PHOTON = [photon_feature('Nhà hàng Samwon', 'restaurant', 21.0223566, 105.7883168, 11),
          photon_feature('Phở Tứ Hải 3', 'restaurant', 21.0262, 105.7911, 12, street='Nguyễn Như Uyên', number=None, district='Yên Hoà'),
          photon_feature('Highlands Coffee', 'cafe', 21.0250, 105.7899, 13),
          photon_feature('Quán quá xa', 'restaurant', 21.1000, 105.9000, 14),
          photon_feature('Hiệu thuốc', 'pharmacy', 21.0245, 105.7905, 15)]


class OfflineMixin:
    """No test ever reaches the network: Overpass and Photon are mocked, the snapshot points to a temp file."""
    def setUp(self):
        super().setUp()
        cache.clear()
        self.tmp = tempfile.TemporaryDirectory()
        patches = [mock.patch.object(nearby, '_overpass', side_effect=ConnectionError('offline')),
                   mock.patch.object(nearby, '_photon_search', side_effect=OSError('offline')),
                   mock.patch.object(nearby, 'SNAPSHOT_PATH', Path(self.tmp.name) / 'snapshot.json')]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)


class NearbyTests(OfflineMixin, TestCase):
    def test_places_sorted_by_distance_and_suggest_dishes(self):
        with mock.patch.object(nearby, '_overpass', return_value=FAKE):
            data = self.client.get('/api/quanh-day/', {'lat': 10.7769, 'lng': 106.7009, 'radius': 800}).json()
        self.assertEqual([p['name'] for p in data['places']], ['Phở 2000', 'KFC'])
        self.assertEqual(data['suggestions'][0]['place'], 'Phở 2000')

    def test_photon_fallback_when_overpass_is_down(self):
        with mock.patch.object(nearby, '_photon_search', return_value=PHOTON) as photon:
            places = nearby.real_places(HOME['lat'], HOME['lng'], 1500)
        self.assertEqual({p['name'] for p in places}, {'Nhà hàng Samwon', 'Phở Tứ Hải 3', 'Highlands Coffee'})  # far & non-food dropped
        samwon = next(p for p in places if p['name'] == 'Nhà hàng Samwon')
        self.assertEqual((samwon['cuisine_label'], samwon['address']), ('Hàn Quốc', '68 Dương Đình Nghệ, Cầu Giấy, Hà Nội'))
        self.assertEqual(samwon['osm_url'], 'https://www.openstreetmap.org/node/11')
        self.assertTrue(photon.called)

    def test_failed_overpass_is_skipped_for_a_while(self):
        with mock.patch.object(nearby, '_photon_search', return_value=PHOTON):
            nearby.real_places(HOME['lat'], HOME['lng'], 1500)
            cache.delete(cell_key(HOME['lat'], HOME['lng'], 1000))
            with mock.patch.object(nearby, '_overpass') as overpass:
                nearby.real_places(HOME['lat'], HOME['lng'], 1000)
        overpass.assert_not_called()

    def test_serves_stale_copy_when_everything_is_down(self):
        with mock.patch.object(nearby, '_overpass', return_value=FAKE):
            nearby.real_places(10.7769, 106.7009, 800)
        cache.delete(cell_key(10.7769, 106.7009, 800))
        cache.delete('nearby:overpass-down')
        self.assertEqual(len(nearby.real_places(10.7769, 106.7009, 800)), 2)

    def test_snapshot_used_offline_only_inside_its_area(self):
        nearby.SNAPSHOT_PATH.write_text(json.dumps({'center': {'lat': HOME['lat'], 'lng': HOME['lng']}, 'radius': 2500,
            'fetched_at': '2026-11-12T10:00:00+07:00', 'places': [
                {'id': 'node/11', 'name': 'Nhà hàng Samwon', 'kind': 'restaurant', 'kind_label': 'Nhà hàng', 'cuisines': ['korean'],
                 'cuisine_label': 'Hàn Quốc', 'lat': 21.0223566, 'lng': 105.7883168, 'address': '68 Dương Đình Nghệ', 'osm_url': ''}]}),
            encoding='utf-8')
        places = nearby.real_places(HOME['lat'], HOME['lng'], 1500)
        self.assertEqual(places[0]['name'], 'Nhà hàng Samwon')
        self.assertEqual(places[0]['from_snapshot'], '2026-11-12T10:00:00+07:00')
        with self.assertRaises(ConnectionError):
            nearby.real_places(10.7769, 106.7009, 1500)  # Saigon is not covered by the Hanoi snapshot

    def test_reports_error_without_crashing(self):
        response = self.client.get('/api/quanh-day/', {'lat': 10.7769, 'lng': 106.7009})
        self.assertEqual(response.status_code, 200)
        self.assertIn('error', response.json())

    def test_rejects_invalid_coordinates(self):
        self.assertEqual(self.client.get('/api/quanh-day/', {'lat': 'abc', 'lng': 1}).status_code, 400)
        self.assertEqual(self.client.get('/api/quanh-day/', {'lat': 95, 'lng': 1}).status_code, 400)

    def test_cuisine_guessed_from_name(self):
        cases = {'Phở Thìn': ['pho'], 'Bánh mì Pate': ['sandwich'], 'Quán bún chả': ['vietnamese'], 'KFC Duy Tân': ['fried_chicken'],
                 'Highlands Coffee': ['coffee_shop'], 'Lẩu Bà Téo': ['hotpot'], 'Nhà hàng Hà Đăng': []}
        for name, expected in cases.items():
            self.assertEqual(nearby.cuisines_from_name(name), expected, name)

    def test_map_page_locates_the_visitor_without_a_fixed_default(self):
        page = self.client.get('/ban-do-quanh-day/')
        self.assertContains(page, 'id="nearbyMap"')
        self.assertContains(page, 'Cho phép truy cập vị trí')
        self.assertContains(page, 'data-unavailable')
        # the start view is only for picking a point by hand: Hà Nội city view, never ĐH Greenwich as "your location"
        self.assertContains(page, 'data-lat="21.0285"')
        self.assertNotContains(page, f'data-lat="{HOME["lat"]}"')


class ImportRealRestaurantsTests(OfflineMixin, TestCase):
    def places(self):
        with mock.patch.object(nearby, '_photon_search', return_value=PHOTON):
            return nearby.photon_places(HOME['lat'], HOME['lng'], 1500)

    def run_import(self, *args):
        out = StringIO()
        places = self.places()
        with mock.patch.object(nearby, 'real_places', return_value=places):
            call_command('import_real_restaurants', *args, stdout=out)
        return out.getvalue()

    def test_imports_real_places_as_listing_only(self):
        self.run_import()
        samwon = Restaurant.objects.get(name='Nhà hàng Samwon')
        self.assertEqual((samwon.source, samwon.accepting_orders, samwon.cuisine, samwon.district), ('osm', False, 'Hàn Quốc', 'Cầu Giấy'))
        self.assertEqual(samwon.osm_url, 'https://www.openstreetmap.org/node/11')
        self.assertIn('OpenStreetMap', samwon.description)
        self.assertEqual(float(samwon.latitude), 21.0223566)
        self.assertFalse(samwon.is_open)
        # no invented menu, prices or opening hours
        self.assertFalse(Dish.objects.exists())
        self.assertFalse(OpeningHour.objects.exists())
        self.assertEqual(Restaurant.objects.get(name='Phở Tứ Hải 3').district, 'Yên Hòa')

    def test_detail_page_shows_badge_and_no_ordering(self):
        self.run_import()
        samwon = Restaurant.objects.get(name='Nhà hàng Samwon')
        page = self.client.get(f'/nha-hang/{samwon.slug}/')
        self.assertContains(page, 'chưa hợp tác với DavidFood')
        self.assertContains(page, 'OpenStreetMap contributors')
        self.assertContains(page, 'google.com/maps/dir/?api=1&destination=21.0223566,105.7883168')
        self.assertNotContains(page, 'Thực đơn nhà hàng')
        self.assertContains(self.client.get('/nha-hang/'), 'Quán thực tế · chưa hợp tác')

    def test_slug_fits_and_district_is_normalised(self):
        from apps.core.management.commands.import_real_restaurants import area_of, slug_for
        slug = slug_for({'id': 'way/123456789012', 'name': 'Nhà hàng có cái tên rất là dài dài dài dài dài dài dài dài'})
        self.assertLessEqual(len(slug), 50)
        self.assertTrue(slug.endswith('-w123456789012'))
        self.assertNotEqual(slug_for({'id': 'node/5', 'name': 'A'}), slug_for({'id': 'way/5', 'name': 'A'}))
        self.assertEqual(area_of('Phường Yên Hoà'), 'Yên Hòa')
        self.assertEqual(area_of('Quận Cầu Giấy'), 'Cầu Giấy')
        self.assertEqual(area_of('Quận Hoàn Kiếm'), HOME['district'])
        self.assertEqual(area_of(''), HOME['district'])

    def test_import_is_idempotent(self):
        self.run_import()
        count = Restaurant.objects.count()
        self.run_import()
        self.assertEqual(Restaurant.objects.count(), count)

    def test_dry_run_writes_nothing(self):
        output = self.run_import('--dry-run')
        self.assertIn('Nhà hàng Samwon', output)
        self.assertFalse(Restaurant.objects.exists())

    def demo_data(self):
        from decimal import Decimal
        from apps.accounts.models import User
        from apps.commerce.models import Order
        owner = User.objects.create_user(username='nh@davidfood.local', email='nh@davidfood.local', password='x', full_name='Chủ',
                                         phone='0911000001', role='restaurant', approval='approved')
        customer = User.objects.create_user(username='kh@davidfood.local', email='kh@davidfood.local', password='x', full_name='Khách',
                                            phone='0911000002', role='customer')
        old = Restaurant.objects.create(owner=owner, name='Cơm Sài Gòn', slug='com-sai-gon', description='d', address='Quận 1',
                                        district='Quận 1', phone='0911000001', image='x', latitude='10.7769', longitude='106.7009', approved=True)
        order = Order.objects.create(code='FHDEMO00001', customer=customer, restaurant=old, recipient='Khách', phone='0911000002',
                                     address='Quận 1', district='Quận 1', latitude=Decimal('10.7769'), longitude=Decimal('106.7009'),
                                     subtotal=100000, delivery_fee=15000, total=115000)
        return old, order

    def test_relocate_demo_moves_saigon_seed_data_to_hanoi(self):
        old, order = self.demo_data()
        self.run_import('--relocate-demo')
        old.refresh_from_db(); order.refresh_from_db()
        self.assertGreater(float(old.latitude), 21)
        self.assertIn('Hà Nội', old.address)
        self.assertEqual((float(order.latitude), order.district), (HOME['lat'], HOME['district']))

    def test_relocate_runs_even_when_osm_is_unreachable(self):
        old, _ = self.demo_data()
        with self.assertRaises(CommandError):
            call_command('import_real_restaurants', '--relocate-demo', stdout=StringIO())
        old.refresh_from_db()
        self.assertGreater(float(old.latitude), 21)


class NearbyCachingTests(OfflineMixin, TestCase):
    def test_nearby_viewers_and_radii_share_one_upstream_request(self):
        with mock.patch.object(nearby, '_overpass', return_value=FAKE) as overpass:
            a = nearby.real_places(10.7769, 106.7009, 800)
            b = nearby.real_places(10.7770, 106.7010, 1500)
        self.assertEqual(overpass.call_count, 1)
        self.assertEqual(len(a), len(b))
        self.assertNotEqual(a[0]['distance'], None)

    def test_overpass_error_remark_counts_as_failure(self):
        body = json.dumps({'elements': FAKE[:1], 'remark': 'runtime error: Query timed out'}).encode()
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = body
        with mock.patch('urllib.request.urlopen', return_value=response) as urlopen:
            with self.assertRaises(ConnectionError):
                REAL_OVERPASS(10.7769, 106.7009, 800)
        self.assertEqual(urlopen.call_count, len(nearby.OVERPASS_URLS))  # every mirror tried, none trusted

    def test_partial_photon_answer_is_not_kept_as_stale_copy(self):
        calls = iter(range(100))
        def flaky(*args):
            if next(calls) % 2:
                raise OSError('503')
            return PHOTON
        with mock.patch.object(nearby, '_photon_search', side_effect=flaky):
            places = nearby.real_places(HOME['lat'], HOME['lng'], 1500)
        self.assertTrue(places)
        self.assertIsNone(cache.get('stale:' + cell_key(HOME['lat'], HOME['lng'], 1500)))

    def test_photon_breaker_trips_on_first_overload(self):
        from urllib.error import HTTPError
        error = HTTPError(nearby.PHOTON_URL, 503, 'busy', {}, None)
        with mock.patch.object(nearby, 'PHOTON_WORKERS', 1), mock.patch.object(nearby, '_photon_search', side_effect=error) as photon:
            with self.assertRaises(ConnectionError):
                nearby.real_places(HOME['lat'], HOME['lng'], 1500)
        self.assertEqual(photon.call_count, 1)
        self.assertTrue(cache.get('nearby:photon-down'))

    def test_upstream_budget_falls_back_to_snapshot_or_error(self):
        cache.set('nearby:upstream', nearby.UPSTREAM_PER_MINUTE, 60)
        with mock.patch.object(nearby, '_overpass', return_value=FAKE) as overpass:
            with self.assertRaises(ConnectionError):
                nearby.real_places(10.7769, 106.7009, 800)
        overpass.assert_not_called()

    def test_api_rate_limit_per_ip(self):
        cache.set('nearby:hits:127.0.0.1', 30, 60)
        self.assertEqual(self.client.get('/api/quanh-day/', {'lat': 10.7769, 'lng': 106.7009}).status_code, 429)


class ChatNearbyOutageTests(OfflineMixin, TestCase):
    def test_free_assistant_says_the_map_servers_are_down(self):
        from django.contrib.auth.models import AnonymousUser
        from apps.intelligence.chat_rules import answer
        text, actions = answer(AnonymousUser(), 'quanh đây có quán nào ngon?', location=(10.7769, 106.7009))
        self.assertIn('không kết nối được máy chủ bản đồ', text)
        self.assertNotIn('Chia sẻ vị trí', text)
        self.assertEqual(actions, [])


class WideSnapshotTests(OfflineMixin, TestCase):
    """A wide snapshot is saved cell by cell, so a flaky server never loses the progress already made."""
    def place(self, n, lat, lng):
        return {'id': f'node/{n}', 'name': f'Quán {n}', 'kind': 'restaurant', 'kind_label': 'Nhà hàng', 'cuisines': [],
                'cuisine_label': '', 'lat': lat, 'lng': lng, 'distance': 0, 'address': '', 'district': ''}

    def test_partial_run_is_kept_and_resumed(self):
        from apps.core.management.commands.snapshot_real_places import Command
        calls = []

        def flaky(self_, lat, lng, radius):        # every other cell fails on the first run
            calls.append((lat, lng))
            if len(calls) % 2 == 0:
                return None, None
            return [self.place(len(calls), lat, lng)], 'Photon (komoot)'

        with mock.patch.object(Command, 'fetch', flaky):
            call_command('snapshot_real_places', '--radius', '6000', stdout=StringIO())
        first = json.loads(nearby.SNAPSHOT_PATH.read_text(encoding='utf-8'))
        done, total = len(first['areas']), len(calls)
        self.assertTrue(0 < done < total)           # saved although some cells failed
        self.assertEqual(len(first['places']), done)

        calls.clear()
        with mock.patch.object(Command, 'fetch', lambda s, lat, lng, r: ([self.place(f'b{lat:.4f}{lng:.4f}', lat, lng)], 'Overpass API')):
            call_command('snapshot_real_places', '--radius', '6000', stdout=StringIO())
        second = json.loads(nearby.SNAPSHOT_PATH.read_text(encoding='utf-8'))
        self.assertEqual(len(second['areas']), total)                   # only the missing cells were fetched again
        far = second['areas'][-1]
        places = nearby.snapshot_places(far['lat'], far['lng'], 1000)
        self.assertTrue(places)                                          # a far cell is served from the snapshot
        self.assertTrue(nearby.snapshot_places(HOME['lat'], HOME['lng'], 1000))
        self.assertIsNone(nearby.snapshot_places(10.7769, 106.7009, 1000))   # outside every cell

    def test_already_covered_area_is_not_fetched_again(self):
        from apps.core.management.commands.snapshot_real_places import Command
        with mock.patch.object(Command, 'fetch', return_value=([self.place(1, HOME['lat'], HOME['lng'])], 'Overpass API')):
            call_command('snapshot_real_places', stdout=StringIO())
        with mock.patch.object(Command, 'fetch') as fetch:
            out = StringIO()
            call_command('snapshot_real_places', stdout=out)
        fetch.assert_not_called()
        self.assertIn('đã có đủ', out.getvalue())
