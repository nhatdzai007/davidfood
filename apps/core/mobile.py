"""The Android app page: download the APK from this server and point the app at it.

/ung-dung/ works through any address (localhost, the public demo tunnel, a VPS):
 * a QR code of the page itself, so a phone can open it by scanning the computer screen;
 * the APK built by android/build.ps1 -Release (copied to android/dist/DavidFood.apk);
 * "Mở trong app": an Android intent link (davidfood://ket-noi?may-chu=...) that makes the installed app use
   this server after the user confirms; without the app, Chrome falls back to downloading the APK.
"""
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

APK_NAME = 'DavidFood.apk'


def apk_path():
    return Path(getattr(settings, 'ANDROID_APK_PATH', '') or settings.BASE_DIR / 'android' / 'dist' / APK_NAME)


def qr_svg(text):
    import qrcode
    import qrcode.image.svg
    image = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    return image.to_string(encoding='unicode')


@require_GET
def app_page(request):
    server = request.build_absolute_uri('/')
    page_url = request.build_absolute_uri(reverse('app_download'))
    download_url = request.build_absolute_uri(reverse('app_apk'))
    apk = apk_path()
    info = None
    if apk.is_file():
        stat = apk.stat()
        info = {'size_mb': f'{stat.st_size / 1024 / 1024:.1f}'.replace('.', ','),
                'built': datetime.fromtimestamp(stat.st_mtime, tz=timezone.get_current_timezone())}
    # Chrome on Android opens the app; if it is not installed it follows browser_fallback_url (the APK).
    intent = ('intent://ket-noi?may-chu=' + quote(server, safe='') + '#Intent;scheme=davidfood;package=vn.davidfood.app;'
              + ('S.browser_fallback_url=' + quote(download_url, safe='') + ';' if info else '') + 'end')
    return render(request, 'public/app_download.html', {
        'server': server, 'page_url': page_url, 'apk': info, 'intent_url': intent,
        'qr': qr_svg(page_url), 'is_local': request.get_host().split(':')[0] in ('127.0.0.1', 'localhost', '10.0.2.2'),
        'in_app': 'DavidFoodAndroid/' in request.headers.get('User-Agent', ''),
    })


@require_GET
def app_apk(request):
    apk = apk_path()
    if not apk.is_file():
        raise Http404('Chưa có bản cài Android. Chạy android\\build.ps1 -Release trên máy chủ.')
    return FileResponse(apk.open('rb'), as_attachment=True, filename=APK_NAME,
                        content_type='application/vnd.android.package-archive')
