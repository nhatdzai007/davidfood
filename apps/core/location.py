"""The visitor's current position for server-rendered lists (nearest restaurants and dishes).

static/js/geo.js locates the visitor on every visit and stores the position, rounded to ~100 m, in the
session cookie `df_loc` ("lat_lng"). There is no fixed default location: without the cookie, a customer's
saved delivery address is used, and otherwise lists are simply not sorted by distance.
"""
COOKIE = 'df_loc'


def _parse(value):
    try:
        lat, lng = (float(part) for part in value.replace(',', '_').split('_', 1))  # "lat_lng" (commas are not valid in cookies)
    except (AttributeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat == 0 and lng == 0):
        return None
    return round(lat, 3), round(lng, 3)


def current_location(request):
    """(lat, lng) from the browser's current position, else None."""
    return _parse(request.COOKIES.get(COOKIE))


def visitor_location(request):
    """(lat, lng, source) — source is 'gps' (current position) or 'address' (saved delivery address) — or None."""
    loc = current_location(request)
    if loc:
        return loc[0], loc[1], 'gps'
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        address = user.addresses.order_by('-is_default', 'pk').first()
        if address:
            return float(address.latitude), float(address.longitude), 'address'
    return None


LABEL_COOKIE = 'df_loc_name'


def current_label(request):
    """Short address the visitor picked or that was found for their position (set by geo.js), else ''."""
    from urllib.parse import unquote
    if current_location(request) is None:
        return ''
    return ' '.join(unquote(request.COOKIES.get(LABEL_COOKIE, ''))[:90].split())
