"""Address search (autocomplete) and reverse geocoding for the location picker.

The browser never calls the map services directly: these helpers run on the server, cache every answer and stay
within the free services' usage policies.
  * search  -> Photon (komoot, built for search-as-you-type over OpenStreetMap), ArcGIS World Geocoder as fallback.
  * reverse -> Nominatim (at most 1 request/second for the whole site, as its policy asks), ArcGIS as fallback.
When every service fails the helpers return empty results; the picker then still works by moving the map pin.
"""
import json
import logging
import os
import re
import unicodedata
import urllib.parse
import urllib.request

from django.core.cache import cache

logger = logging.getLogger(__name__)
USER_AGENT = os.environ.get('OSM_USER_AGENT', 'DavidFood-DoAnTotNghiep/1.0 (student project)')
TIMEOUT = 6
VN_BBOX = (102.14, 8.18, 109.47, 23.39)  # lon_min, lat_min, lon_max, lat_max
SEARCH_TTL = 86400
REVERSE_TTL = 7 * 86400
ARCGIS = 'https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer'


def _get_json(url, headers=None):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'vi,en;q=0.5', **(headers or {})})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 (fixed https hosts)
        return json.loads(response.read().decode('utf-8'))


def _key(*parts):
    raw = '|'.join(str(p) for p in parts)
    ascii_only = unicodedata.normalize('NFKD', raw).encode('ascii', 'ignore').decode().lower()
    return 'geo:' + re.sub(r'[^a-z0-9|.\-]+', '_', ascii_only)[:200]


def _in_vietnam(lat, lng):
    return VN_BBOX[1] <= lat <= VN_BBOX[3] and VN_BBOX[0] <= lng <= VN_BBOX[2]


def _join(*parts):
    seen, out = set(), []
    for part in parts:
        part = (part or '').strip()
        if part and part.lower() not in seen:
            seen.add(part.lower())
            out.append(part)
    return ', '.join(out)


def _strip_country(text):
    return re.sub(r',\s*(\d{5,6}\s*,\s*)?(Việt Nam|Vietnam|VNM)\s*$', '', text or '').strip(' ,')


# ------------------------------------------------------------------ search
def _photon(q, lat, lng):
    params = {'q': q, 'limit': 8, 'lang': 'default', 'bbox': ','.join(map(str, VN_BBOX))}
    if lat is not None:
        params.update(lat=lat, lon=lng, zoom=12, location_bias_scale=0.1)
    data = _get_json('https://photon.komoot.io/api/?' + urllib.parse.urlencode(params))
    results = []
    for feature in data.get('features', []):
        p = feature.get('properties', {})
        lng_, lat_ = feature['geometry']['coordinates'][:2]
        street = _join(f"{p['housenumber']} {p.get('street', '')}" if p.get('housenumber') else p.get('street'))
        name = p.get('name') or street or p.get('district') or p.get('city')
        if not name:
            continue
        district = p.get('district') or p.get('locality') or p.get('county') or ''
        detail = _join(street if street != name else '', p.get('locality') if p.get('locality') != district else '', district, p.get('city'))
        results.append({'name': name, 'address': detail, 'street': street or name, 'district': _clean_district(district),
                        'lat': round(lat_, 7), 'lng': round(lng_, 7)})
    return results


def _arcgis_search(q, lat, lng):
    params = {'SingleLine': q, 'f': 'json', 'countryCode': 'VNM', 'maxLocations': 8, 'langCode': 'vi',
              'outFields': 'PlaceName,Place_addr,StAddr,District,Neighborhood,City,Subregion'}
    if lat is not None:
        params['location'] = f'{lng},{lat}'
    data = _get_json(f'{ARCGIS}/findAddressCandidates?' + urllib.parse.urlencode(params))
    results = []
    for c in data.get('candidates', []):
        a = c.get('attributes', {})
        name = a.get('PlaceName') or a.get('StAddr') or c.get('address', '').split(',')[0]
        parts = [part.strip() for part in _strip_country(a.get('Place_addr') or c.get('address', '')).split(',')]
        parts = [part for part in parts if part and not part.isdigit() and part != name]
        district = a.get('District') or a.get('Neighborhood') or a.get('Subregion') or (parts[-2] if len(parts) >= 2 else '')
        results.append({'name': name, 'address': ', '.join(parts), 'street': a.get('StAddr') or name,
                        'district': _clean_district(district), 'lat': round(c['location']['y'], 7), 'lng': round(c['location']['x'], 7)})
    return results


def search(q, lat=None, lng=None):
    """Up to 8 places matching `q` in Vietnam, nearest-first bias when the viewer's position is known."""
    q = ' '.join((q or '').split())[:120]
    if len(q) < 2:
        return []
    if lat is not None and not _in_vietnam(lat, lng):
        lat = lng = None
    key = _key('s', q, round(lat, 2) if lat is not None else '', round(lng, 2) if lng is not None else '')
    cached = cache.get(key)
    if cached is not None:
        return cached
    # Photon first (best for half-typed words); ArcGIS adds street addresses when Photon finds only a few.
    results = []
    # A query starting with a house number ("2 Phạm Văn Bạch") is an address: ArcGIS knows more house numbers in Vietnam.
    providers = (_arcgis_search, _photon) if re.match(r'^\d+[a-zA-Z]?[\s/,]', q) else (_photon, _arcgis_search)
    for provider in providers:
        try:
            results += provider(q, lat, lng)
        except Exception as error:  # network, HTTP or format error: try the next provider
            logger.warning('Geocode search via %s failed: %s', provider.__name__, error)
        if len(results) >= 3:
            break
    unique = []
    for r in results:
        # the same street or place returned twice (by both services, or once per postcode) within ~400 m
        if not any(u['name'].lower() == r['name'].lower() and abs(u['lat'] - r['lat']) < 0.004 and abs(u['lng'] - r['lng']) < 0.004 for u in unique):
            unique.append(r)
    unique = unique[:8]
    cache.set(key, unique, SEARCH_TTL if unique else 120)
    return unique


# ------------------------------------------------------------------ reverse
def _clean_district(value):
    """'Quận Cầu Giấy' / 'Phường Cầu Giấy' -> 'Cầu Giấy' (the Address.district field stores the short name)."""
    return re.sub(r'^(Quận|Huyện|Thị xã|Thành phố|Phường|Xã|Thị trấn)\s+', '', (value or '').strip(), flags=re.I)[:80]


# Small street furniture is a poor name for a delivery point ("Tủ đổi pin", "Trạm xe buýt"): use the street instead.
MINOR_TYPES = {'vending_machine', 'bus_stop', 'parking', 'parking_entrance', 'parking_space', 'bicycle_parking',
               'motorcycle_parking', 'bench', 'waste_basket', 'waste_disposal', 'recycling', 'atm', 'charging_station',
               'toilets', 'telephone', 'post_box', 'drinking_water', 'platform', 'stop_position', 'traffic_signals',
               'crossing', 'street_lamp', 'fuel', 'shelter', 'water_point', 'fountain', 'tree', 'yes'}


def _named_place(data):
    return data.get('type') not in MINOR_TYPES and data.get('category') not in ('highway', 'railway', 'public_transport', 'barrier', 'place')


def _nominatim(lat, lng):
    # The site-wide 1 request/second budget: when it is taken, answer through ArcGIS instead of waiting.
    if not cache.add('geo:nominatim:busy', 1, 1):
        raise RuntimeError('Nominatim budget in use')
    params = {'format': 'jsonv2', 'lat': lat, 'lon': lng, 'zoom': 18, 'addressdetails': 1}
    data = _get_json('https://nominatim.openstreetmap.org/reverse?' + urllib.parse.urlencode(params))
    a = data.get('address') or {}
    if not a:
        raise ValueError(data.get('error') or 'no address')
    road = a.get('road') or a.get('pedestrian') or a.get('footway') or ''
    street = _join(f"{a['house_number']} {road}" if a.get('house_number') and road else road)
    place = data.get('name') if data.get('name') and data.get('name') != road and _named_place(data) else ''
    ward = a.get('quarter') or a.get('neighbourhood') or ''
    district = a.get('city_district') or a.get('suburb') or a.get('district') or a.get('county') or ''
    city = a.get('city') or a.get('state') or a.get('province') or ''
    title = place or street or ward or district or city
    return {'title': title, 'street': street or title, 'district': _clean_district(district),
            'address': _join(street if street != title else '', ward, district, city)}


def _arcgis_reverse(lat, lng):
    params = {'location': f'{lng},{lat}', 'f': 'json', 'langCode': 'vi', 'featureTypes': ''}
    data = _get_json(f'{ARCGIS}/reverseGeocode?' + urllib.parse.urlencode(params))
    a = data.get('address') or {}
    if not a:
        raise ValueError('no address')
    street = a.get('Address') or ''
    place = a.get('PlaceName') or ''
    district = a.get('District') or a.get('Neighborhood') or a.get('Subregion') or ''
    title = place or street or district or a.get('City', '')
    return {'title': title, 'street': street or title, 'district': _clean_district(district),
            'address': _join(street if street != title else '', a.get('Neighborhood'), district, a.get('City'))}


def reverse(lat, lng):
    """{'title', 'address', 'street', 'district'} for a coordinate; title is '' when no service knows the place."""
    key = _key('r', round(lat, 4), round(lng, 4))
    cached = cache.get(key)
    if cached is not None:
        return cached
    for provider in (_nominatim, _arcgis_reverse):
        try:
            result = provider(lat, lng)
        except Exception as error:
            logger.info('Reverse geocode via %s failed: %s', provider.__name__, error)
            continue
        if result.get('title'):
            result = {k: (v or '')[:200] for k, v in result.items()}
            cache.set(key, result, REVERSE_TTL)
            return result
    empty = {'title': '', 'address': '', 'street': '', 'district': ''}
    cache.set(key, empty, 60)
    return empty
