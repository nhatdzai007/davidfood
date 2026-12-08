from django.core.exceptions import ValidationError
from django.contrib.auth import authenticate
from django.test import Client
from django.urls import reverse
from django.core import mail
from apps.accounts.forms import RegistrationForm, ProfileForm, PreferenceForm
from apps.accounts.models import PartnerApplication
from apps.core.services import approve_partner
from .base import BusinessCase


class AccountTests(BusinessCase):
    def registration_data(self, **kwargs):
        data = {'full_name': 'Khách mới', 'email': 'new@example.com', 'phone': '0987654321', 'role': 'customer',
            'password1': 'GoodSecret@5678', 'password2': 'GoodSecret@5678'}
        data.update(kwargs)
        return data

    def test_password_is_hashed(self):
        self.assertNotEqual(self.customer.password, 'Secret@12345')
        self.assertTrue(self.customer.check_password('Secret@12345'))

    def test_email_login(self):
        self.assertEqual(authenticate(request=None, username=self.customer.email, password='Secret@12345'), self.customer)

    def test_email_login_case_insensitive(self):
        self.assertEqual(authenticate(request=None, username=self.customer.email.upper(), password='Secret@12345'), self.customer)

    def test_wrong_password_rejected(self):
        self.assertIsNone(authenticate(request=None, username=self.customer.email, password='wrong'))

    def test_unknown_email_rejected(self):
        self.assertIsNone(authenticate(request=None, username='missing@example.com', password='wrong'))

    def test_disabled_login_rejected(self):
        self.customer.is_active = False
        self.customer.save()
        response = self.client.post(reverse('login'), {'username': self.customer.email, 'password': 'Secret@12345'})
        self.assertContains(response, 'Tài khoản đã bị khóa')
        self.assertEqual(self.client.get(reverse('account')).status_code, 302)

    def test_disabled_login_wrong_password_stays_generic(self):
        self.customer.is_active = False
        self.customer.save()
        response = self.client.post(reverse('login'), {'username': self.customer.email, 'password': 'wrong-password'})
        self.assertContains(response, 'Email hoặc mật khẩu không đúng')
        self.assertNotContains(response, 'Tài khoản đã bị khóa')

    def test_customer_registration_creates_preferences(self):
        form = RegistrationForm(self.registration_data())
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.approval, 'approved')
        self.assertTrue(hasattr(user, 'preference'))
        self.assertTrue(user.notifications.exists())

    def test_partner_registration_pending(self):
        form = RegistrationForm(self.registration_data(role='chef'))
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.approval, 'pending')
        self.assertTrue(PartnerApplication.objects.filter(user=user).exists())

    def test_registration_cannot_grant_admin(self):
        self.assertFalse(RegistrationForm(self.registration_data(role='admin')).is_valid())

    def test_duplicate_email_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(email=self.customer.email.upper())).is_valid())

    def test_duplicate_phone_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(phone=self.customer.phone)).is_valid())

    def test_bad_email_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(email='bad')).is_valid())

    def test_bad_phone_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(phone='123')).is_valid())

    def test_password_mismatch_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(password2='AnotherSecret@123')).is_valid())

    def test_short_password_rejected(self):
        self.assertFalse(RegistrationForm(self.registration_data(password1='Ab@1', password2='Ab@1')).is_valid())

    def test_profile_cannot_change_role(self):
        form = ProfileForm({'full_name': 'Tên mới', 'phone': self.customer.phone, 'role': 'admin'}, instance=self.customer)
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.role, 'customer')

    def test_admin_approval_enables_partner(self):
        chef = self.users['chef']
        chef.approval = 'pending'
        chef.save()
        approve_partner(self.users['admin'], chef.pk, 'approved')
        chef.refresh_from_db()
        self.chef.refresh_from_db()
        self.assertEqual(chef.approval, 'approved')
        self.assertTrue(self.chef.approved)

    def test_customer_cannot_approve_partner(self):
        from django.core.exceptions import PermissionDenied
        with self.assertRaises(PermissionDenied):
            approve_partner(self.customer, self.users['chef'].pk, 'approved')

    def test_invalid_approval_decision(self):
        with self.assertRaises(ValidationError):
            approve_partner(self.users['admin'], self.users['chef'].pk, 'invalid')

    def test_login_logout_http(self):
        response = self.client.post(reverse('login'), {'username': self.customer.email, 'password': 'Secret@12345'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse('account')).status_code, 200)
        self.assertEqual(self.client.post(reverse('logout')).status_code, 302)
        self.assertEqual(self.client.get(reverse('account')).status_code, 302)

    def test_logout_get_not_allowed(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)

    def test_password_reset_emits_local_mail(self):
        response = self.client.post(reverse('password_reset'), {'email': self.customer.email})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/tai-khoan/dat-lai/', mail.outbox[0].body)

    def test_address_idor_rejected(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('addresses') + f'?edit={self.address2.pk}').status_code, 404)

    def test_address_delete_idor_rejected(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(reverse('delete_address', args=[self.address2.pk])).status_code, 404)
        self.assertTrue(self.users['customer2'].addresses.exists())

    def test_preferences_budget_positive(self):
        self.assertFalse(PreferenceForm({'budget': -1}, instance=self.customer.preference).is_valid())

    def test_csrf_required_for_cart(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        self.assertEqual(client.post(reverse('add_cart', args=[self.dish.pk]), {'quantity': 1}).status_code, 403)

    def test_csrf_required_for_approval(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['admin'])
        self.assertEqual(client.post(reverse('partner_approve', args=[self.users['chef'].pk]), {'decision': 'approved'}).status_code, 403)


from django.test import override_settings as _override
from apps.accounts.models import User


@_override(EMAIL_VERIFICATION=False)
class RegistrationNoVerifyTests(BusinessCase):
    """Default site setting: any e-mail not yet registered opens an account straight away, no code."""
    def form(self, email, phone='0987654321'):
        return {'full_name': 'Khách Mới', 'email': email, 'phone': phone, 'role': 'customer',
                'password1': 'MatKhauRatManh@2026', 'password2': 'MatKhauRatManh@2026'}

    def test_new_email_creates_account_and_logs_in(self):
        from django.core import mail
        response = self.client.post(reverse('register'), self.form('khach.moi@vidu.vn'))
        self.assertRedirects(response, reverse('account'))
        user = User.objects.get(email='khach.moi@vidu.vn')
        self.assertTrue(user.email_verified)
        self.assertEqual(mail.outbox, [])                                     # no code e-mail
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        self.assertNotContains(self.client.get(reverse('account')), 'Gửi lại email xác thực')

    def test_registered_email_is_refused(self):
        response = self.client.post(reverse('register'), self.form(self.customer.email.upper()))
        self.assertContains(response, 'Email đã được sử dụng.')
        self.assertEqual(User.objects.filter(email__iexact=self.customer.email).count(), 1)

    def test_old_unverified_account_can_log_in_and_order(self):
        from apps.commerce import services as svc
        self.customer.email_verified = False
        self.customer.save()
        response = self.client.post(reverse('login'), {'username': self.customer.email, 'password': 'Secret@12345'})
        self.assertRedirects(response, reverse('account'), fetch_redirect_response=False)
        svc.add_to_cart(self.customer, self.dish.pk)
        self.assertTrue(svc.checkout(self.customer, self.address.pk, 'cod').pk)


@_override(EMAIL_VERIFICATION=False)
class RegistrationReplacesUnverifiedTests(BusinessCase):
    def test_email_left_unverified_by_the_old_flow_can_register_again(self):
        old = User.objects.create_user(username='cu@gmail.com', email='cu@gmail.com', password='x', full_name='Cũ',
                                       phone='0911111111', role='customer', email_verified=False)
        response = self.client.post(reverse('register'), {'full_name': 'Mới', 'email': 'cu@gmail.com', 'phone': '0911111111',
            'role': 'customer', 'password1': 'MatKhauRatManh@2026', 'password2': 'MatKhauRatManh@2026'}, follow=True)
        self.assertContains(response, 'data-registered="Đăng ký thành công!')
        new = User.objects.get(email='cu@gmail.com')
        self.assertNotEqual(new.pk, old.pk)
        self.assertTrue(new.email_verified)
