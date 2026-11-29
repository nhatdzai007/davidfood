"""Save real eateries around the default location to apps/catalog/data/real_places_greenwich.json.

The public OpenStreetMap servers (Overpass, Photon) are free, shared and sometimes overloaded or unreachable; with a
snapshot in the project the "Quanh đây" map, the chat and import_real_restaurants keep working offline.

A wide area (--radius above about 1.5 cells) is fetched cell by cell and saved after EVERY cell, merged with what the
file already holds; cells already covered are skipped. So a run cut short by a flaky server still keeps its progress,
and running the command again later only fills the gaps:

    python manage.py snapshot_real_places                                   # 2.5 km around the campus
    python manage.py snapshot_real_places --radius 7000 --retry-minutes 60  # most of inner Hà Nội, resumable

Data: © OpenStreetMap contributors, available under the Open Database License (ODbL).
"""
import json
import math
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.catalog import nearby

KEEP = ('id', 'name', 'kind', 'kind_label', 'cuisines', 'cuisine_label', 'lat', 'lng', 'address', 'district', 'street',
        'opening_hours', 'phone', 'website', 'osm_url')


class Command(BaseCommand):
    help = 'Lưu snapshot quán ăn thực tế (OpenStreetMap) quanh ĐH Greenwich Hà Nội để dùng khi mất mạng.'

    def add_arguments(self, parser):
        parser.add_argument('--radius', type=int, default=2500, help='Bán kính (m), mặc định 2500')
        parser.add_argument('--retry-minutes', type=int, default=0, help='Thử lại trong bao nhiêu phút nếu máy chủ OSM lỗi')
        parser.add_argument('--interval', type=int, default=120, help='Giây chờ giữa các lần thử lại')
        parser.add_argument('--cell', type=int, default=2500, help='Vùng rộng được lấy theo từng ô bán kính này (m)')
        parser.add_argument('--fresh', action='store_true', help='Bỏ dữ liệu cũ, lấy lại từ đầu')

    def fetch(self, lat, lng, radius):
        try:
            places = [p for p in (nearby._place(e, lat, lng) for e in nearby._overpass(lat, lng, radius)) if p]
            if places:
                return places, 'Overpass API'
        except ConnectionError as error:
            self.stdout.write(f'  Overpass lỗi: {error}')
        try:
            return nearby.photon_places(lat, lng, radius, polite=True), 'Photon (komoot)'
        except ConnectionError as error:
            self.stdout.write(f'  Photon lỗi: {error}')
        return None, None

    # ------------------------------------------------------------------ the file
    def load(self, home, fresh):
        snapshot = None if fresh else nearby.load_snapshot()
        if not snapshot:
            return {'center': {'lat': home['lat'], 'lng': home['lng'], 'name': home['name'], 'address': home['address']},
                    'radius': 0, 'areas': [], 'places': []}
        snapshot = json.loads(json.dumps(snapshot))   # the cached copy must not be changed in place
        if not snapshot.get('areas'):                 # older file: one circle
            snapshot['areas'] = [{'lat': snapshot['center']['lat'], 'lng': snapshot['center']['lng'], 'radius': snapshot['radius'],
                                  'fetched_at': snapshot.get('fetched_at', ''), 'source': snapshot.get('source', '')}]
        return snapshot

    def save(self, snapshot, home):
        center = snapshot['center']
        for p in snapshot['places']:
            p['_d'] = nearby.haversine(center['lat'], center['lng'], p['lat'], p['lng'])
        snapshot['places'] = [{k: p.get(k, '') for k in KEEP} for p in sorted(snapshot['places'], key=lambda p: p['_d'])]
        # `radius`: the largest circle around the centre that is fully covered, for older readers of the file
        snapshot['radius'] = max([int(a['radius'] - nearby.haversine(center['lat'], center['lng'], a['lat'], a['lng']) * 1000)
                                  for a in snapshot['areas']] + [0])
        snapshot['fetched_at'] = timezone.now().isoformat(timespec='seconds')
        snapshot['source'] = ' + '.join(sorted({a['source'] for a in snapshot['areas'] if a.get('source')}))
        snapshot['attribution'] = '© OpenStreetMap contributors – Open Database License (ODbL)'
        nearby.SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        nearby.SNAPSHOT_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding='utf-8')

    def add(self, snapshot, lat, lng, radius, places, source):
        known = {p['id'] for p in snapshot['places']}
        snapshot['places'] += [p for p in places if p['id'] not in known]
        snapshot['areas'].append({'lat': round(lat, 6), 'lng': round(lng, 6), 'radius': radius, 'source': source,
                                  'fetched_at': timezone.now().isoformat(timespec='seconds')})

    @staticmethod
    def covered(snapshot, lat, lng, radius):
        return any(nearby.haversine(lat, lng, a['lat'], a['lng']) * 1000 + radius <= a['radius'] + 1 for a in snapshot['areas'])

    # ------------------------------------------------------------------ run
    def cells(self, home, radius, cell):
        if radius <= cell * 1.5:
            return [(home['lat'], home['lng'], radius)]
        step = cell * 1.4                      # neighbouring circles overlap, so no gap is left between them
        n = int(radius // step)
        grid = sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if math.hypot(i, j) * step <= radius),
                      key=lambda c: math.hypot(*c))
        return [(home['lat'] + i * step / 111320, home['lng'] + j * step / (111320 * math.cos(math.radians(home['lat']))), cell)
                for i, j in grid]

    def handle(self, *args, **options):
        home = settings.DEFAULT_LOCATION
        snapshot = self.load(home, options['fresh'])
        todo = [c for c in self.cells(home, options['radius'], options['cell']) if not self.covered(snapshot, *c)]
        total = len(todo)
        if not todo:
            self.stdout.write(self.style.SUCCESS(f'Vùng {options["radius"]} m đã có đủ trong snapshot ({len(snapshot["places"])} quán).'))
            return
        deadline, attempt, added = time.monotonic() + options['retry_minutes'] * 60, 0, 0
        while todo:
            attempt += 1
            self.stdout.write(f'Lần thử {attempt}: còn {len(todo)}/{total} ô quanh {home["name"]} (bán kính {options["radius"]} m)…')
            left = []
            for lat, lng, radius in todo:
                places, source = self.fetch(lat, lng, radius)
                if not places:
                    left.append((lat, lng, radius))
                    continue
                self.add(snapshot, lat, lng, radius, places, source)
                self.save(snapshot, home)                     # keep the progress even if the next cell fails
                added += 1
                self.stdout.write(f'  + ô ({lat:.4f}, {lng:.4f}): {len(places)} quán, tổng {len(snapshot["places"])}')
            todo = left
            if not todo or time.monotonic() + options['interval'] > deadline:
                break
            self.stdout.write(f'  Chờ {options["interval"]} giây rồi thử lại các ô còn thiếu…')
            time.sleep(options['interval'])
        if not added:
            raise CommandError('Chưa kết nối được máy chủ OpenStreetMap. Thử lại sau hoặc dùng --retry-minutes.')
        message = f'Đã lưu {len(snapshot["places"])} quán ({added}/{total} ô mới) vào {nearby.SNAPSHOT_PATH}'
        if todo:
            message += f'. Còn {len(todo)} ô chưa lấy được: chạy lại lệnh sau để lấy tiếp.'
        self.stdout.write(self.style.SUCCESS(message))
