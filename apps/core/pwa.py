"""Installable web app (PWA): manifest, service worker and the offline fallback page.

The service worker is served from the site root so its scope covers every page. It only caches
static files and the offline page, never personal pages (orders, account), so a shared phone
does not show one person's data to the next.
"""
import json
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

CACHE_VERSION = 'davidfood-v1'


@require_GET
@cache_control(max_age=3600)
def manifest(request):
    data = {
        'id': '/',
        'name': 'DavidFood — Đặt món & thuê đầu bếp',
        'short_name': 'DavidFood',
        'description': 'Đặt món ngon, thuê đầu bếp tại nhà và gợi ý thực đơn hợp khẩu vị.',
        'lang': 'vi',
        'start_url': reverse('home') + '?nguon=app',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait',
        'background_color': '#fff9f2',
        'theme_color': '#ff6b35',
        'categories': ['food', 'shopping', 'lifestyle'],
        'icons': [
            {'src': static('icons/icon-192.png'), 'sizes': '192x192', 'type': 'image/png'},
            {'src': static('icons/icon-512.png'), 'sizes': '512x512', 'type': 'image/png'},
            {'src': static('icons/maskable-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
        'shortcuts': [
            {'name': 'Món ăn', 'url': reverse('dishes'), 'icons': [{'src': static('icons/icon-192.png'), 'sizes': '192x192'}]},
            {'name': 'Thuê đầu bếp', 'url': reverse('chefs'), 'icons': [{'src': static('icons/icon-192.png'), 'sizes': '192x192'}]},
            {'name': 'Đơn hàng của tôi', 'url': reverse('orders'), 'icons': [{'src': static('icons/icon-192.png'), 'sizes': '192x192'}]},
        ],
    }
    return HttpResponse(json.dumps(data, ensure_ascii=False), content_type='application/manifest+json; charset=utf-8')


@require_GET
def service_worker(request):
    precache = [reverse('offline'), static('css/style.css'), static('vendor/bootstrap.min.css'), static('js/app.js'),
                static('vendor/lucide.min.js'), static('images/favicon.svg'), static('icons/icon-192.png')]
    script = SERVICE_WORKER.replace('__VERSION__', CACHE_VERSION).replace('__PRECACHE__', json.dumps(precache)) \
        .replace('__OFFLINE__', json.dumps(reverse('offline'))).replace('__STATIC__', json.dumps(settings.STATIC_URL))
    response = HttpResponse(script, content_type='application/javascript; charset=utf-8')
    response['Cache-Control'] = 'no-cache'  # browsers must notice a new worker quickly after a deploy
    response['Service-Worker-Allowed'] = '/'
    return response


@require_GET
def offline(request):
    return render(request, 'offline.html')


SERVICE_WORKER = r"""
const CACHE = '__VERSION__';
const PRECACHE = __PRECACHE__;
const OFFLINE_URL = __OFFLINE__;
const STATIC_PREFIX = __STATIC__;

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(key => key !== CACHE).map(key => caches.delete(key))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Pages: always from the network (fresh prices, private data); the offline page only when there is no network.
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(() => caches.match(OFFLINE_URL)));
    return;
  }
  // Static files: cache first, then network, keeping a copy for next time.
  if (url.pathname.startsWith(STATIC_PREFIX)) {
    event.respondWith(caches.match(request).then(hit => hit || fetch(request).then(response => {
      if (response.ok) {
        const copy = response.clone();
        caches.open(CACHE).then(cache => cache.put(request, copy));
      }
      return response;
    })));
  }
});
"""
