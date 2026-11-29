"""Client IP used for rate limits and django-axes lockouts.

Without a reverse proxy REMOTE_ADDR is the visitor. Behind nginx/cloudflared every request comes from 127.0.0.1, so
settings.NUM_PROXIES (env) says how many trusted proxies append to X-Forwarded-For; the visitor is then the N-th entry
from the right. Entries further left were sent by the client itself and can be forged, so they are never used."""
import ipaddress
from django.conf import settings


def _valid(value):
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return ''


def client_ip(request):
    meta = getattr(request, 'META', None) or {}
    remote = meta.get('REMOTE_ADDR', '') or ''
    proxies = getattr(settings, 'NUM_PROXIES', 0)
    if proxies > 0:
        chain = [part for part in meta.get('HTTP_X_FORWARDED_FOR', '').split(',') if part.strip()]
        if len(chain) >= proxies:  # fewer entries means the request bypassed the proxy: fall back to REMOTE_ADDR
            return _valid(chain[-proxies]) or remote or 'unknown'
    return remote or 'unknown'


def rate_limit_ip(request):
    """Key for per-visitor rate limits. An IPv6 visitor usually owns a whole /64 and can rotate through it,
    so IPv6 addresses count per /64 network; IPv4 stays per address."""
    ip = client_ip(request)
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if addr.version == 6:
        if addr.ipv4_mapped:
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f'{addr}/64', strict=False))
    return str(addr)
