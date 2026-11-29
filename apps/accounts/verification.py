"""E-mail verification: a signed, expiring link plus a 6-digit one-time code, sent together in one e-mail.

Self-registered accounts cannot log in until one of them is used, so every account belongs to a real mailbox.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from .models import User

SALT = 'foodiehome.verify-email'
MAX_AGE = 3 * 24 * 3600          # link
CODE_MINUTES = 15                # code
MAX_ATTEMPTS = 5                 # wrong codes before a new one must be requested
RESEND_SECONDS = 60
SESSION_KEY = 'verify_uid'       # the not-yet-verified account this browser is confirming


def make_token(user):
    return signing.dumps({'uid': user.pk, 'email': user.email}, salt=SALT)


def user_from_token(token):
    """Return the user for a valid link, or None if it is forged, expired or the e-mail has changed since."""
    try:
        data = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=data['uid'], email=data['email']).first()


def _code_hash(user, code):
    # bound to the account and its current e-mail: changing the address invalidates the code
    return salted_hmac(SALT, f'{user.pk}:{user.email.lower()}:{code}').hexdigest()


def _new_code(user):
    code = f'{secrets.randbelow(10 ** 6):06d}'
    user.email_code_hash, user.email_code_sent_at, user.email_code_attempts = _code_hash(user, code), timezone.now(), 0
    user.save(update_fields=['email_code_hash', 'email_code_sent_at', 'email_code_attempts', 'updated_at'])
    return code


def seconds_until_resend(user):
    if not user.email_code_sent_at:
        return 0
    return max(0, int(RESEND_SECONDS - (timezone.now() - user.email_code_sent_at).total_seconds()))


def send_verification(request, user):
    code = _new_code(user)
    link = request.build_absolute_uri(reverse('verify_email', args=[make_token(user)]))
    context = {'user': user, 'link': link, 'code': code, 'days': MAX_AGE // 86400, 'minutes': CODE_MINUTES}
    send_mail(f'{code} là mã xác thực email DavidFood', render_to_string('registration/verify_email.txt', context),
              settings.DEFAULT_FROM_EMAIL, [user.email], html_message=render_to_string('registration/verify_email.html', context))


def check_code(user, code):
    """(True, '') when `code` is right; otherwise (False, reason shown to the visitor). Wrong guesses are counted."""
    code = ''.join(ch for ch in (code or '') if ch.isdigit())
    if not user.email_code_hash or not user.email_code_sent_at:
        return False, 'Chưa có mã xác thực, hãy bấm “Gửi lại mã”.'
    if timezone.now() - user.email_code_sent_at > timedelta(minutes=CODE_MINUTES):
        return False, f'Mã đã hết hạn sau {CODE_MINUTES} phút, hãy bấm “Gửi lại mã”.'
    if user.email_code_attempts >= MAX_ATTEMPTS:
        return False, 'Bạn đã nhập sai quá nhiều lần, hãy bấm “Gửi lại mã” để nhận mã mới.'
    if len(code) != 6 or not constant_time_compare(_code_hash(user, code), user.email_code_hash):
        User.objects.filter(pk=user.pk).update(email_code_attempts=user.email_code_attempts + 1)
        user.email_code_attempts += 1
        left = MAX_ATTEMPTS - user.email_code_attempts
        return False, f'Mã không đúng. Bạn còn {left} lần thử.' if left else 'Mã không đúng. Hãy bấm “Gửi lại mã” để nhận mã mới.'
    return True, ''


def mark_verified(user):
    user.email_verified, user.email_code_hash, user.email_code_attempts = True, '', 0
    user.save(update_fields=['email_verified', 'email_code_hash', 'email_code_attempts', 'updated_at'])
