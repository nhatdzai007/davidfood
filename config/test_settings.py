from .settings import *

# Same real MySQL backend; no SQLite fallback. Fast hash only inside the isolated test process.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
AXES_ENABLED = False
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
DEMO_MODE = True
PAYMENT_DEMO_WALLET = True  # existing wallet-flow tests; the site default is off (see PaymentOptionTests)
CHAT_ENABLED = True
CHAT_AI = False       # free mode by default; AI tests opt in and replace the Claude client with a scripted fake
CHAT_LLM = False      # same for claude-server mode (tests mock the HTTP transport, never the real server)
CHAT_BACKEND_RESOLVED = 'rules'
PAYMENT_BANK_ID, PAYMENT_ACCOUNT_NO, PAYMENT_ACCOUNT_NAME = 'VCB', '0123456789', 'DAVIDFOOD TEST'
PAYMENT_BANK_NAME, PAYMENT_STATIC_QR = 'Vietcombank', ''
# Tests never depend on Redis, collectstatic or proxy settings from the environment.
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
STORAGES = {**STORAGES, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}}
NUM_PROXIES = 0
SERVE_MEDIA = False
EMAIL_VERIFICATION = True   # the verification tests; RegistrationNoVerifyTests switch it off
EMAIL_CHECK_DNS = False   # no DNS in tests; email_check tests mock the resolver
EMAIL_CHECK_MAILBOX = False   # no SMTP probes in tests; they are mocked where tested
# Optional separate test database (e.g. two test runs at once); default stays test_<DB_NAME>.
if os.getenv('TEST_DB_NAME'):
    DATABASES['default']['TEST'] = {'NAME': os.getenv('TEST_DB_NAME')}
