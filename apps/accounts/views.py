import logging
from smtplib import SMTPException, SMTPRecipientsRefused
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET, require_POST
from django.db import transaction
from django.conf import settings
from . import bounces
from .email_check import MISSING_MESSAGE
from .forms import RegistrationForm, ProfileForm, AddressForm, PreferenceForm, VerifyCodeForm, ChangeEmailForm
from .models import Address, Preference, User
from .verification import (CODE_MINUTES, SESSION_KEY, check_code, mark_verified, seconds_until_resend, send_verification,
                           user_from_token)

logger = logging.getLogger(__name__)


def _send_verification(request, user):
    bounces.clear(user.email)
    try:
        send_verification(request, user)
        return True
    except SMTPRecipientsRefused:   # the mail server refused this address outright: it does not exist
        logger.info('Verification e-mail refused for %s', user.email)
        bounces.mark_bounced(user.email)
        return False
    except (SMTPException, OSError):
        logger.exception('Không gửi được email xác thực tới %s', user.email)
        return False


def register(request):
    if request.user.is_authenticated:
        return redirect('account')
    form = RegistrationForm(request.POST or None, request=request)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        if not settings.EMAIL_VERIFICATION:
            login(request, user, backend='apps.accounts.backends.EmailBackend')
            messages.success(request, f'Đăng ký thành công! Chào mừng {user.full_name}, tài khoản {user.email} đã được tạo.',
                             extra_tags='registered')
            return redirect('account')
        # No login yet: the account only opens once the code or link proves the mailbox is real and theirs.
        request.session[SESSION_KEY] = user.pk
        if _send_verification(request, user):
            messages.success(request, f'Đã tạo tài khoản. Chúng mình vừa gửi mã xác thực 6 số tới {user.email}.')
        elif not bounces.is_bounced(user.email):
            messages.error(request, 'Đã tạo tài khoản nhưng chưa gửi được email xác thực. Bấm “Gửi lại mã” để thử lại.')
        return redirect('verify_pending')
    return render(request, 'registration/register.html', {'form': form})


def _pending_user(request):
    """The unverified account this browser just registered or tried to log in to (password proven)."""
    if request.user.is_authenticated and not request.user.email_verified:
        return request.user
    uid = request.session.get(SESSION_KEY)
    return User.objects.filter(pk=uid, email_verified=False, is_active=True).first() if uid else None


def _finish(request, user, message):
    request.session.pop(SESSION_KEY, None)
    if not request.user.is_authenticated:
        login(request, user, backend='apps.accounts.backends.EmailBackend')
    note = ' Tài khoản đối tác đang chờ quản trị viên phê duyệt.' if user.role != 'customer' and user.approval == 'pending' else ''
    messages.success(request, message + note)
    return redirect('account')


def verify_pending(request):
    """Enter the 6-digit code, ask for a new one, or correct a mistyped address."""
    user = _pending_user(request)
    if user is None:
        if request.user.is_authenticated:
            return redirect('account')
        messages.error(request, 'Hãy đăng nhập bằng email và mật khẩu đã đăng ký để tiếp tục xác thực.')
        return redirect('login')
    action = request.POST.get('action') if request.method == 'POST' else None
    code_form = VerifyCodeForm(request.POST if action == 'code' else None)
    email_form = ChangeEmailForm(request.POST if action == 'email' else None, user=user, request=request)
    if action == 'code' and code_form.is_valid():
        ok, error = check_code(user, code_form.cleaned_data['code'])
        if ok:
            mark_verified(user)
            return _finish(request, user, 'Xác thực email thành công, chào mừng bạn đến với DavidFood!')
        code_form.add_error('code', error)
    elif action == 'resend':
        _resend(request, user)
        return redirect('verify_pending')
    elif action == 'email' and email_form.is_valid():
        user.email = user.username = email_form.cleaned_data['email']
        user.save(update_fields=['email', 'username', 'updated_at'])
        if _send_verification(request, user):
            messages.success(request, f'Đã đổi email và gửi mã mới tới {user.email}.')
        elif not bounces.is_bounced(user.email):
            messages.error(request, 'Đã đổi email nhưng chưa gửi được mã, hãy bấm “Gửi lại mã”.')
        return redirect('verify_pending')
    bounced = bounces.is_bounced(user.email)
    if bounced:
        email_form.initial['email'] = ''
    return render(request, 'registration/verify_pending.html', {
        'pending': user, 'bounced': bounced, 'bounce_message': MISSING_MESSAGE.format(domain=user.email.rpartition('@')[2], email=user.email),
        'watch_bounces': bounces.enabled() and not bounced, 'code_form': code_form, 'email_form': email_form, 'wait': seconds_until_resend(user),
        'minutes': CODE_MINUTES, 'console_mail': settings.EMAIL_BACKEND.endswith('console.EmailBackend')})


@require_GET
def verify_status(request):
    """Polled by the code page right after sending: has the address bounced as "does not exist"?"""
    user = _pending_user(request)
    if user is None:
        return JsonResponse({'pending': False})
    return JsonResponse({'pending': True, 'bounced': bounces.check(user), 'checkable': bounces.enabled()})


def _resend(request, user):
    wait = seconds_until_resend(user)
    if bounces.is_bounced(user.email):
        messages.error(request, MISSING_MESSAGE.format(domain=user.email.rpartition('@')[2], email=user.email) + ' Hãy đổi sang email khác.')
    elif wait:
        messages.error(request, f'Vui lòng đợi {wait} giây trước khi gửi lại.')
    elif not cache.add(f'verify-email-day:{user.pk}', 0, 86400) and cache.incr(f'verify-email-day:{user.pk}') > 10:
        messages.error(request, 'Bạn đã yêu cầu gửi lại quá nhiều lần hôm nay. Vui lòng thử lại vào ngày mai.')
    elif _send_verification(request, user):
        messages.success(request, f'Đã gửi mã mới tới {user.email}. Mã cũ không còn dùng được.')
    else:
        messages.error(request, 'Không gửi được email. Vui lòng thử lại sau.')


def verify_email(request, token):
    user = user_from_token(token)
    if not user:
        messages.error(request, 'Liên kết xác thực không hợp lệ hoặc đã hết hạn. Đăng nhập để nhận mã mới.')
    elif not user.email_verified:
        mark_verified(user)
        if request.session.get(SESSION_KEY) == user.pk or request.user == user:  # same browser that registered
            return _finish(request, user, 'Xác thực email thành công, chào mừng bạn đến với DavidFood!')
        messages.success(request, 'Đã xác thực email thành công. Bạn có thể đăng nhập ngay.')
    else:
        messages.success(request, 'Email này đã được xác thực trước đó.')
    return redirect('account' if request.user.is_authenticated else 'login')


@login_required
@require_POST
def resend_verification(request):
    if request.user.email_verified:
        messages.success(request, 'Email của bạn đã được xác thực.')
        return redirect('account')
    _resend(request, request.user)
    return redirect('verify_pending')


@login_required
def account(request):
    from apps.core.context_processors import WORKSPACES
    approved = request.user.role == 'admin' or request.user.approval == 'approved'
    return render(request, 'account/account.html', {'dashboard_target': WORKSPACES.get(request.user.role) if approved else None})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Đã cập nhật hồ sơ.')
        return redirect('profile')
    return render(request, 'shared/form.html', {'form': form, 'title': 'Hồ sơ cá nhân', 'subtitle': 'Thông tin của bạn luôn được bảo vệ.', 'submit': 'Lưu hồ sơ'})


@login_required
@transaction.atomic
def addresses(request):
    instance = get_object_or_404(Address, pk=request.GET['edit'], user=request.user) if request.GET.get('edit') else None
    form = AddressForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        if address.is_default:
            request.user.addresses.update(is_default=False)
        address.save()
        messages.success(request, 'Đã lưu địa chỉ.')
        return redirect('addresses')
    return render(request, 'account/addresses.html', {'form': form, 'addresses': request.user.addresses.all()})


@login_required
@require_POST
def delete_address(request, pk):
    get_object_or_404(Address, pk=pk, user=request.user).delete()
    messages.success(request, 'Đã xóa địa chỉ.')
    return redirect('addresses')


@login_required
def preferences(request):
    instance, _ = Preference.objects.get_or_create(user=request.user)
    form = PreferenceForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Đã lưu sở thích cho lần gợi ý tiếp theo.')
        return redirect('preferences')
    return render(request, 'shared/form.html', {'form': form, 'title': 'Khẩu vị của bạn', 'subtitle': 'Mỗi bữa ăn, một chút đúng ý hơn.', 'submit': 'Lưu sở thích'})
