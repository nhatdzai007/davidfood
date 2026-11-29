from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    def decorator(view):
        @login_required
        @wraps(view)
        def guarded(request, *args, **kwargs):
            user = request.user
            if user.role not in roles or not user.is_active:
                raise PermissionDenied('Bạn không có quyền truy cập chức năng này.')
            if user.role in ('restaurant', 'chef', 'shipper') and user.approval == 'rejected':
                raise PermissionDenied('Hồ sơ đối tác đã bị từ chối. Vui lòng liên hệ quản trị viên DavidFood nếu cần xét duyệt lại.')
            if user.role in ('restaurant', 'chef', 'shipper') and user.approval != 'approved':
                raise PermissionDenied('Tài khoản đối tác chưa được phê duyệt.')
            return view(request, *args, **kwargs)
        return guarded
    return decorator
