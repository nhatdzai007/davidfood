"""Download public image and UI assets once; the site subsequently works offline."""
import concurrent.futures
from pathlib import Path
import urllib.request
import sys
sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = {
    'pho': 'photo-1582878826629-29b7ad1cdc43',
    'hero': 'photo-1547592180-85f173990554',
    'salad': 'photo-1512621776951-a57141f2eefd',
    'rice': 'photo-1512058564366-18510be2db19',
    'burger': 'photo-1568901346375-23c9450c58cd',
    'sushi': 'photo-1579871494447-9811cf80d66c',
    'chicken': 'photo-1532550907401-a500c9a57435',
    'vegan': 'photo-1546069901-ba9599a7e63c',
    'restaurant': 'photo-1517248135467-4c7edcad34c4',
    'chef': 'photo-1577219491135-ce391730fb2c',
    'chef2': 'photo-1583394293214-28ded15ee548',
}
ASSETS = {f'static/images/{key}.jpg': f'https://images.unsplash.com/{photo}?auto=format&fit=crop&w=1100&q=85' for key, photo in PHOTOS.items()}
ASSETS.update({
    'static/vendor/bootstrap.min.css': 'https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css',
    'static/vendor/bootstrap.bundle.min.js': 'https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js',
    'static/vendor/lucide.min.js': 'https://unpkg.com/lucide@0.468.0/dist/umd/lucide.min.js',
    'static/vendor/chart.umd.js': 'https://cdn.jsdelivr.net/npm/chart.js@4.5.1/dist/chart.umd.min.js',
    'static/vendor/sweetalert2.all.min.js': 'https://cdn.jsdelivr.net/npm/sweetalert2@11.26.3/dist/sweetalert2.all.min.js',
    'static/vendor/leaflet.css': 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css',
    'static/vendor/leaflet.js': 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js',
    # Referenced by url() in leaflet.css; collectstatic (Manifest storage) fails without them.
    **{f'static/vendor/images/{n}': f'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/{n}'
       for n in ('layers.png', 'layers-2x.png', 'marker-icon.png', 'marker-icon-2x.png', 'marker-shadow.png')},
})


def fetch(entry):
    name, url = entry
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 1000:
        return name + ': đã có'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'DavidFood-Demo/1.0'})
        with urllib.request.urlopen(req, timeout=45) as response:
            path.write_bytes(response.read())
        return name + ': tải thành công'
    except Exception as error:
        return name + ': LỖI ' + str(error)


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(fetch, ASSETS.items()):
            print(result)
