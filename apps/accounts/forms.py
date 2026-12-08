from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, PasswordChangeForm
from django.core.cache import cache
from django.db import transaction
from django.db.models import ProtectedError, Q
from apps.core.client_ip import rate_limit_ip
from apps.core.forms import StyledFormMixin, StyledModelForm
from .email_check import check_email
from .models import User, Address, Preference, PartnerApplication


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.EmailField(label='Email')
    password = forms.CharField(label='Mật khẩu', widget=forms.PasswordInput)
    error_messages = {'invalid_login': 'Email hoặc mật khẩu không đúng.', 'inactive': 'Tài khoản đã bị khóa.',
                      'unverified': 'Email của tài khoản này chưa được xác thực. Hãy nhập mã 6 số trong email chúng mình đã gửi.'}
    unverified = False

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if settings.EMAIL_VERIFICATION and not user.email_verified:
            # The password was right, so this browser may continue to the code page for this account.
            from .verification import SESSION_KEY
            self.request.session[SESSION_KEY] = user.pk
            self.unverified = True
            raise forms.ValidationError(self.error_messages['unverified'], code='unverified')


PROBES_PER_HOUR = 20


def may_probe(request):
    """Asking mail servers whether a mailbox exists is limited per visitor, so the form can't be used to sweep addresses."""
    if request is None:
        return True
    key = f'email-probe:{rate_limit_ip(request)}'
    cache.add(key, 0, 3600)
    try:
        return cache.incr(key) <= PROBES_PER_HOUR
    except ValueError:   # expired between add and incr
        return True


def unique_checked_email(value, exclude_pk=None, request=None, allow_unverified=False):
    """Strict format + a domain that receives mail + a mailbox that exists (when checkable) + not already registered.
    With `allow_unverified`, an address only counts as taken once its owner has entered the 6-digit code."""
    def taken(address):
        users = User.objects.filter(email__iexact=address).exclude(pk=exclude_pk)
        return (users.filter(email_verified=True) if allow_unverified else users).exists()
    # Duplicates first: no DNS/SMTP lookups for an address that is already registered.
    if taken((value or '').strip()):
        raise forms.ValidationError('Email đã được sử dụng.')
    email = check_email(value, probe=may_probe(request))
    if taken(email):
        raise forms.ValidationError('Email đã được sử dụng.')
    return email


def release_unverified(email, phone=''):
    """Like other sites, a sign-up nobody confirmed does not keep the address (or phone): the next sign-up replaces it.
    Unverified accounts cannot log in, so they hold no orders or bookings; anything protected is left alone."""
    match = Q(email__iexact=email) | (Q(phone=phone) if phone else Q(pk__in=[]))
    for old in User.objects.filter(match, email_verified=False, is_staff=False, is_superuser=False):
        try:
            with transaction.atomic():
                old.delete()
        except ProtectedError:
            pass


class RegistrationForm(StyledFormMixin, UserCreationForm):
    role = forms.ChoiceField(label='Bạn muốn tham gia với vai trò', choices=[x for x in User._meta.get_field('role').choices if x[0] != 'admin'])

    class Meta:
        model = User
        fields = ['full_name', 'email', 'phone', 'role', 'password1', 'password2']

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        email = self.fields['email']
        email.help_text = ('Dùng email thật bạn đang dùng: chúng mình gửi mã xác thực 6 số tới đây, phải xác thực mới đăng nhập được.'
                           if settings.EMAIL_VERIFICATION else 'Email chưa từng đăng ký DavidFood. Bạn dùng email này để đăng nhập.')
        email.widget.attrs.update({'autocomplete': 'email', 'inputmode': 'email', 'placeholder': 'ten.ban@gmail.com'})
        email.validators = []   # check_email gives specific Vietnamese messages instead of Django's generic one

    def clean_email(self):
        if not settings.EMAIL_VERIFICATION:
            # No verification: only a valid format and an address nobody has registered yet.
            from .email_check import normalize, check_format
            email = normalize(self.cleaned_data['email'])
            check_format(email)
            # A sign-up left unconfirmed under the old code flow does not hold the address: save() replaces it.
            if User.objects.filter(email__iexact=email, email_verified=True).exists():
                raise forms.ValidationError('Email đã được sử dụng.')
            return email
        return unique_checked_email(self.cleaned_data['email'], request=self.request, allow_unverified=True)

    def clean_phone(self):
        phone = self.cleaned_data['phone']
        if User.objects.filter(phone=phone, email_verified=True).exists():
            raise forms.ValidationError('Số điện thoại đã được sử dụng.')
        return phone

    def validate_unique(self):
        """Email and phone are checked above, where a sign-up nobody confirmed does not count as taken."""

    @transaction.atomic
    def save(self, commit=True):
        release_unverified(self.cleaned_data['email'], self.cleaned_data.get('phone', ''))
        user = super().save(commit=False)
        user.username = self.cleaned_data['email']
        user.approval = 'approved' if user.role == 'customer' else 'pending'
        user.email_verified = not settings.EMAIL_VERIFICATION
        user.save()
        Preference.objects.create(user=user)
        if user.role != 'customer':
            PartnerApplication.objects.create(user=user)
        if user.role == 'shipper':
            from apps.commerce.models import DeliveryProfile
            DeliveryProfile.objects.create(user=user)
        from apps.core.services import notify
        notify(user, 'Chào mừng bạn đến với DavidFood!')
        return user


class VerifyCodeForm(StyledFormMixin, forms.Form):
    code = forms.CharField(max_length=12, widget=forms.TextInput(attrs={
        'inputmode': 'numeric', 'autocomplete': 'one-time-code', 'pattern': r'[0-9 ]*', 'placeholder': '••••••', 'class': 'form-control otp-input'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].label = 'Mã xác thực (6 số)'   # after the mixin, whose shared labels call `code` just "Mã"


class ChangeEmailForm(StyledFormMixin, forms.Form):
    """Typed the wrong address at sign-up: fix it before verifying (only for accounts not verified yet)."""
    email = forms.EmailField(label='Email mới', validators=[])

    def __init__(self, *args, user=None, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user, self.request = user, request
        self.fields['email'].validators = []

    def clean_email(self):
        return unique_checked_email(self.cleaned_data['email'], exclude_pk=self.user.pk, request=self.request)


class ProfileForm(StyledModelForm):
    class Meta:
        model = User
        fields = ['full_name', 'phone', 'avatar']


class AddressForm(StyledModelForm):
    class Meta:
        model = Address
        fields = ['label', 'recipient', 'phone', 'street', 'district', 'latitude', 'longitude', 'is_default']
        # Coordinates come from the map pin of the address picker (templates/account/addresses.html), not typed by hand.
        widgets = {'latitude': forms.HiddenInput, 'longitude': forms.HiddenInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['street'].label = 'Số nhà, tên đường, tòa nhà'
        self.fields['street'].widget.attrs['placeholder'] = 'VD: 2 Phạm Văn Bạch, tầng 3'
        self.fields['district'].label = 'Phường / Quận'
        self.fields['label'].widget.attrs['placeholder'] = 'Nhà riêng, Công ty…'
        for name in ('latitude', 'longitude'):      # hidden: a missing pin is reported once, in words, by clean()
            self.fields[name].required = False

    def clean(self):
        data = super().clean()
        if data.get('latitude') is None or data.get('longitude') is None:
            raise forms.ValidationError('Hãy ghim vị trí trên bản đồ (bấm "Dùng vị trí hiện tại" hoặc kéo bản đồ tới nhà bạn) trước khi lưu.')
        return data


class PreferenceForm(StyledModelForm):
    class Meta:
        model = Preference
        fields = ['categories', 'taste', 'avoid', 'vegetarian', 'budget']

    def clean_budget(self):
        if self.cleaned_data['budget'] <= 0:
            raise forms.ValidationError('Ngân sách phải lớn hơn 0.')
        return self.cleaned_data['budget']


class ChangePasswordForm(StyledFormMixin, PasswordChangeForm):
    """Django password validation with common styling."""
