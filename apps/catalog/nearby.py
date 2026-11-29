"""Nearby real-world eateries from OpenStreetMap (Overpass API, Photon as fallback) plus DavidFood dishes that deliver to the viewer."""
import json
import logging
import os
import re
import time
import unicodedata
from pathlib import Path
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from math import cos, radians
from urllib.error import HTTPError

from django.core.cache import cache
from django.urls import reverse

from apps.commerce.services import haversine
from .models import Dish, Restaurant

logger = logging.getLogger(__name__)
OVERPASS_URLS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter',
                 'https://overpass.kumi.systems/api/interpreter']
# OSM services ask for an identifying User-Agent; set OSM_USER_AGENT (e.g. with a project URL) when deploying.
USER_AGENT = os.environ.get('OSM_USER_AGENT', 'DavidFood-DoAnTotNghiep/1.0 (student project)')
KINDS = {'restaurant': 'Nhà hàng', 'fast_food': 'Ăn nhanh', 'cafe': 'Cà phê', 'food_court': 'Khu ẩm thực', 'ice_cream': 'Kem & tráng miệng'}
CACHE_SECONDS = 600
STALE_SECONDS = 86400
MAX_PLACES = 60
# Raw results are cached per ~200 m cell at a fixed bucket radius, so nearby viewers and different radius choices share
# one upstream request; distances are then computed for each viewer.
CELL = 0.002
BUCKETS = (2000, 5000)
CELL_MARGIN = 200          # m: covers the gap between the cell centre and the viewer
RAW_LIMIT = 400
UPSTREAM_PER_MINUTE = 20   # all visitors together, to stay polite with the free OSM services
OVERPASS_DEADLINE = 12     # s for all mirrors together
PHOTON_DEADLINE = 15

# OSM `cuisine` tag -> (nhãn tiếng Việt, món gợi ý thường có ở loại quán đó)
CUISINES = {
    'vietnamese': ('Món Việt', ['Phở bò', 'Cơm tấm sườn', 'Bún chả', 'Bánh mì thịt']),
    'noodle': ('Món nước', ['Phở bò', 'Hủ tiếu Nam Vang', 'Bún bò Huế']),
    'pho': ('Phở', ['Phở bò tái', 'Phở gà']),
    'rice': ('Cơm', ['Cơm tấm sườn bì chả', 'Cơm gà xối mỡ']),
    'seafood': ('Hải sản', ['Ốc len xào dừa', 'Tôm nướng muối ớt', 'Lẩu hải sản']),
    'hotpot': ('Lẩu', ['Lẩu Thái', 'Lẩu nấm']),
    'barbecue': ('Nướng', ['Ba chỉ nướng', 'Bò nướng lá lốt']),
    'bbq': ('Nướng', ['Ba chỉ nướng', 'Bò nướng lá lốt']),
    'korean': ('Hàn Quốc', ['Tokbokki', 'Cơm trộn bibimbap', 'Gà rán Hàn Quốc']),
    'japanese': ('Nhật Bản', ['Sushi', 'Ramen', 'Cơm cà ri Nhật']),
    'sushi': ('Sushi', ['Sushi cá hồi', 'Sashimi']),
    'ramen': ('Ramen', ['Ramen tonkotsu']),
    'chinese': ('Trung Hoa', ['Dimsum', 'Mì vịt tiềm', 'Cơm chiên Dương Châu']),
    'thai': ('Thái Lan', ['Tom yum', 'Pad thai']),
    'indian': ('Ấn Độ', ['Cà ri gà', 'Bánh naan']),
    'italian': ('Ý', ['Mì Ý sốt bò bằm', 'Pizza']),
    'pizza': ('Pizza', ['Pizza hải sản', 'Pizza phô mai']),
    'burger': ('Burger', ['Burger bò', 'Khoai tây chiên']),
    'chicken': ('Gà rán', ['Gà rán giòn', 'Burger gà']),
    'fried_chicken': ('Gà rán', ['Gà rán giòn', 'Burger gà']),
    'sandwich': ('Bánh mì', ['Bánh mì thịt', 'Sandwich']),
    'vegetarian': ('Món chay', ['Cơm chay', 'Bún chay', 'Đậu hũ sốt nấm']),
    'vegan': ('Món chay', ['Cơm chay', 'Salad rau củ']),
    'coffee_shop': ('Cà phê', ['Cà phê sữa đá', 'Bạc xỉu']),
    'bubble_tea': ('Trà sữa', ['Trà sữa trân châu', 'Trà đào']),
    'tea': ('Trà', ['Trà đào cam sả', 'Trà sữa']),
    'dessert': ('Tráng miệng', ['Chè thập cẩm', 'Bánh flan']),
    'ice_cream': ('Kem', ['Kem dừa', 'Kem que']),
    'cake': ('Bánh ngọt', ['Bánh kem', 'Croissant']),
    'french': ('Pháp', ['Bò sốt vang', 'Bánh mì bơ tỏi']),
    'american': ('Âu Mỹ', ['Bít tết', 'Burger bò']),
    'steak_house': ('Bít tết', ['Bít tết bò Úc']),
}
KIND_FALLBACK = {'cafe': 'coffee_shop', 'ice_cream': 'ice_cream', 'fast_food': 'burger', 'restaurant': 'vietnamese', 'food_court': 'vietnamese'}


def _query(lat, lng, radius):
    kinds = '|'.join(KINDS)
    return f'[out:json][timeout:10];nwr["amenity"~"^({kinds})$"]["name"](around:{radius},{lat},{lng});out center tags {RAW_LIMIT};'


def _overpass(lat, lng, radius):
    body = urllib.parse.urlencode({'data': _query(lat, lng, radius)}).encode()
    last_error, deadline = None, time.monotonic() + OVERPASS_DEADLINE
    for url in OVERPASS_URLS:
        left = deadline - time.monotonic()
        if left < 2:
            break
        try:
            request = urllib.request.Request(url, data=body, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(request, timeout=min(8, left)) as response:
                data = json.loads(response.read().decode('utf-8'))
            if 'error' in data.get('remark', '').lower():  # server-side timeout/out of memory: the list is partial
                raise ValueError(data['remark'][:200])
            return data['elements']
        except Exception as error:  # Try the next mirror; the caller reports failure if all are down.
            last_error = error
            logger.warning('Overpass %s failed: %s', url, error)
    raise ConnectionError(last_error or 'Overpass deadline exceeded')


def _address(tags):
    street = ' '.join(filter(None, [tags.get('addr:housenumber'), tags.get('addr:street')]))
    return ', '.join(filter(None, [street, tags.get('addr:district') or tags.get('addr:subdistrict'), tags.get('addr:city')]))


def _place(element, lat=None, lng=None):
    tags = element.get('tags', {})
    point = element.get('center') or element
    if 'lat' not in point or not tags.get('name'):
        return None
    kind = tags.get('amenity')
    cuisines = [c.strip().lower() for c in tags.get('cuisine', '').split(';') if c.strip()]
    return {'id': f"{element['type']}/{element['id']}", 'name': tags.get('name:vi') or tags['name'], 'kind': kind,
            'kind_label': KINDS.get(kind, 'Quán ăn'), 'cuisines': cuisines,
            'cuisine_label': ', '.join(CUISINES[c][0] for c in cuisines if c in CUISINES) or tags.get('cuisine', ''),
            'lat': point['lat'], 'lng': point['lon'],
            'distance': round(haversine(lat, lng, point['lat'], point['lon']), 2) if lat is not None else None,
            'address': _address(tags), 'district': tags.get('addr:district') or tags.get('addr:subdistrict', ''),
            'opening_hours': tags.get('opening_hours', ''),
            'phone': tags.get('phone') or tags.get('contact:phone', ''), 'website': tags.get('website') or tags.get('contact:website', ''),
            'osm_url': f"https://www.openstreetmap.org/{element['type']}/{element['id']}"}


# ------------------------------------------------------------------ Photon (OSM search) fallback
PHOTON_URL = 'https://photon.komoot.io/api/'
OSM_TYPES = {'N': 'node', 'W': 'way', 'R': 'relation'}
# Photon has no `cuisine` tag; one search term per likely name keeps coverage high while staying cheap (cached 10 min).
PHOTON_TERMS = {   # kept short: Photon is a free shared service and answers 503 to bursts
    'restaurant': ['quán', 'nhà hàng', 'phở', 'bún', 'cơm', 'lẩu', 'nướng'],
    'fast_food': ['gà', 'bánh mì', 'pizza'],
    'cafe': ['cafe', 'cà phê', 'coffee'],
    'ice_cream': ['kem'],
}
PHOTON_WORKERS = 3
# Name keyword (accent-free) -> OSM-style cuisine, so Photon results get the same labels and dish ideas as Overpass ones.
# Multi-word / specific keywords come first because the first match wins.
NAME_CUISINES = [('banh mi', 'sandwich'), ('bun cha', 'vietnamese'), ('tra sua', 'bubble_tea'), ('ca phe', 'coffee_shop'),
                 ('hai san', 'seafood'), ('han quoc', 'korean'), ('tom hum', 'seafood'),
                 ('pho', 'pho'), ('bun', 'noodle'), ('mien', 'noodle'), ('mi', 'noodle'), ('com', 'rice'),
                 ('lau', 'hotpot'), ('nuong', 'barbecue'), ('bbq', 'barbecue'), ('grill', 'barbecue'), ('kfc', 'fried_chicken'),
                 ('ga ', 'chicken'), ('lotteria', 'burger'), ('burger', 'burger'), ('pizza', 'pizza'), ('sushi', 'sushi'),
                 ('ramen', 'ramen'), ('korea', 'korean'), ('samwon', 'korean'), ('baek', 'korean'), ('kimbap', 'korean'),
                 ('nhat', 'japanese'), ('oc', 'seafood'), ('chay', 'vegetarian'), ('coffee', 'coffee_shop'), ('cafe', 'coffee_shop'),
                 ('kem', 'ice_cream'), ('banh', 'cake'), ('steak', 'steak_house'), ('vit', 'vietnamese'), ('hue', 'vietnamese'),
                 ('bo', 'vietnamese')]


def _plain(text):
    text = unicodedata.normalize('NFD', (text or '').lower().replace('đ', 'd'))
    return ''.join(c for c in text if unicodedata.category(c) != 'Mn')


def cuisines_from_name(name):
    """Whole-word keyword match on the accent-free name; the first match wins (list order puts specific words first)."""
    padded = ' ' + ' '.join(re.findall(r'[a-z0-9]+', _plain(name))) + ' '
    for word, cuisine in NAME_CUISINES:
        if f' {word.strip()} ' in padded:
            return [cuisine]
    return []


def _photon_search(term, kind, bbox, lat, lng):
    query = urllib.parse.urlencode({'q': term, 'osm_tag': f'amenity:{kind}', 'bbox': bbox, 'lat': lat, 'lon': lng, 'limit': 50})
    request = urllib.request.Request(f'{PHOTON_URL}?{query}', headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode('utf-8')).get('features', [])


def photon_places(lat, lng, radius, polite=False):
    """Real eateries around a point from Photon (komoot's OpenStreetMap search). Raises ConnectionError if unreachable."""
    return _photon(lat, lng, radius, polite)[0]


def _photon(lat, lng, radius, polite=False):
    """Returns (places, complete). polite=True sends one request at a time with a pause (bulk jobs such as the snapshot
    command) and ignores the breaker; otherwise the first 429/503 or the deadline stops the remaining searches."""
    dlat = radius / 111_000
    dlng = radius / (111_000 * max(0.2, cos(radians(lat))))
    bbox = f'{lng - dlng},{lat - dlat},{lng + dlng},{lat + dlat}'
    jobs = [(term, kind) for kind, terms in PHOTON_TERMS.items() for term in terms]
    features, failures = [], 0
    if polite:
        results = []
        for job in jobs:
            results.append(_safe_photon(*job, bbox, lat, lng))
            time.sleep(1.5)
    else:
        deadline = time.monotonic() + PHOTON_DEADLINE
        with ThreadPoolExecutor(max_workers=PHOTON_WORKERS) as pool:
            results = list(pool.map(lambda job: _safe_photon(*job, bbox, lat, lng, deadline=deadline), jobs))
    for result in results:
        if result is None:
            failures += 1
        else:
            features.extend(result)
    if failures == len(jobs):
        raise ConnectionError('Photon unreachable')
    places = {}
    for feature in features:
        props, (plng, plat) = feature.get('properties', {}), feature['geometry']['coordinates']
        name, kind = props.get('name'), props.get('osm_value')
        if not name or kind not in KINDS:
            continue
        distance = haversine(lat, lng, plat, plng)
        if distance * 1000 > radius:
            continue
        osm_type = OSM_TYPES.get(props.get('osm_type'), 'node')
        cuisines = cuisines_from_name(name)
        street = ' '.join(filter(None, [props.get('housenumber'), props.get('street')]))
        places[f"{osm_type}/{props.get('osm_id')}"] = {
            'id': f"{osm_type}/{props.get('osm_id')}", 'name': name, 'kind': kind, 'kind_label': KINDS[kind], 'cuisines': cuisines,
            'cuisine_label': ', '.join(dict.fromkeys(CUISINES[c][0] for c in cuisines if c in CUISINES)),
            'lat': plat, 'lng': plng, 'distance': round(distance, 2),
            'address': ', '.join(filter(None, [street, props.get('district'), props.get('city')])),
            'district': props.get('district') or '', 'street': street, 'opening_hours': '', 'phone': '', 'website': '',
            'osm_url': f"https://www.openstreetmap.org/{osm_type}/{props.get('osm_id')}"}
    return sorted(places.values(), key=lambda p: p['distance']), failures == 0


def _safe_photon(term, kind, bbox, lat, lng, deadline=None):
    if deadline is not None and (time.monotonic() > deadline or cache.get('nearby:photon-down')):
        return None  # out of time, or Photon already said it is overloaded: don't add to the burst
    try:
        return _photon_search(term, kind, bbox, lat, lng)
    except Exception as error:
        if deadline is not None and isinstance(error, HTTPError) and error.code in (429, 503):
            cache.set('nearby:photon-down', 1, 300)
        logger.warning('Photon "%s" (%s) failed: %s', term, kind, error)
        return None


# ------------------------------------------------------------------ offline snapshot (real OSM data saved in the project)
SNAPSHOT_PATH = Path(__file__).resolve().parent / 'data' / 'real_places_greenwich.json'


def load_snapshot():
    try:
        return _read_snapshot(str(SNAPSHOT_PATH), SNAPSHOT_PATH.stat().st_mtime_ns)
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=2)
def _read_snapshot(path, mtime_ns):  # re-read only when the file changes
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _within(raw, lat, lng, radius, **extra):
    rows = []
    for p in raw:
        distance = haversine(lat, lng, p['lat'], p['lng'])
        if distance * 1000 <= radius:
            rows.append({**p, 'distance': round(distance, 2), **extra})
    rows.sort(key=lambda p: p['distance'])
    return rows[:MAX_PLACES]


def snapshot_places(lat, lng, radius):
    """Places from the saved snapshot that fall within `radius` of (lat, lng), or None if the snapshot doesn't cover it.
    Only the part of the circle inside the snapshot area can be listed, so `snapshot_partial` says when it is cut off."""
    snapshot = load_snapshot()
    if not snapshot:
        return None
    # `areas`: the circles actually fetched (a wide snapshot is built cell by cell); older files have one centre + radius.
    areas = snapshot.get('areas') or [{**snapshot['center'], 'radius': snapshot['radius']}]
    offsets = [(haversine(lat, lng, a['lat'], a['lng']) * 1000, a['radius']) for a in areas]
    if not any(offset <= area_radius for offset, area_radius in offsets):
        return None
    return _within(snapshot['places'], lat, lng, radius, from_snapshot=snapshot['fetched_at'],
                   snapshot_partial=not any(offset + radius <= area_radius for offset, area_radius in offsets))


def _cell(lat, lng):
    return round(round(lat / CELL) * CELL, 6), round(round(lng / CELL) * CELL, 6)


def real_places(lat, lng, radius):
    """Return real eateries within `radius` m of (lat, lng), nearest first.

    Source order: Overpass (richest tags) -> Photon (same OpenStreetMap data, different servers) -> a day-old cached copy
    -> the snapshot saved in the project (manage.py snapshot_real_places), so the demo area works offline too.
    A failing source is skipped for 5 minutes so visitors don't wait on its timeouts.
    """
    bucket = next((b for b in BUCKETS if radius <= b), BUCKETS[-1])
    clat, clng = _cell(lat, lng)
    key = f'nearby:osm:{clat:.3f}:{clng:.3f}:{bucket}'
    raw = cache.get(key)
    if raw is None:
        raw = _fetch(key, clat, clng, bucket + CELL_MARGIN)
    if raw is not None:
        return _within(raw, lat, lng, radius)
    stale = cache.get('stale:' + key)
    if stale is not None:
        return _within(stale, lat, lng, radius, stale=True)
    places = snapshot_places(lat, lng, radius)
    if places is None:
        raise ConnectionError('No OpenStreetMap source reachable and no snapshot covers this area')
    return places


def _fetch(key, lat, lng, radius):
    """Fetch one cell from the live sources; None if none answered. Only one request per cell goes upstream at a time."""
    if not cache.add('lock:' + key, 1, 30):
        for _ in range(16):  # someone else is fetching this cell: wait briefly for their result
            time.sleep(0.5)
            raw = cache.get(key)
            if raw is not None:
                return raw
        return None
    try:
        cache.add('nearby:upstream', 0, 60)
        try:
            calls = cache.incr('nearby:upstream')
        except ValueError:  # the counter expired between add and incr
            calls = 1
        if calls > UPSTREAM_PER_MINUTE:
            logger.warning('Nearby: upstream budget used up, serving cached/snapshot data')
            return None
        raw, complete = None, False
        if not cache.get('nearby:overpass-down'):
            try:
                raw, complete = [p for p in (_place(e) for e in _overpass(lat, lng, radius)) if p], True
            except ConnectionError:
                cache.set('nearby:overpass-down', 1, 300)
        if raw is None and not cache.get('nearby:photon-down'):
            try:
                raw, complete = _photon(lat, lng, radius)
            except ConnectionError:
                cache.set('nearby:photon-down', 1, 300)
        if raw is None:
            return None
        if complete and raw:  # an empty or partial answer is never kept as the long-lived fallback copy
            cache.set(key, raw, CACHE_SECONDS)
            cache.set('stale:' + key, raw, STALE_SECONDS)
        else:
            cache.set(key, raw, 60)
        return raw
    finally:
        cache.delete('lock:' + key)


def dish_suggestions(places, limit=8):
    """Suggest dishes from the cuisines of nearby real places, closer places weigh more."""
    scores, nearest = Counter(), {}
    for place in places:
        cuisines = [c for c in place['cuisines'] if c in CUISINES] or [KIND_FALLBACK.get(place['kind'], 'vietnamese')]
        for cuisine in cuisines:
            scores[cuisine] += 1 / (0.2 + place['distance'])
            nearest.setdefault(cuisine, place)
    suggestions, seen = [], set()
    for cuisine, _ in scores.most_common():
        label, dishes = CUISINES[cuisine]
        place = nearest[cuisine]
        for name in dishes:
            if name in seen:
                continue
            seen.add(name)
            suggestions.append({'name': name, 'cuisine': label, 'place': place['name'], 'place_id': place['id'], 'distance': place['distance']})
            break
        if len(suggestions) >= limit:
            break
    return suggestions


def foodie_dishes(lat, lng, limit=6):
    """DavidFood dishes whose restaurant delivers to this point (within its service radius)."""
    covered = []
    for restaurant in Restaurant.objects.filter(approved=True, accepting_orders=True):
        distance = haversine(lat, lng, restaurant.latitude, restaurant.longitude)
        if distance <= restaurant.service_radius:
            covered.append((distance, restaurant))
    covered.sort(key=lambda item: item[0])
    distances = {r.pk: d for d, r in covered}
    dishes = Dish.objects.filter(restaurant__in=[r for _, r in covered[:10]], available=True, stock__gt=0).select_related('restaurant')
    dishes = sorted(dishes, key=lambda d: distances[d.restaurant_id])[:limit]
    return [{'name': d.name, 'price': int(d.price), 'image': d.image_url, 'url': reverse('dish_detail', args=[d.slug]),
             'restaurant': d.restaurant.name, 'distance': round(distances[d.restaurant_id], 2)} for d in dishes]
