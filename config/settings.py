import logging
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
from .env import BOOL_WORDS, env_bool, env_int, env_list, insecure_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
# Variables set by the OS, systemd or a script win over .env. A non-boolean DEBUG (some dev tools export
# DEBUG=release) is ignored so the value in .env still applies.
if os.environ.get('DEBUG', '').strip().lower() not in BOOL_WORDS:
    os.environ.pop('DEBUG', None)
load_dotenv(BASE_DIR / '.env', override=False)
DEBUG = env_bool('DEBUG', False)
DEMO_MODE = DEBUG and env_bool('DEMO_MODE', False)
# Checkout offers cash and bank transfer only; the simulated wallet can be switched back on for testing (demo mode only).
PAYMENT_DEMO_WALLET = DEMO_MODE and env_bool('PAYMENT_DEMO_WALLET', False)
SECRET_KEY = os.getenv('SECRET_KEY', '')
if not SECRET_KEY:
    raise ImproperlyConfigured('Vui lòng cấu hình SECRET_KEY trong .env.')
if not DEBUG and insecure_secret_key(SECRET_KEY):
    raise ImproperlyConfigured('DEBUG=False cần SECRET_KEY ngẫu nhiên dài từ 40 ký tự (không dùng giá trị mẫu). '
                               'Tạo bằng: python -c "import secrets; print(secrets.token_urlsafe(50))"')
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', '127.0.0.1,localhost')
if DEBUG and '10.0.2.2' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('10.0.2.2')   # the Android emulator's address for this computer (android/ app, dev only)
# HTTPS origins allowed to POST forms, e.g. an ngrok tunnel for testing GPS on a phone: https://xxxx.ngrok-free.app
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')
INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'axes', 'apps.accounts', 'apps.catalog', 'apps.commerce', 'apps.chefs',
    'apps.intelligence', 'apps.messaging', 'apps.core',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware', 'apps.core.middleware.PermissionsPolicyMiddleware',
    # WhiteNoise serves collected static files when DEBUG is False; runserver serves them itself in DEBUG.
    *([] if DEBUG else ['whitenoise.middleware.WhiteNoiseMiddleware']),
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware', 'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.accounts.middleware.AccountStatusMiddleware', 'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware', 'axes.middleware.AxesMiddleware',
]
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [BASE_DIR / 'templates'],
              'APP_DIRS': True, 'OPTIONS': {'context_processors': [
                  'django.template.context_processors.request', 'django.contrib.auth.context_processors.auth',
                  'django.contrib.messages.context_processors.messages', 'apps.core.context_processors.navigation']}}]
WSGI_APPLICATION = 'config.wsgi.application'
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.mysql', 'NAME': os.getenv('DB_NAME', 'foodiehome_db'),
    'USER': os.getenv('DB_USER', 'foodiehome'), 'PASSWORD': os.getenv('DB_PASSWORD', ''),
    'HOST': os.getenv('DB_HOST', '127.0.0.1'), 'PORT': os.getenv('DB_PORT', '3306'),
    'OPTIONS': {'charset': 'utf8mb4', 'init_command': "SET sql_mode='STRICT_TRANS_TABLES'"},
    # Persistent connections in production (seconds); health checks drop connections MySQL closed meanwhile.
    'CONN_MAX_AGE': env_int('CONN_MAX_AGE', 0 if DEBUG else 60), 'CONN_HEALTH_CHECKS': True,
}}
# Shared cache for rate limits and chat locks. Required (Redis) when gunicorn runs more than one worker process.
REDIS_URL = os.getenv('REDIS_URL', '').strip()
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': REDIS_URL,
                      'KEY_PREFIX': os.getenv('CACHE_KEY_PREFIX', 'davidfood')}} if REDIS_URL else {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
AUTH_USER_MODEL = 'accounts.User'
AUTHENTICATION_BACKENDS = ['axes.backends.AxesStandaloneBackend', 'apps.accounts.backends.EmailBackend']
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'apps.accounts.validators.VietnameseMinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'vi'
LANGUAGES = [('vi', 'Tiếng Việt')]
TIME_ZONE = os.getenv('TIME_ZONE', 'Asia/Ho_Chi_Minh')
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = Path(os.getenv('STATIC_ROOT', '').strip() or BASE_DIR / 'staticfiles')
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT', '').strip() or BASE_DIR / 'media')
# DEBUG keeps plain static files; production uses hashed + compressed names (run collectstatic first).
STORAGES = {'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
                            else 'config.storage.StaticStorage'}}
# Production lets nginx serve /media/. SERVE_MEDIA=True makes Django serve uploads even with DEBUG=False:
# only for a demo without nginx (e.g. Cloudflare tunnel from a Windows PC), never on a real server.
SERVE_MEDIA = env_bool('SERVE_MEDIA', False)
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/tai-khoan/dang-nhap/'
LOGIN_REDIRECT_URL = '/tai-khoan/'
LOGOUT_REDIRECT_URL = '/'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 15
# Without SMTP credentials (local demo) e-mails, including verification links, are printed to the console.
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend' if EMAIL_HOST_USER else 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', '').strip() or (
    f'DavidFood <{EMAIL_HOST_USER}>' if EMAIL_HOST_USER else 'DavidFood <noreply@davidfood.local>')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
# Sign-up e-mail verification (6-digit code). Off by default: any e-mail not yet registered opens an account at once.
EMAIL_VERIFICATION = os.getenv('EMAIL_VERIFICATION', 'False').lower() == 'true'
# Registration checks that the e-mail's domain exists and receives mail (DNS MX lookup); the code/link proves the mailbox.
EMAIL_CHECK_DNS = os.getenv('EMAIL_CHECK_DNS', 'True').lower() == 'true'
# Ask the domain's mail server whether the mailbox exists (SMTP RCPT on port 25, nothing is sent). Many home networks
# block port 25; the check then steps aside and the bounce check (IMAP on the sending Gmail box) reports "không tồn tại".
EMAIL_CHECK_MAILBOX = os.getenv('EMAIL_CHECK_MAILBOX', 'True').lower() == 'true'
EMAIL_PROBE_HELO = os.getenv('EMAIL_PROBE_HELO', '')      # host name announced to mail servers (your domain in production)
EMAIL_IMAP_HOST = os.getenv('EMAIL_IMAP_HOST', '')        # empty = imap.gmail.com when sending through Gmail
# Real bank account receiving VietQR transfers (bank short name or BIN as listed at https://api.vietqr.io/v2/banks).
# Default: the shop's MB Bank account (BIN 970422), read from its own VietQR; set the variables in .env to use another one.
_DEFAULT_ACCOUNT = ('970422', '0925140305', 'NGUYEN MINH NHAT')
PAYMENT_BANK_ID = os.getenv('PAYMENT_BANK_ID') or _DEFAULT_ACCOUNT[0]
PAYMENT_ACCOUNT_NO = os.getenv('PAYMENT_ACCOUNT_NO') or _DEFAULT_ACCOUNT[1]
PAYMENT_ACCOUNT_NAME = os.getenv('PAYMENT_ACCOUNT_NAME') or _DEFAULT_ACCOUNT[2]
PAYMENT_BANK_NAME = os.getenv('PAYMENT_BANK_NAME') or ('MB Bank' if PAYMENT_BANK_ID == _DEFAULT_ACCOUNT[0] else PAYMENT_BANK_ID)
# The account's own static VietQR (no amount), shown if the per-order QR image cannot load; only valid for that account.
PAYMENT_STATIC_QR = os.getenv('PAYMENT_STATIC_QR') or (
    'images/payment/vietqr-default.png' if (PAYMENT_BANK_ID, PAYMENT_ACCOUNT_NO) == _DEFAULT_ACCOUNT[:2] else '')
# Centre of the DEMO DATA (seeded restaurants, offline map snapshot): University of Greenwich Vietnam, Hanoi campus.
# It is never used as the visitor's position: every visit locates the visitor (static/js/geo.js).
# Coordinates from OpenStreetMap (Photon geocoder). Used when a visitor has no GPS fix and no saved address.
DEFAULT_LOCATION = {'lat': 21.024114, 'lng': 105.790260, 'name': 'ĐH Greenwich Việt Nam – cơ sở Hà Nội',
                    'address': 'Số 2 Phạm Văn Bạch, Yên Hòa, Cầu Giấy, Hà Nội', 'district': 'Cầu Giấy', 'city': 'Hà Nội'}
SERVICE_AREAS = ['Cầu Giấy', 'Yên Hòa', 'Dịch Vọng', 'Nghĩa Đô', 'Láng', 'Từ Liêm', 'Đống Đa', 'Ba Đình']
# Consultant chat. With ANTHROPIC_API_KEY it answers with Claude (the SDK reads the key itself); else through the local
# claude-server; else the free rule-based mode. CHAT_ENABLED=False hides the chat entirely.
CHAT_ENABLED = os.getenv('CHAT_ENABLED', 'True').lower() == 'true'
# Local LLM through claude-server (OpenAI-compatible, no streaming, 10-60 s per answer). LLM_API_KEY is a dummy value.
LLM_BASE_URL = os.getenv('LLM_BASE_URL', 'http://localhost:3100/v1').strip()
LLM_API_KEY = os.getenv('LLM_API_KEY', 'none') or 'none'
LLM_MODEL = os.getenv('LLM_MODEL', 'claude-sonnet-5-5')
LLM_TIMEOUT = int(os.getenv('LLM_TIMEOUT', '300'))                        # seconds; claude-server gives up at 300 s
SYSTEM_PROMPT_FILE = BASE_DIR / os.getenv('SYSTEM_PROMPT_FILE', 'prompts/system.md')
CHAT_HISTORY_LIMIT = int(os.getenv('CHAT_HISTORY_LIMIT', '20'))           # previous messages resent to the LLM
# auto: Claude API if ANTHROPIC_API_KEY, else claude-server if LLM_BASE_URL, else rules. local/claude/rules force one.
CHAT_BACKEND = os.getenv('CHAT_BACKEND', 'auto').strip().lower()
if CHAT_BACKEND not in ('auto', 'local', 'claude', 'rules'):
    raise ImproperlyConfigured('CHAT_BACKEND phải là auto, local, claude hoặc rules.')
if CHAT_BACKEND == 'claude' and not os.getenv('ANTHROPIC_API_KEY'):
    raise ImproperlyConfigured('CHAT_BACKEND=claude cần ANTHROPIC_API_KEY.')
if CHAT_BACKEND == 'local' and not LLM_BASE_URL:
    raise ImproperlyConfigured('CHAT_BACKEND=local cần LLM_BASE_URL.')
# claude-server runs on a personal Claude login: a public site (DEBUG=False) never picks it automatically.
ALLOW_LOCAL_LLM_PUBLIC = env_bool('ALLOW_LOCAL_LLM_PUBLIC', False)
CHAT_BACKEND_RESOLVED = CHAT_BACKEND if CHAT_BACKEND != 'auto' else (
    'claude' if os.getenv('ANTHROPIC_API_KEY') else
    'local' if LLM_BASE_URL and (DEBUG or ALLOW_LOCAL_LLM_PUBLIC) else 'rules')
if not DEBUG and CHAT_BACKEND_RESOLVED == 'local' and not ALLOW_LOCAL_LLM_PUBLIC:
    logging.getLogger('config.settings').warning(
        'CHAT_BACKEND=local với DEBUG=False: claude-server dùng tài khoản Claude cá nhân, không được phục vụ website '
        'công khai. Hãy dùng CHAT_BACKEND=claude + ANTHROPIC_API_KEY hoặc CHAT_BACKEND=rules.')
CHAT_AI = CHAT_BACKEND_RESOLVED == 'claude'                                # Claude API mode
CHAT_LLM = CHAT_BACKEND_RESOLVED == 'local'                                # claude-server mode
CHAT_MODEL = os.getenv('CHAT_MODEL', 'claude-opus-5-5')
CHAT_EFFORT = os.getenv('CHAT_EFFORT', 'medium')                          # low | medium | high
CHAT_MAX_TOKENS = int(os.getenv('CHAT_MAX_TOKENS', '8000'))              # per model response (thinking + answer)
CHAT_DAILY_TOKEN_LIMIT = int(os.getenv('CHAT_DAILY_TOKEN_LIMIT', '3000000'))
CHAT_MAX_TURNS = int(os.getenv('CHAT_MAX_TURNS', '30'))                   # user messages per conversation
PASSWORD_RESET_TIMEOUT = 3600
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
# HTTPS=True: cookies only travel over HTTPS (default when DEBUG is False).
HTTPS = env_bool('HTTPS', not DEBUG)
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
# nginx/Cloudflare terminate TLS and redirect http -> https themselves, so Django's redirect is off by default.
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', False)
# Behind a reverse proxy that always sets X-Forwarded-Proto (nginx, cloudflared). Never enable without one: spoofable.
BEHIND_PROXY = env_bool('BEHIND_PROXY', False)
if BEHIND_PROXY:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = env_bool('USE_X_FORWARDED_HOST', False)
# Trusted proxies appending to X-Forwarded-For (nginx = 1, Cloudflare -> nginx = 2); 0 = use REMOTE_ADDR.
NUM_PROXIES = env_int('NUM_PROXIES', 0)
# Enable HSTS only after HTTPS works (e.g. 31536000); browsers then refuse plain http for that long.
SECURE_HSTS_SECONDS = env_int('SECURE_HSTS_SECONDS', 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
SECURE_HSTS_PRELOAD = env_bool('SECURE_HSTS_PRELOAD', False)
# Sends only the origin to other sites (map tile servers ask for a Referer), nothing over http.
SECURE_REFERRER_POLICY = os.getenv('SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin')
SECURE_CONTENT_TYPE_NOSNIFF = True
# Browser features: GPS only for this site's own pages; empty value disables the header.
PERMISSIONS_POLICY = os.getenv('PERMISSIONS_POLICY', 'geolocation=(self), camera=(), microphone=(), payment=(), usb=()')
X_FRAME_OPTIONS = 'DENY'
SILENCED_SYSTEM_CHECKS = env_list('SILENCED_SYSTEM_CHECKS')   # e.g. security.W008 when nginx redirects to https
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 0.25
AXES_LOCKOUT_PARAMETERS = [['username', 'ip_address']]
AXES_LOCKOUT_TEMPLATE = 'registration/locked.html'
AXES_CLIENT_IP_CALLABLE = 'apps.core.client_ip.client_ip'   # same proxy-aware IP as the chat/map rate limits
# Production logs go to stdout/stderr (journalctl -u davidfood). DEBUG keeps Django's default console logging.
if not DEBUG or os.getenv('LOG_LEVEL'):
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO').strip().upper() or 'INFO'
    LOGGING = {
        'version': 1, 'disable_existing_loggers': False,
        'formatters': {'plain': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'}},
        'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'plain'}},
        'root': {'handlers': ['console'], 'level': LOG_LEVEL},
        'loggers': {
            'django': {'handlers': ['console'], 'level': LOG_LEVEL, 'propagate': False},
            'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False},  # 5xx + tracebacks
        },
    }
