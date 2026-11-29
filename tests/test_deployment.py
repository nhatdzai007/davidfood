"""Production settings: SECRET_KEY guard, proxy-aware client IP, SERVE_MEDIA, env precedence. No network, no DB."""
import json
import os
import subprocess
import sys

from django.conf import settings
from dotenv import dotenv_values
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import resolve

from apps.core.client_ip import client_ip, rate_limit_ip
from apps.intelligence import views
from config.env import insecure_secret_key
from config.urls import media_urlpatterns

GOOD_KEY = 'q7#Vx2!mZp9@Lr4$Tn8^Wc1&Ks6*Hd3(Fb5)Gj0-Ya'


def settings_in_subprocess(**env):
    """Import config.settings in a fresh interpreter with extra OS variables; returns (ok, output)."""
    code = ('import json, os; os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"\n'
            'from django.conf import settings as s\n'
            'print(json.dumps({"debug": s.DEBUG, "chat": s.CHAT_BACKEND_RESOLVED, "storage": s.STORAGES["staticfiles"]["BACKEND"],'
            ' "whitenoise": "whitenoise.middleware.WhiteNoiseMiddleware" in s.MIDDLEWARE, "secure": s.SESSION_COOKIE_SECURE,'
            ' "proxy": getattr(s, "SECURE_PROXY_SSL_HEADER", None), "proxies": s.NUM_PROXIES, "cache": s.CACHES["default"]["BACKEND"]}))')
    full_env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', **env}
    full_env = {k: v for k, v in full_env.items() if v is not None}  # None removes a variable
    result = subprocess.run([sys.executable, '-c', code], cwd=settings.BASE_DIR, env=full_env, capture_output=True,
                            text=True, encoding='utf-8', timeout=120)
    return result.returncode == 0, result.stdout.strip().splitlines()[-1] if result.returncode == 0 else result.stderr


class SecretKeyGuardTests(SimpleTestCase):
    def test_placeholders_and_short_keys_are_insecure(self):
        for key in ('', 'replace-with-a-long-random-secret' * 2, 'django-insecure-' + 'x9' * 30, 'short-key', 'a' * 60):
            self.assertTrue(insecure_secret_key(key), key)
        self.assertFalse(insecure_secret_key(GOOD_KEY))

    def test_production_refuses_placeholder_key(self):
        ok, output = settings_in_subprocess(DEBUG='False', SECRET_KEY='replace-with-a-long-random-secret')
        self.assertFalse(ok)
        self.assertIn('ImproperlyConfigured', output)

    def test_os_environment_wins_over_dotenv_and_production_defaults(self):
        ok, output = settings_in_subprocess(DEBUG='False', SECRET_KEY=GOOD_KEY, CHAT_BACKEND='auto', BEHIND_PROXY='True',
                                            NUM_PROXIES='1', LLM_BASE_URL='http://localhost:3100/v1', REDIS_URL=None,
                                            HTTPS=None, ALLOW_LOCAL_LLM_PUBLIC=None)
        self.assertTrue(ok, output)
        data = json.loads(output)
        self.assertFalse(data['debug'])
        self.assertNotEqual(data['chat'], 'local')  # a public site never falls back to the personal claude-server
        self.assertEqual(data['storage'], 'config.storage.StaticStorage')
        self.assertTrue(data['whitenoise'] and data['secure'])
        self.assertEqual(data['proxy'], ['HTTP_X_FORWARDED_PROTO', 'https'])
        self.assertEqual(data['proxies'], 1)
        self.assertIn('LocMemCache', data['cache'])

    def test_non_boolean_debug_from_tools_is_ignored(self):
        dotenv_debug = dotenv_values(settings.BASE_DIR / '.env').get('DEBUG')
        if dotenv_debug is None:
            self.skipTest('.env has no DEBUG')
        ok, output = settings_in_subprocess(DEBUG='release')
        self.assertTrue(ok, output)
        self.assertEqual(json.loads(output)['debug'], dotenv_debug.strip().lower() == 'true')  # value from .env, as before


class ClientIpTests(SimpleTestCase):
    def request(self, forwarded=None, remote='127.0.0.1'):
        extra = {'REMOTE_ADDR': remote}
        if forwarded is not None:
            extra['HTTP_X_FORWARDED_FOR'] = forwarded
        return RequestFactory().get('/', **extra)

    def test_without_proxy_header_is_ignored(self):
        self.assertEqual(client_ip(self.request('6.6.6.6', remote='203.0.113.5')), '203.0.113.5')

    @override_settings(NUM_PROXIES=1)
    def test_one_proxy_uses_right_most_entry(self):
        self.assertEqual(client_ip(self.request('6.6.6.6, 203.0.113.7')), '203.0.113.7')  # left entry forged by client
        self.assertEqual(views._client_ip(self.request('198.51.100.2')), '198.51.100.2')

    @override_settings(NUM_PROXIES=2)
    def test_two_proxies_skip_the_trusted_hop(self):
        self.assertEqual(client_ip(self.request('6.6.6.6, 203.0.113.9, 172.16.0.1')), '203.0.113.9')

    @override_settings(NUM_PROXIES=1)
    def test_missing_or_invalid_header_falls_back_to_remote_addr(self):
        self.assertEqual(client_ip(self.request(remote='10.0.0.3')), '10.0.0.3')
        self.assertEqual(client_ip(self.request('not-an-ip', remote='10.0.0.3')), '10.0.0.3')
        self.assertEqual(client_ip(self.request(' 2001:db8::1 ')), '2001:db8::1')

    @override_settings(NUM_PROXIES=1)
    def test_axes_uses_the_same_address(self):
        from axes.helpers import get_client_ip_address
        self.assertEqual(settings.AXES_CLIENT_IP_CALLABLE, 'apps.core.client_ip.client_ip')
        self.assertEqual(get_client_ip_address(self.request('203.0.113.7')), '203.0.113.7')

    @override_settings(NUM_PROXIES=1)
    def test_rate_limit_key_groups_ipv6_by_64(self):
        self.assertEqual(rate_limit_ip(self.request('2001:db8:1:2:aaaa::1')), '2001:db8:1:2::/64')
        self.assertEqual(rate_limit_ip(self.request('2001:db8:1:2:bbbb::9')), '2001:db8:1:2::/64')
        self.assertEqual(rate_limit_ip(self.request('203.0.113.7')), '203.0.113.7')
        self.assertEqual(rate_limit_ip(self.request('::ffff:203.0.113.7')), '203.0.113.7')
        self.assertEqual(rate_limit_ip(self.request(remote='')), 'unknown')


class SecurityHeaderTests(TestCase):
    def test_permissions_policy_and_error_title(self):
        response = self.client.get('/khong-ton-tai-abc/')
        self.assertEqual(response.status_code, 404)
        self.assertIn('geolocation=(self)', response.headers['Permissions-Policy'])
        self.assertContains(response, '<title>404 · Không tìm thấy trang này — DavidFood</title>', status_code=404, html=False)


class MediaUrlTests(SimpleTestCase):
    @override_settings(DEBUG=False, SERVE_MEDIA=False)
    def test_production_leaves_media_to_nginx(self):
        self.assertEqual(media_urlpatterns(), [])

    @override_settings(DEBUG=False, SERVE_MEDIA=True)
    def test_serve_media_for_demo(self):
        patterns = media_urlpatterns()
        self.assertEqual(len(patterns), 1)
        match = patterns[0].resolve('media/uploads/dish.jpg')
        self.assertEqual(match.kwargs['path'], 'uploads/dish.jpg')
        self.assertEqual(match.kwargs['document_root'], settings.MEDIA_ROOT)

    def test_error_templates_exist(self):
        from django.template.loader import get_template, render_to_string
        get_template('404.html')
        self.assertIn('500', render_to_string('500.html'))  # standalone: no request, no context processors
        self.assertEqual(resolve('/').url_name, 'home')
