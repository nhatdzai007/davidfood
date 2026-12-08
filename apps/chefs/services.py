from datetime import datetime, time, timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from apps.core.models import SystemSetting
from apps.core.services import require_actor, notify, audit
from .models import Chef, ServicePackage, Booking, Quote, BookingHistory


BUSY_STATES = ['confirmed', 'in_progress', 'awaiting_completion']
BUSY_MESSAGE = 'Đầu bếp đã bận trong khung giờ này, vui lòng chọn ngày giờ khác.'

# [SỬA] Sau khi kết ca, đầu bếp được tự động cộng thêm 30 phút nghỉ/di chuyển.
# Ví dụ lịch 14:30–16:30 thì đầu bếp bận tới 17:00: khách sau chỉ đặt được từ 17:00,
# không được đặt bắt đầu trong khoảng 16:30–16:59.
# Muốn đổi số phút thì chỉ cần sửa ở dòng này.
TRAVEL_GAP = timedelta(minutes=30)


def busy_slots(chef, day, exclude=None):
    """Booked (confirmed or ongoing) intervals of a chef on one local date, for showing before the customer submits."""
    midnight = timezone.make_aware(datetime.combine(day, time.min))
    items = Booking.objects.filter(chef=chef, status__in=BUSY_STATES, starts_at__lt=midnight + timedelta(days=1), ends_at__gt=midnight)
    if exclude:
        items = items.exclude(pk=exclude)
    # [SỬA] Giờ "bận" hiển thị cho khách đã cộng thêm 30 phút sau khi kết ca.
    # Ví dụ: lịch 14:30–16:30 sẽ hiện là bận 14:30–17:00.
    return [(timezone.localtime(b.starts_at), timezone.localtime(b.ends_at + TRAVEL_GAP)) for b in items.order_by('starts_at')]


def validate_schedule(chef, starts, ends, district, exclude=None, check_lead=True):
    if check_lead and starts < timezone.now() + timedelta(hours=float(SystemSetting.get_value('booking_lead_hours', '2'))):
        raise ValidationError('Vui lòng đặt trước ít nhất 2 giờ và không chọn thời gian quá khứ.')
    if ends <= starts or ends - starts > timedelta(hours=12):
        raise ValidationError('Thời lượng phải lớn hơn 0 và không quá 12 giờ.')
    if district is not None and district.strip() not in [x.strip() for x in chef.districts.split(',')]:
        raise ValidationError('Đầu bếp chưa phục vụ khu vực này.')
    local_start, local_end = timezone.localtime(starts), timezone.localtime(ends)
    if local_start.date() != local_end.date() or chef.days_off.filter(date=local_start.date()).exists():
        raise ValidationError('Đầu bếp nghỉ ngày này hoặc thời gian kéo dài qua ngày khác.')
    if not chef.availability.filter(weekday=local_start.weekday(), starts__lte=local_start.time(), ends__gte=local_end.time()).exists():
        raise ValidationError('Thời gian nằm ngoài lịch làm việc của đầu bếp.')
    # [SỬA] Chỉ cộng thêm 30 phút SAU giờ kết ca của lịch đã có:
    #   lịch cũ 14:30–16:30 thì đầu bếp bận tới 17:00 -> lịch mới phải bắt đầu từ 17:00 trở đi.
    # Trước đây: ends_at__gt=starts (kết ca 16:30 là nhận lịch 16:30 ngay).
    overlaps = Booking.objects.filter(chef=chef, status__in=BUSY_STATES,
                                      starts_at__lt=ends,
                                      ends_at__gt=starts - TRAVEL_GAP)
    if exclude:
        overlaps = overlaps.exclude(pk=exclude)
    if overlaps.exists():
        raise ValidationError(BUSY_MESSAGE, code='busy')


@transaction.atomic
def request_booking(user, package_id, starts_at, people, address, district, phone, budget, **kwargs):
    require_actor(user, 'customer')
    if settings.EMAIL_VERIFICATION and not user.email_verified:
        raise ValidationError('Vui lòng xác thực email (xem hộp thư hoặc trang tài khoản) trước khi đặt đầu bếp.')
    package = ServicePackage.objects.select_related('chef__user').get(pk=package_id, active=True)
    chef = Chef.objects.select_for_update().get(pk=package.chef_id)
    if not chef.approved or not chef.accepting or chef.user.approval != 'approved' or not chef.user.is_active:
        raise ValidationError('Đầu bếp chưa sẵn sàng nhận lịch.')
    if not package.min_people <= people + kwargs.get('children', 0) <= package.max_people or budget < package.price:
        raise ValidationError('Số người ngoài giới hạn gói hoặc ngân sách thấp hơn tiền công.')
    ends = starts_at + timedelta(hours=package.duration_hours)
    validate_schedule(chef, starts_at, ends, district)
    booking = Booking(customer=user, chef=chef, package=package, package_name=package.name, starts_at=starts_at,
        ends_at=ends, people=people, address=address, district=district, phone=phone, budget=budget, **kwargs)
    booking.full_clean()
    booking.save()
    BookingHistory.objects.create(booking=booking, status='requested', actor=user)
    notify(chef.user, 'Yêu cầu đầu bếp mới: ' + booking.code, f'/lich-dat/{booking.pk}/')
    notify(user, 'Đã gửi yêu cầu ' + booking.code, f'/lich-dat/{booking.pk}/')
    audit(user, 'Đặt đầu bếp', booking)
    return booking


@transaction.atomic
def send_quote(user, booking_id, labor, ingredients, travel=0, surcharge=0, discount=0, note=''):
    require_actor(user, 'chef')
    booking = Booking.objects.select_for_update().select_related('chef').get(pk=booking_id)
    if booking.chef.user_id != user.pk:
        raise PermissionDenied('Yêu cầu không thuộc đầu bếp của bạn.')
    if booking.status not in ('requested', 'quoted'):
        raise ValidationError('Chỉ báo giá khi yêu cầu chưa xác nhận.')
    costs = [Decimal(str(v)) for v in [labor, ingredients, travel, surcharge, discount]]
    if any(v < 0 for v in costs):
        raise ValidationError('Các khoản tiền không được âm.')
    if not booking.ingredients_by_chef and costs[1] != 0:
        raise ValidationError('Khách chuẩn bị nguyên liệu; phí nguyên liệu phải bằng 0.')
    total = sum(costs[:4]) - costs[4]
    if total < 0:
        raise ValidationError('Tổng báo giá không được âm.')
    version = (booking.quotes.aggregate(v=Max('version'))['v'] or 0) + 1
    quote = Quote.objects.create(booking=booking, version=version, labor=costs[0], ingredients=costs[1],
        travel=costs[2], surcharge=costs[3], discount=costs[4], total=total, note=note)
    booking.current_quote = quote
    booking.total = total
    booking.status = 'quoted'
    booking.save(update_fields=['current_quote', 'total', 'status'])
    BookingHistory.objects.create(booking=booking, status='quoted', actor=user, note=f'Báo giá phiên bản {version}')
    notify(booking.customer, 'Có báo giá mới: ' + booking.code, f'/lich-dat/{booking.pk}/')
    audit(user, 'Gửi báo giá', quote)
    return quote


@transaction.atomic
def confirm_booking(user, booking_id, quote_id):
    require_actor(user, 'customer')
    # Every schedule confirmation takes the SAME chef lock before the booking lock.
    # This serializes even confirmations of two different bookings for one chef.
    chef_id = Booking.objects.values_list('chef_id', flat=True).get(pk=booking_id)
    chef = Chef.objects.select_for_update().get(pk=chef_id)
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    if booking.customer_id != user.pk:
        raise PermissionDenied('Lịch đặt không thuộc tài khoản của bạn.')
    if booking.status != 'quoted' or booking.current_quote_id != quote_id:
        raise ValidationError('Báo giá đã thay đổi. Vui lòng xem phiên bản mới nhất.')
    if not chef.approved or not chef.accepting or not chef.user.is_active or chef.user.approval != 'approved':
        raise ValidationError('Đầu bếp chưa sẵn sàng nhận lịch.')
    validate_schedule(chef, booking.starts_at, booking.ends_at, booking.district, exclude=booking.pk)
    booking.status = 'confirmed'
    booking.save(update_fields=['status'])
    BookingHistory.objects.create(booking=booking, status='confirmed', actor=user)
    notify(chef.user, 'Lịch đặt được xác nhận: ' + booking.code, f'/lich-dat/{booking.pk}/')
    audit(user, 'Xác nhận báo giá', booking)
    return booking


@transaction.atomic
def transition_booking(user, booking_id, target):
    require_actor(user, 'customer', 'chef', 'admin')
    booking = Booking.objects.select_for_update().select_related('chef').get(pk=booking_id)
    graph = {'requested': ['cancelled', 'rejected'], 'quoted': ['cancelled', 'rejected', 'requested'],
             'confirmed': ['in_progress', 'cancelled'], 'in_progress': ['awaiting_completion'], 'awaiting_completion': ['completed']}
    if target not in graph.get(booking.status, []):
        raise ValidationError('Không thể chuyển lịch sang trạng thái này.')
    allowed = (user.role == 'admin' or
        (user.role == 'customer' and booking.customer_id == user.pk and target in ('cancelled', 'requested', 'completed')) or
        (user.role == 'chef' and booking.chef.user_id == user.pk and target in ('rejected', 'in_progress', 'awaiting_completion')))
    if not allowed:
        raise PermissionDenied('Bạn không được cập nhật lịch đặt này.')
    if target == 'cancelled' and booking.status == 'confirmed' and booking.starts_at < timezone.now() + timedelta(hours=2):
        raise ValidationError('Không thể hủy lịch đã xác nhận trong vòng 2 giờ trước khi phục vụ.')
    if target == 'in_progress' and booking.starts_at > timezone.now() + timedelta(hours=1):
        start = timezone.localtime(booking.starts_at)
        raise ValidationError(f'Chỉ bắt đầu phục vụ từ 1 giờ trước giờ hẹn ({start:%H:%M %d/%m/%Y}).')
    booking.status = target
    booking.save(update_fields=['status'])
    BookingHistory.objects.create(booking=booking, status=target, actor=user)
    notify(booking.customer, booking.code + ' · ' + booking.get_status_display(), f'/lich-dat/{booking.pk}/')
    if target in ('cancelled', 'requested', 'completed'):
        notify(booking.chef.user, booking.code + ' · ' + booking.get_status_display(), f'/lich-dat/{booking.pk}/')
    audit(user, 'Cập nhật lịch đầu bếp', booking, {'status': target})
    return booking


def visible_bookings(user):
    if user.role == 'admin':
        return Booking.objects.all()
    if user.role == 'chef':
        return Booking.objects.filter(chef__user=user)
    return Booking.objects.filter(customer=user)
