"""/ung-dung/: Android app download page (APK, QR code, deep link that points the app at this server)."""
import tempfile
from pathlib import Path
from urllib.parse import quote
from django.test import TestCase, override_settings
from django.urls import reverse


class AppDownloadPageTests(TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.apk = Path(self.folder.name) / 'DavidFood.apk'

    def tearDown(self):
        self.folder.cleanup()

    def test_page_without_apk_explains_how_to_build(self):
        with override_settings(ANDROID_APK_PATH=str(self.apk)):
            response = self.client.get(reverse('app_download'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'build.ps1 -Release')
        self.assertNotContains(response, 'browser_fallback_url')
        self.assertContains(response, '<svg')   # QR code of the page

    def test_page_links_app_to_the_server_it_was_opened_on(self):
        self.apk.write_bytes(b'PK\x03\x04 fake apk')
        with override_settings(ANDROID_APK_PATH=str(self.apk), ALLOWED_HOSTS=['demo.trycloudflare.com']):
            response = self.client.get(reverse('app_download'), HTTP_HOST='demo.trycloudflare.com', secure=True)
        server = 'https://demo.trycloudflare.com/'
        self.assertContains(response, 'intent://ket-noi?may-chu=' + quote(server, safe=''))
        self.assertContains(response, 'package=vn.davidfood.app')
        self.assertContains(response, 'S.browser_fallback_url=' + quote(server + 'ung-dung/davidfood.apk', safe=''))
        self.assertContains(response, reverse('app_apk'))
        self.assertNotContains(response, 'địa chỉ nội bộ')

    def test_local_address_warns_phone_cannot_reach_it(self):
        with override_settings(ANDROID_APK_PATH=str(self.apk)):
            response = self.client.get(reverse('app_download'), HTTP_HOST='127.0.0.1')
        self.assertContains(response, 'địa chỉ nội bộ')
        self.assertContains(response, 'demo_public.cmd')

    def test_apk_download(self):
        self.apk.write_bytes(b'PK\x03\x04 fake apk')
        with override_settings(ANDROID_APK_PATH=str(self.apk)):
            response = self.client.get(reverse('app_apk'))
            body = b''.join(response.streaming_content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/vnd.android.package-archive')
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertEqual(body, b'PK\x03\x04 fake apk')

    def test_apk_missing_is_404(self):
        with override_settings(ANDROID_APK_PATH=str(self.apk)):
            self.assertEqual(self.client.get(reverse('app_apk')).status_code, 404)

    def test_inside_app_page_says_so(self):
        with override_settings(ANDROID_APK_PATH=str(self.apk)):
            response = self.client.get(reverse('app_download'), HTTP_USER_AGENT='Mozilla/5.0 (Linux; Android 16; wv) DavidFoodAndroid/1.0.0')
        self.assertContains(response, 'Bạn đang dùng ứng dụng DavidFood')

    def test_footer_links_app_page(self):
        self.assertContains(self.client.get(reverse('home')), reverse('app_download'))
