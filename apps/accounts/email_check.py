"""Registration e-mail checks: a strict format, a domain that really receives mail (DNS MX), no throwaway inboxes,
and — when the network allows it — whether the mailbox itself exists, asked of the domain's own mail server.

The mailbox question uses SMTP "RCPT TO" without sending anything: Gmail, Outlook and most servers answer
550 5.1.1 for an address that does not exist. Many networks block outgoing port 25 (home ISPs, some VPS hosts);
then the probe answers 'unknown' at once and the bounce check after sending the code (bounces.py) takes over.
"""
import logging
import re
import secrets
import smtplib
import socket

import dns.exception
import dns.resolver
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

logger = logging.getLogger(__name__)

LOCAL_PART = re.compile(r'^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*$')   # no leading/trailing/double dots
DOMAIN_LABEL = re.compile(r'^(?!-)[a-z0-9-]{1,63}(?<!-)$')
TLD = re.compile(r'^(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})$')
# Common slips on the domains people actually use; suggested instead of failing silently later.
TYPOS = {
    'gmial.com': 'gmail.com', 'gmai.com': 'gmail.com', 'gamil.com': 'gmail.com', 'gnail.com': 'gmail.com',
    'gmail.co': 'gmail.com', 'gmail.con': 'gmail.com', 'gmail.cm': 'gmail.com', 'gmaill.com': 'gmail.com',
    'gmail.vn': 'gmail.com', 'gmail.com.vn': 'gmail.com', 'yahoo.con': 'yahoo.com', 'yaho.com': 'yahoo.com',
    'yahooo.com': 'yahoo.com', 'hotmial.com': 'hotmail.com', 'hotmail.con': 'hotmail.com', 'outlok.com': 'outlook.com',
    'outlook.con': 'outlook.com', 'icloud.con': 'icloud.com',
}
# Throwaway inbox services: an account must belong to a mailbox its owner keeps.
DISPOSABLE = {
    '10minutemail.com', '20minutemail.com', 'dispostable.com', 'emailondeck.com', 'fakeinbox.com', 'getnada.com',
    'guerrillamail.com', 'guerrillamail.net', 'mailinator.com', 'maildrop.cc', 'mailnesia.com', 'mintemail.com',
    'mohmal.com', 'moakt.com', 'sharklasers.com', 'temp-mail.org', 'tempmail.com', 'tempmail.net', 'tempmailo.com',
    'throwawaymail.com', 'trashmail.com', 'yopmail.com', 'yopmail.net', 'tempr.email', 'burnermail.io', 'mail.tm',
}
CACHE_KNOWN, CACHE_UNKNOWN = 24 * 3600, 300


def normalize(email):
    return (email or '').strip().lower()


def check_format(email):
    """Raise ValidationError unless `email` is a plain, well-formed address (ASCII, sane local part and domain)."""
    # specific explanations first, Django's own validator last as a safety net
    if email.count('@') != 1 or ' ' in email:
        raise ValidationError('Email không đúng định dạng: cần đúng một dấu @ và không có khoảng trắng (ví dụ ten.ban@gmail.com).', code='format')
    if not email.isascii():
        raise ValidationError('Email chỉ được dùng chữ không dấu, số và các ký tự . _ % + -', code='format')
    local, _, domain = email.partition('@')
    if not local or len(local) > 64 or len(email) > 254 or not LOCAL_PART.match(local):
        raise ValidationError('Phần trước @ không hợp lệ (không bắt đầu/kết thúc bằng dấu chấm, không có hai dấu chấm liền nhau).', code='format')
    labels = domain.split('.')
    if len(labels) < 2 or not all(DOMAIN_LABEL.match(label) for label in labels) or not TLD.match(labels[-1]):
        raise ValidationError('Tên miền email không hợp lệ (phần sau @, ví dụ gmail.com).', code='format')
    try:
        validate_email(email)
    except ValidationError:
        raise ValidationError('Email không đúng định dạng (ví dụ đúng: ten.ban@gmail.com).', code='format')


def domain_status(domain):
    """'ok' (receives mail), 'no_domain' (does not exist), 'no_mail' (exists but accepts no mail) or 'unknown' (DNS unreachable)."""
    key = f'email-domain:{domain}'
    cached = cache.get(key)
    if cached:
        return cached
    resolver = dns.resolver.Resolver()
    resolver.timeout, resolver.lifetime = 2, 6   # 2 s per server, so a dead first nameserver falls through to the next
    try:
        answers = resolver.resolve(domain, 'MX')
        records = [r for r in answers if str(r.exchange) not in ('.', '')]
        status = 'ok' if records else 'no_mail'   # RFC 7505 "null MX": the domain declares it takes no mail
    except dns.resolver.NXDOMAIN:
        status = 'no_domain'
    except dns.resolver.NoAnswer:
        status = _has_address(resolver, domain)   # no MX: mail goes to the domain's own address (RFC 5321 §5.1)
    except (dns.exception.Timeout, dns.resolver.NoNameservers, dns.resolver.YXDOMAIN, OSError) as error:
        logger.warning('E-mail domain check for %s failed: %s', domain, error)
        status = 'unknown'
    cache.set(key, status, CACHE_UNKNOWN if status == 'unknown' else CACHE_KNOWN)
    return status


def _has_address(resolver, domain):
    for kind in ('A', 'AAAA'):
        try:
            resolver.resolve(domain, kind)
            return 'ok'
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
            continue
        except (dns.exception.Timeout, dns.resolver.NoNameservers, OSError):
            return 'unknown'
    return 'no_mail'


def mx_hosts(domain, limit=2):
    key = f'email-mx:{domain}'
    hosts = cache.get(key)
    if hosts is not None:
        return hosts
    resolver = dns.resolver.Resolver()
    resolver.timeout, resolver.lifetime = 2, 6
    try:
        answers = sorted(resolver.resolve(domain, 'MX'), key=lambda r: r.preference)
        hosts = [str(r.exchange).rstrip('.') for r in answers if str(r.exchange) not in ('.', '')][:limit] or [domain]
    except dns.resolver.NoAnswer:
        hosts = [domain]
    except (dns.exception.DNSException, OSError):
        return []
    cache.set(key, hosts, CACHE_KNOWN)
    return hosts


PORT25_BLOCKED = 'email-probe:port25-blocked'
MISSING_CODES = {550, 551, 553}
MISSING_TEXT = re.compile(r'5\.1\.(1|10)|does not exist|no such user|user unknown|not found|unknown user|invalid recipient|'
                          r'mailbox unavailable|recipient rejected|no mailbox', re.I)


def _probe(host, rcpts):
    """RCPT answers (code, text) for each address, on one SMTP session that never sends a message."""
    with smtplib.SMTP(host, 25, timeout=getattr(settings, 'EMAIL_PROBE_TIMEOUT', 4),
                      local_hostname=getattr(settings, 'EMAIL_PROBE_HELO', None) or socket.getfqdn()) as smtp:
        smtp.ehlo_or_helo_if_needed()
        smtp.mail(getattr(settings, 'EMAIL_PROBE_FROM', ''))   # null sender: nothing will ever be delivered
        answers = [smtp.rcpt(rcpt) for rcpt in rcpts]
        smtp.rset()
        return [(code, (text or b'').decode('utf-8', 'replace')) for code, text in answers]


def mailbox_status(email):
    """'exists', 'missing' (the server says this mailbox does not exist) or 'unknown' (blocked, catch-all, greylisted…)."""
    key = f'email-mailbox:{email}'
    cached = cache.get(key)
    if cached:
        return cached
    if cache.get(PORT25_BLOCKED):
        return 'unknown'
    domain = email.rpartition('@')[2]
    status = 'unknown'
    for host in mx_hosts(domain):
        try:
            # a random address in the same domain tells catch-all servers (which accept everything) apart
            (code, text), (fake_code, _) = _probe(host, [email, f'df-{secrets.token_hex(6)}@{domain}'])
        except (socket.timeout, TimeoutError, ConnectionRefusedError, ConnectionResetError) as error:
            # Typical of a blocked port 25: stop trying for a while instead of slowing every sign-up down.
            logger.info('SMTP probe to %s failed (%s); mailbox checks paused for 1 hour', host, error)
            cache.set(PORT25_BLOCKED, True, 3600)
            break
        except (smtplib.SMTPException, OSError) as error:
            logger.info('SMTP probe to %s failed: %s', host, error)
            continue
        if code in (250, 251):
            status = 'unknown' if fake_code in (250, 251) else 'exists'
        elif code in MISSING_CODES and MISSING_TEXT.search(text) and '5.7.' not in text:
            status = 'missing'   # only an explicit "no such mailbox"; policy refusals (5.7.x) of our probe prove nothing
        break  # 4xx (greylisting, rate limits) and other answers stay 'unknown'
    cache.set(key, status, CACHE_KNOWN if status != 'unknown' else CACHE_UNKNOWN)
    return status


MISSING_MESSAGE = 'Email không tồn tại: máy chủ thư của “{domain}” cho biết không có hộp thư {email}. Hãy kiểm tra lại địa chỉ.'


def check_email(email, probe=True):
    """Full registration check; returns the normalized address or raises ValidationError with a Vietnamese message.
    `probe=False` skips the mailbox question (used when the caller has hit its probe limit)."""
    email = normalize(email)
    check_format(email)
    domain = email.rpartition('@')[2]
    if domain in TYPOS:
        raise ValidationError(f'Có phải ý bạn là {email.rpartition("@")[0]}@{TYPOS[domain]}? Tên miền “{domain}” có vẻ bị gõ nhầm.', code='typo')
    if domain in DISPOSABLE:
        raise ValidationError('Không dùng email tạm thời (dùng một lần). Hãy dùng email bạn thường xuyên kiểm tra.', code='disposable')
    if getattr(settings, 'EMAIL_CHECK_DNS', True):
        status = domain_status(domain)
        if status == 'no_domain':
            raise ValidationError(f'Tên miền “{domain}” không tồn tại. Hãy kiểm tra lại email.', code='no_domain')
        if status == 'no_mail':
            raise ValidationError(f'Tên miền “{domain}” không nhận email. Hãy dùng một địa chỉ email khác.', code='no_mail')
        # 'unknown' (DNS unreachable right now): let it through — the verification code still proves the mailbox.
    if probe and getattr(settings, 'EMAIL_CHECK_MAILBOX', True) and mailbox_status(email) == 'missing':
        raise ValidationError(MISSING_MESSAGE.format(domain=domain, email=email), code='missing')
    return email
