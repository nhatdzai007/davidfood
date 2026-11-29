from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Notification, Review, Complaint
from apps.accounts.models import AuditLog, User, PartnerApplication


def require_actor(user, *roles):
    if not user.is_authenticated or not user.is_active or user.role not in roles:
        raise PermissionDenied('Bạn không có quyền thực hiện thao tác này.')
    if user.role in ('restaurant', 'chef', 'shipper') and user.approval != 'approved':
        raise PermissionDenied('Tài khoản đối tác chưa được duyệt.')


def notify(user, title, link='/tai-khoan/', body=''):
    return Notification.objects.create(user=user, title=title, link=link, body=body)


def audit(user, action, obj, detail=None):
    return AuditLog.objects.create(actor=user, action=action, object_type=obj._meta.label,
                                   object_id=str(obj.pk), detail=detail or {})


@transaction.atomic
def approve_partner(actor, user_id, decision):
    require_actor(actor, 'admin')
    user = User.objects.select_for_update().get(pk=user_id)
    if user.role not in ('restaurant', 'chef', 'shipper') or decision not in ('approved', 'rejected'):
        raise ValidationError('Yêu cầu phê duyệt không hợp lệ.')
    user.approval = decision
    user.save(update_fields=['approval'])
    PartnerApplication.objects.filter(user=user).update(reviewed_by=actor, reviewed_at=timezone.now())
    user.restaurants.update(approved=decision == 'approved')
    from apps.chefs.models import Chef
    Chef.objects.filter(user=user).update(approved=decision == 'approved')
    audit(actor, 'Phê duyệt đối tác', user, {'decision': decision})
    notify(user, 'Tài khoản đối tác ' + user.get_approval_display())
    return user


@transaction.atomic
def submit_review(user, obj, stars, content, image=None):
    require_actor(user, 'customer')
    if obj.customer_id != user.pk:
        raise PermissionDenied('Giao dịch không thuộc tài khoản của bạn.')
    if obj.status != 'completed' or not 1 <= stars <= 5 or not content.strip():
        raise ValidationError('Chỉ đánh giá giao dịch hoàn thành, với 1–5 sao và nội dung.')
    key = 'order' if obj._meta.model_name == 'order' else 'booking'
    values = {'stars': stars, 'content': content, 'user': user}
    if image:
        values['image'] = image
    review, _ = Review.objects.update_or_create(**{key: obj}, defaults=values)
    audit(user, 'Đánh giá giao dịch', review)
    return review


def submit_complaint(user, obj, kind, content, image=None):
    require_actor(user, 'customer')
    if obj.customer_id != user.pk:
        raise PermissionDenied('Giao dịch không thuộc tài khoản của bạn.')
    if len(content.strip()) < 10 or kind not in dict(Complaint._meta.get_field('kind').choices):
        raise ValidationError('Vui lòng nhập ít nhất 10 ký tự và chọn loại khiếu nại.')
    key = 'order' if obj._meta.model_name == 'order' else 'booking'
    complaint = Complaint.objects.create(user=user, kind=kind, content=content, image=image or '', **{key: obj})
    for admin in User.objects.filter(role='admin', is_active=True):
        notify(admin, 'Khiếu nại mới: ' + obj.code, '/quan-tri/quan-ly/complaint/')
    return complaint
