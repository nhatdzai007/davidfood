"""Bounce check after the verification e-mail is sent: "Email không tồn tại" even where port 25 is blocked.

When the address does not exist, the receiving server (e.g. Gmail: "Address not found … 550 5.1.1") returns a
delivery-failure report to the sending mailbox. We look for that report over IMAP in the same mailbox that sends
the e-mails (EMAIL_HOST_USER; a Gmail app password also works for IMAP).
"""
import email as email_lib
import imaplib
import logging
import time
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.core.cache import cache

from .email_check import MISSING_TEXT

logger = logging.getLogger(__name__)
BOUNCED = 'email-bounced:{}'
THROTTLE_SECONDS = 8


def imap_host():
    host = getattr(settings, 'EMAIL_IMAP_HOST', '')
    if not host and 'gmail.com' in (settings.EMAIL_HOST or ''):
        host = 'imap.gmail.com'
    return host


def enabled():
    return bool(imap_host() and settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD
                and settings.EMAIL_BACKEND.endswith('smtp.EmailBackend'))


def mark_bounced(address):
    cache.set(BOUNCED.format(address.lower()), True, 7 * 86400)


def is_bounced(address):
    return bool(cache.get(BOUNCED.format(address.lower())))


def clear(address):
    cache.delete(BOUNCED.format(address.lower()))


def _text(message):
    parts = message.walk() if message.is_multipart() else [message]
    out = []
    for part in parts:
        if part.get_content_maintype() in ('text', 'message') or part.get_content_type() == 'message/delivery-status':
            payload = part.get_payload(decode=True)
            if payload:
                out.append(payload.decode(part.get_content_charset() or 'utf-8', 'replace'))
            elif isinstance(part.get_payload(), list):   # message/delivery-status keeps its fields as sub-messages
                out.extend(str(p) for p in part.get_payload())
    return '\n'.join(out)


def find_bounce(address, since):
    """True if a "no such mailbox" report for `address` arrived after `since`; False if none; None if it can't be checked."""
    if not enabled():
        return None
    try:
        with imaplib.IMAP4_SSL(imap_host(), 993, timeout=10) as imap:
            imap.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            imap.select('INBOX', readonly=True)
            day = (since - timedelta(days=1)).strftime('%d-%b-%Y')
            status, data = imap.search(None, 'SINCE', day, 'OR', 'FROM', '"mailer-daemon"', 'FROM', '"postmaster"', 'TEXT', f'"{address}"')
            if status != 'OK':
                return None
            for num in reversed(data[0].split()[-20:]):
                status, fetched = imap.fetch(num, '(INTERNALDATE BODY.PEEK[])')
                if status != 'OK' or not fetched or not isinstance(fetched[0], tuple):
                    continue
                arrived = imaplib.Internaldate2tuple(fetched[0][0])
                if arrived and datetime.fromtimestamp(time.mktime(arrived), tz=dt_timezone.utc) < since - timedelta(minutes=2):
                    continue   # an older bounce, e.g. from a previous sign-up with this address
                body = _text(email_lib.message_from_bytes(fetched[0][1]))
                if address.lower() in body.lower() and MISSING_TEXT.search(body):
                    return True
            return False
    except (imaplib.IMAP4.error, OSError) as error:
        logger.warning('Bounce check over IMAP failed: %s', error)
        return None


def check(user):
    """Throttled bounce check for the account's current address; remembers a bounce for a week."""
    if is_bounced(user.email):
        return True
    if not user.email_code_sent_at or not cache.add(f'bounce-check:{user.pk}', 1, THROTTLE_SECONDS):
        return False
    found = find_bounce(user.email, user.email_code_sent_at)
    if found:
        mark_bounced(user.email)
    return bool(found)
