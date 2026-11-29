"""Sign-up e-mail: strict format, a domain that receives mail, and a 6-digit code/link before the account can be used."""
import re
from datetime import timedelta
from unittest import mock

import dns.resolver
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from apps.accounts import email_check
from apps.accounts.email_check import check_email, check_format, domain_status
from apps.accounts.models import User
from apps.accounts.verification import MAX_ATTEMPTS, SESSION_KEY, make_token
from .base import BusinessCase

PASSWORD = 'Matkhau@2026x'


def code_in(message):
    return re.search(r'\b(\d{6})\b', message.body).group(1)


class EmailFormatTests(SimpleTestCase):
    def test_valid_addresses(self):
        for email in ('ten.ban@gmail.com', 'a_b+food@fpt.edu.vn', 'x@greenwich.edu.vn', 'An.Nguyen@One-ID.vn'.lower()):
            check_format(email)

    def test_invalid_addresses(self):
        for email in ('khong-co-a-cong', 'a@b', 'a@@gmail.com', '.ab@gmail.com', 'ab.@gmail.com', 'a..b@gmail.com',
                      'tên@gmail.com', 'a@-gmail.com', 'a@gmail.c', 'a@gmail.123', 'a b@gmail.com', 'a@gmail..com'):
            with self.assertRaises(ValidationError, msg=email):
                check_format(email)

    @override_settings(EMAIL_CHECK_DNS=False)
    def test_typos_and_disposable(self):
        with self.assertRaisesMessage(ValidationError, 'ban@gmail.com'):
            check_email('Ban@Gmial.com')
        with self.assertRaisesMessage(ValidationError, 'email tạm thời'):
            check_email('x@mailinator.com')
        self.assertEqual(check_email('  Ten.Ban@Gmail.com '), 'ten.ban@gmail.com')


class Record:
    def __init__(self, exchange):
        self.exchange = exchange


@override_settings(EMAIL_CHECK_DNS=True)
class EmailDomainTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def resolve(self, answers):
        """answers: {(domain, type): list | exception class}"""
        def fake(_self, domain, kind, *args, **kwargs):
            result = answers.get((domain, kind), dns.resolver.NoAnswer)
            if isinstance(result, type) and issubclass(result, BaseException):
                raise result()
            return result
        return mock.patch.object(dns.resolver.Resolver, 'resolve', fake)

    def test_domain_with_mx_is_accepted(self):
        with self.resolve({('gmail.com', 'MX'): [Record('gmail-smtp-in.l.google.com.')]}):
            self.assertEqual(domain_status('gmail.com'), 'ok')
            self.assertEqual(check_email('ban@gmail.com'), 'ban@gmail.com')

    def test_missing_domain_is_rejected(self):
        with self.resolve({('khong-ton-tai-xyz.vn', 'MX'): dns.resolver.NXDOMAIN}):
            with self.assertRaisesMessage(ValidationError, 'không tồn tại'):
                check_email('ban@khong-ton-tai-xyz.vn')

    def test_null_mx_and_no_address_are_rejected(self):
        with self.resolve({('example.com', 'MX'): [Record('.')]}):
            with self.assertRaisesMessage(ValidationError, 'không nhận email'):
                check_email('ban@example.com')
        with self.resolve({}):   # no MX, no A/AAAA
            self.assertEqual(domain_status('trong.vn'), 'no_mail')

    def test_domain_without_mx_but_with_address_is_accepted(self):
        with self.resolve({('cong-ty.vn', 'A'): ['1.2.3.4']}):
            self.assertEqual(domain_status('cong-ty.vn'), 'ok')

    def test_dns_outage_does_not_block_sign_up(self):
        with self.resolve({('gmail.com', 'MX'): dns.exception.Timeout}):
            self.assertEqual(check_email('ban@gmail.com'), 'ban@gmail.com')

    def test_results_are_cached(self):
        with self.resolve({('gmail.com', 'MX'): [Record('mx.google.com.')]}):
            domain_status('gmail.com')
        with mock.patch.object(dns.resolver.Resolver, 'resolve', side_effect=AssertionError('no second lookup')):
            self.assertEqual(domain_status('gmail.com'), 'ok')


class SignUpVerificationTests(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def register(self, email='moi@gmail.com'):
        return self.client.post('/tai-khoan/dang-ky/', {'full_name': 'Khách Mới', 'email': email, 'phone': '0987654321',
            'role': 'customer', 'password1': PASSWORD, 'password2': PASSWORD})

    def new_user(self):
        return User.objects.get(phone='0987654321')

    def test_register_sends_code_and_link_but_does_not_log_in(self):
        response = self.register()
        self.assertRedirects(response, '/tai-khoan/xac-thuc-email/')
        user = self.new_user()
        self.assertFalse(user.email_verified)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['moi@gmail.com'])
        self.assertIn(code_in(message), message.subject)
        self.assertIn('/xac-thuc-email/', message.body)
        self.assertNotIn(code_in(message), user.email_code_hash)   # only a keyed hash is stored
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'moi@gmail.com')

    def test_invalid_email_is_rejected_at_sign_up(self):
        for email in ('moi@gmial.com', 'moi..x@gmail.com', 'moi@yopmail.com'):
            response = self.register(email)
            self.assertEqual(response.status_code, 200, email)
        self.assertFalse(User.objects.filter(phone='0987654321').exists())
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(self.register('moi..x@gmail.com'), 'hai dấu chấm liền nhau')

    def test_right_code_verifies_and_logs_in(self):
        self.register()
        code = code_in(mail.outbox[0])
        response = self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': f'{code[:3]} {code[3:]}'})
        self.assertRedirects(response, '/tai-khoan/')
        user = self.new_user()
        self.assertTrue(user.email_verified)
        self.assertEqual(user.email_code_hash, '')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_wrong_codes_are_limited(self):
        self.register()
        code = code_in(mail.outbox[0])
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(MAX_ATTEMPTS):
            self.assertContains(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': wrong}), 'Mã không đúng')
        response = self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': code})
        self.assertContains(response, 'sai quá nhiều lần')
        self.assertFalse(self.new_user().email_verified)

    def test_expired_code_is_refused(self):
        self.register()
        code = code_in(mail.outbox[0])
        User.objects.filter(pk=self.new_user().pk).update(email_code_sent_at=timezone.now() - timedelta(minutes=16))
        self.assertContains(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': code}), 'hết hạn')

    def test_link_verifies(self):
        self.register()
        link = next(line for line in mail.outbox[0].body.splitlines() if '/xac-thuc-email/' in line).strip()
        self.assertRedirects(self.client.get(link.split('testserver', 1)[1]), '/tai-khoan/')
        self.assertTrue(self.new_user().email_verified)

    def test_tampered_link_rejected(self):
        self.register()
        self.client.get(f'/tai-khoan/xac-thuc-email/{make_token(self.new_user())}x/')
        self.assertFalse(self.new_user().email_verified)

    def test_login_is_blocked_until_verified(self):
        self.register()
        self.client.logout()
        self.client.session.flush()
        response = self.client.post('/tai-khoan/dang-nhap/', {'username': 'moi@gmail.com', 'password': PASSWORD})
        self.assertContains(response, 'chưa được xác thực')
        self.assertContains(response, '/tai-khoan/xac-thuc-email/')
        self.assertNotIn('_auth_user_id', self.client.session)
        # the right password lets this browser continue to the code page
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'moi@gmail.com')
        # a wrong password never does
        other = self.client_class()
        other.post('/tai-khoan/dang-nhap/', {'username': 'moi@gmail.com', 'password': 'sai-mat-khau'})
        self.assertRedirects(other.get('/tai-khoan/xac-thuc-email/'), '/tai-khoan/dang-nhap/')

    def test_resend_is_throttled_and_replaces_the_code(self):
        self.register()
        first = code_in(mail.outbox[0])
        self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'resend'})
        self.assertEqual(len(mail.outbox), 1)   # within 60 s
        User.objects.filter(pk=self.new_user().pk).update(email_code_sent_at=timezone.now() - timedelta(seconds=61))
        self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'resend'})
        self.assertEqual(len(mail.outbox), 2)
        second = code_in(mail.outbox[1])
        if first != second:
            self.assertContains(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': first}), 'Mã không đúng')
        self.assertRedirects(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': second}), '/tai-khoan/')

    def test_change_mistyped_email(self):
        self.register('moi@gmail.com')
        old_code = code_in(mail.outbox[0])
        self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'email', 'email': 'dung@gmail.com'})
        user = self.new_user()
        self.assertEqual((user.email, user.username), ('dung@gmail.com', 'dung@gmail.com'))
        self.assertEqual(mail.outbox[-1].to, ['dung@gmail.com'])
        # the old code was bound to the old address
        self.assertFalse(user.email_verified)
        self.assertRedirects(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': code_in(mail.outbox[-1])}), '/tai-khoan/')
        self.assertNotEqual(old_code, None)

    def test_unconfirmed_sign_up_does_not_keep_the_email(self):
        # someone (or the owner, on another device) signed up but never entered the code
        self.register()
        first = self.new_user()
        self.client.logout()
        self.client.session.flush()
        response = self.register()
        self.assertRedirects(response, '/tai-khoan/xac-thuc-email/')
        second = self.new_user()
        self.assertNotEqual(first.pk, second.pk)
        self.assertFalse(User.objects.filter(pk=first.pk).exists())
        self.assertRedirects(self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'code', 'code': code_in(mail.outbox[-1])}), '/tai-khoan/')

    def test_confirmed_email_and_phone_stay_taken(self):
        response = self.client.post('/tai-khoan/dang-ky/', {'full_name': 'Khách', 'email': self.customer.email, 'phone': self.customer.phone,
            'role': 'customer', 'password1': PASSWORD, 'password2': PASSWORD})
        self.assertContains(response, 'Email đã được sử dụng')
        self.assertContains(response, 'Số điện thoại đã được sử dụng')

    def test_change_email_still_checked(self):
        self.register()
        response = self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'email', 'email': self.customer.email})
        self.assertContains(response, 'Email đã được sử dụng')

    def test_verified_accounts_log_in_normally(self):
        response = self.client.post('/tai-khoan/dang-nhap/', {'username': self.customer.email, 'password': 'Secret@12345'})
        self.assertEqual(response.status_code, 302)

    def test_unverified_customer_cannot_checkout(self):
        self.customer.email_verified = False
        self.customer.save()
        with self.assertRaises(ValidationError):
            self.new_order()

    def test_code_page_labels(self):
        self.register()
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'Mã xác thực (6 số)')

    def test_page_without_pending_account_goes_to_login(self):
        self.assertRedirects(self.client.get('/tai-khoan/xac-thuc-email/'), '/tai-khoan/dang-nhap/')


class FakeSMTP:
    """smtplib.SMTP stand-in: answers RCPT from a {address: (code, text)} table (anything else: 250)."""
    answers, connect_error = {}, None

    def __init__(self, host, port, timeout=None, local_hostname=None):
        if FakeSMTP.connect_error:
            raise FakeSMTP.connect_error

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo_or_helo_if_needed(self):
        pass

    def mail(self, sender):
        assert sender == ''   # null sender: a probe never sends mail

    def rcpt(self, address):
        if address.startswith('df-'):
            return FakeSMTP.answers.get('*random*', (550, b'5.1.1 The email account that you tried to reach does not exist.'))
        return FakeSMTP.answers.get(address, (250, b'2.1.5 OK'))

    def rset(self):
        pass


def fake_smtp(case, hosts=('gmail-smtp-in.l.google.com',)):
    cache.clear()
    FakeSMTP.answers, FakeSMTP.connect_error = {}, None
    for patch in (mock.patch('apps.accounts.email_check.smtplib.SMTP', FakeSMTP),
                  mock.patch('apps.accounts.email_check.mx_hosts', return_value=list(hosts))):
        patch.start()
        case.addCleanup(patch.stop)


MISSING = (550, b'5.1.1 The email account that you tried to reach does not exist.')


@override_settings(EMAIL_CHECK_DNS=False, EMAIL_CHECK_MAILBOX=True)
class MailboxProbeTests(SimpleTestCase):
    def setUp(self):
        fake_smtp(self)

    def test_missing_mailbox_says_email_does_not_exist(self):
        FakeSMTP.answers = {'khongco@gmail.com': MISSING}
        with self.assertRaisesMessage(ValidationError, 'Email không tồn tại'):
            check_email('khongco@gmail.com')

    def test_existing_mailbox_passes(self):
        self.assertEqual(email_check.mailbox_status('co.that@gmail.com'), 'exists')
        self.assertEqual(check_email('co.that@gmail.com'), 'co.that@gmail.com')

    def test_catch_all_server_is_unknown_not_exists(self):
        FakeSMTP.answers = {'*random*': (250, b'OK')}
        self.assertEqual(email_check.mailbox_status('ai.cung.duoc@congty.vn'), 'unknown')

    def test_policy_refusal_is_not_reported_as_missing(self):
        FakeSMTP.answers = {'ban@gmail.com': (550, b'5.7.1 Our system has detected an unusual rate of mail from your IP')}
        self.assertEqual(email_check.mailbox_status('ban@gmail.com'), 'unknown')
        self.assertEqual(check_email('ban@gmail.com'), 'ban@gmail.com')

    def test_blocked_port_25_steps_aside_quickly(self):
        FakeSMTP.connect_error = TimeoutError('timed out')
        self.assertEqual(email_check.mailbox_status('a@gmail.com'), 'unknown')
        FakeSMTP.connect_error = AssertionError('must not try again while port 25 is known blocked')
        self.assertEqual(email_check.mailbox_status('b@gmail.com'), 'unknown')

    def test_probe_can_be_skipped(self):
        FakeSMTP.answers = {'khongco@gmail.com': MISSING}
        self.assertEqual(check_email('khongco@gmail.com', probe=False), 'khongco@gmail.com')


@override_settings(EMAIL_CHECK_MAILBOX=True)
class MailboxCheckAtSignUpTests(BusinessCase):
    def setUp(self):
        super().setUp()
        fake_smtp(self, hosts=('mx.test',))

    def post(self, email):
        return self.client.post('/tai-khoan/dang-ky/', {'full_name': 'Khách', 'email': email, 'phone': '0987654321',
            'role': 'customer', 'password1': PASSWORD, 'password2': PASSWORD})

    def test_sign_up_with_missing_mailbox_is_refused(self):
        FakeSMTP.answers = {'khongco@gmail.com': MISSING}
        self.assertContains(self.post('khongco@gmail.com'), 'Email không tồn tại')
        self.assertFalse(User.objects.filter(email='khongco@gmail.com').exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_probes_are_rate_limited_per_visitor(self):
        from apps.accounts.forms import PROBES_PER_HOUR
        FakeSMTP.answers = {'khongco@gmail.com': MISSING}
        for _ in range(PROBES_PER_HOUR):
            cache.delete('email-mailbox:khongco@gmail.com')
            self.assertContains(self.post('khongco@gmail.com'), 'Email không tồn tại')
        cache.delete('email-mailbox:khongco@gmail.com')
        # past the limit the mail server is no longer asked; the code/bounce check decides
        self.assertRedirects(self.post('khongco@gmail.com'), '/tai-khoan/xac-thuc-email/')


class BounceTests(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def register(self):
        self.client.post('/tai-khoan/dang-ky/', {'full_name': 'Khách', 'email': 'sai.dia.chi@gmail.com', 'phone': '0987654321',
            'role': 'customer', 'password1': PASSWORD, 'password2': PASSWORD})
        return User.objects.get(phone='0987654321')

    def test_refused_at_send_time_shows_email_does_not_exist(self):
        from smtplib import SMTPRecipientsRefused
        with mock.patch('apps.accounts.verification.send_mail',
                        side_effect=SMTPRecipientsRefused({'sai.dia.chi@gmail.com': (550, b'5.1.1 user unknown')})):
            self.register()
        page = self.client.get('/tai-khoan/xac-thuc-email/')
        self.assertContains(page, 'data-bounced')
        self.assertContains(page, 'Email không tồn tại')
        self.assertContains(page, 'data-change-email open')
        self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'resend'})   # resending to it is pointless
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'Hãy đổi sang email khác')

    def test_status_endpoint_reports_a_bounce(self):
        user = self.register()
        with mock.patch('apps.accounts.bounces.enabled', return_value=True), \
             mock.patch('apps.accounts.bounces.find_bounce', return_value=True) as found:
            data = self.client.get('/tai-khoan/xac-thuc-email/trang-thai/').json()
        self.assertEqual(data, {'pending': True, 'bounced': True, 'checkable': True})
        found.assert_called_once_with('sai.dia.chi@gmail.com', user.email_code_sent_at)
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'data-bounced')

    def test_changing_email_clears_the_bounce(self):
        from apps.accounts import bounces
        self.register()
        bounces.mark_bounced('sai.dia.chi@gmail.com')
        self.assertContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'data-bounced')
        self.client.post('/tai-khoan/xac-thuc-email/', {'action': 'email', 'email': 'dung.roi@gmail.com'})
        self.assertNotContains(self.client.get('/tai-khoan/xac-thuc-email/'), 'data-bounced')

    def test_find_bounce_reads_the_delivery_report(self):
        from apps.accounts import bounces
        report = (b'From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>\r\nSubject: Delivery Status Notification (Failure)\r\n'
                  b'Content-Type: text/plain; charset=utf-8\r\n\r\nAddress not found\r\nYour message was not delivered to '
                  b'sai.dia.chi@gmail.com because the address could not be found.\r\n'
                  b'550 5.1.1 The email account that you tried to reach does not exist.\r\n')
        imap = mock.MagicMock()
        imap.__enter__.return_value = imap
        imap.search.return_value = ('OK', [b'7'])
        arrived = timezone.now().strftime('%d-%b-%Y %H:%M:%S +0000').encode()
        imap.fetch.return_value = ('OK', [(b'7 (INTERNALDATE "' + arrived + b'" BODY[] {300}', report), b')'])
        with mock.patch('apps.accounts.bounces.enabled', return_value=True), \
             mock.patch('apps.accounts.bounces.imaplib.IMAP4_SSL', return_value=imap):
            since = timezone.now() - timedelta(minutes=1)
            self.assertTrue(bounces.find_bounce('sai.dia.chi@gmail.com', since))
            self.assertFalse(bounces.find_bounce('nguoi.khac@gmail.com', since))
