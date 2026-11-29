"""Small helpers for reading settings from environment variables (kept free of Django imports)."""
import os

TRUE_WORDS = ('true', '1', 'yes', 'on')
BOOL_WORDS = TRUE_WORDS + ('false', '0', 'no', 'off')
PLACEHOLDER_PREFIXES = ('replace-with', 'django-insecure', 'change-me', 'changeme', 'your-secret')


def env_bool(name, default=False):
    value = os.getenv(name, '').strip().lower()
    return value in TRUE_WORDS if value in BOOL_WORDS else default


def env_int(name, default):
    value = os.getenv(name, '').strip()
    return int(value) if value else default


def env_list(name, default=''):
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


def insecure_secret_key(key):
    """True for an empty, short, placeholder or low-variety SECRET_KEY (refused when DEBUG is False)."""
    key = (key or '').strip()
    return len(key) < 40 or key.lower().startswith(PLACEHOLDER_PREFIXES) or len(set(key)) < 10
