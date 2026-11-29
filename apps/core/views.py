import csv
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.forms import modelform_factory
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.models import User
from apps.catalog.models import Dish, Restaurant
from apps.catalog.forms import DishForm, RestaurantForm
from apps.commerce.models import Order, Payment, Voucher
from apps.chefs.models import Booking, Chef, ServicePackage, DayOff
from apps.chefs.forms import ChefForm, PackageForm, DayOffForm
from .models import Complaint
from .forms import StyledModelForm
from .services import approve_partner, audit, notify
from .management_registry import REGISTRY
from .labels import LABELS
from .admin_ui import metadata


def dashboard_data(orders, bookings):
    completed = orders.filter(status='completed')
    food_revenue = completed.aggregate(total=Sum('subtotal'))['total'] or Decimal(0)
    chef_revenue = bookings.filter(status='completed').aggregate(total=Sum('total'))['total'] or Decimal(0)
    # Windows MySQL often lacks named timezone tables. Group localized dates in Python
    # and use aware interval filters, so reports never depend on CONVERT_TZ tables.
    totals = defaultdict(Decimal)
    for row in completed.values('created_at', 'subtotal'):
        totals[timezone.localtime(row['created_at']).date()] += row['subtotal']
    daily = [{'day': day, 'total': value} for day, value in sorted(totals.items())]
    today_start = timezone.make_aware(datetime.combine(timezone.localdate(), time.min))
    month_start = today_start.replace(day=1)
    return {'total_orders': orders.count(), 'pending_orders': orders.filter(status='pending').count(),
        'completed_orders': completed.count(), 'cancelled_orders': orders.filter(status__in=['cancelled', 'rejected']).count(),
        'today_orders': orders.filter(created_at__gte=today_start, created_at__lt=today_start + timedelta(days=1)).count(),
        'food_revenue': food_revenue, 'chef_revenue': chef_revenue, 'revenue': food_revenue + chef_revenue,
        'shipping_revenue': completed.aggregate(total=Sum('delivery_fee'))['total'] or 0,
        'discount_total': completed.aggregate(total=Sum('discount'))['total'] or 0,
        'month_revenue': completed.filter(created_at__gte=month_start).aggregate(total=Sum('subtotal'))['total'] or 0,
        'total_bookings': bookings.count(), 'upcoming_bookings': bookings.filter(status='confirmed', starts_at__gte=timezone.now()).count(),
        'pending_bookings': bookings.filter(status__in=['requested', 'quoted']).count(),
        'completed_bookings': bookings.filter(status='completed').count(),
        'chart': {'labels': [r['day'].strftime('%d/%m') for r in daily], 'values': [float(r['total']) for r in daily]},
        'status_chart': list(orders.values('status').annotate(count=Count('pk'))),
        'top_dishes': list(completed.values('items__name').annotate(quantity=Sum('items__quantity')).order_by('-quantity')[:5]),
        'recent_orders': orders.select_related('restaurant').order_by('-created_at')[:8],
        'recent_bookings': bookings.select_related('chef').order_by('-starts_at')[:8]}


def month_keys(count=12):
    """The last `count` calendar months (oldest first) as (year, month) tuples, in local time."""
    today = timezone.localdate()
    year, month = today.year, today.month
    keys = []
    for _ in range(count):
        keys.append((year, month))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return keys[::-1]


def monthly_admin_charts(orders, bookings, count=12):
    """Monthly revenue, new customers and top restaurants, grouped in Python (no MySQL timezone tables needed)."""
    keys = month_keys(count)
    first = keys[0]
    since = timezone.make_aware(datetime(first[0], first[1], 1))
    food, chef, customers = defaultdict(Decimal), defaultdict(Decimal), defaultdict(int)
    for row in orders.filter(status='completed', created_at__gte=since).values('created_at', 'subtotal'):
        local = timezone.localtime(row['created_at'])
        food[(local.year, local.month)] += row['subtotal']
    for row in bookings.filter(status='completed', starts_at__gte=since).values('starts_at', 'total'):
        local = timezone.localtime(row['starts_at'])
        chef[(local.year, local.month)] += row['total']
    for joined in User.objects.filter(role='customer', date_joined__gte=since).values_list('date_joined', flat=True):
        local = timezone.localtime(joined)
        customers[(local.year, local.month)] += 1
    labels = [f'{month:02d}/{year}' for year, month in keys]
    top = list(orders.filter(status='completed').values('restaurant__name')
               .annotate(total=Sum('subtotal'), count=Count('pk')).order_by('-total')[:5])
    return {
        'monthly_chart': {'labels': labels, 'food': [float(food[k]) for k in keys], 'chef': [float(chef[k]) for k in keys]},
        'customer_chart': {'labels': labels, 'values': [customers[k] for k in keys]},
        'top_restaurant_chart': {'labels': [r['restaurant__name'] for r in top], 'values': [float(r['total']) for r in top],
                                 'orders': [r['count'] for r in top]},
        'new_customers_month': customers[keys[-1]],
    }


@role_required('restaurant')
def restaurant_dashboard(request):
    data = dashboard_data(Order.objects.filter(restaurant__owner=request.user), Booking.objects.none())
    data.update(title='Không gian nhà hàng', subtitle='Mỗi đơn ngon, một khách hàng hài lòng.', restaurants=request.user.restaurants.all(),
        dish_count=Dish.objects.filter(restaurant__owner=request.user).count(), dashboard_kind='restaurant')
    return render(request, 'dashboard/overview.html', data)


@role_required('chef')
def chef_dashboard(request):
    data = dashboard_data(Order.objects.none(), Booking.objects.filter(chef__user=request.user))
    data.update(title='Góc làm việc đầu bếp', subtitle='Mang những bữa ăn đáng nhớ đến mỗi gia đình.', dashboard_kind='chef',
        chef=Chef.objects.filter(user=request.user).first())
    return render(request, 'dashboard/overview.html', data)


@role_required('admin')
def admin_dashboard(request):
    data = dashboard_data(Order.objects.all(), Booking.objects.all())
    data.update(title='Tổng quan nền tảng', subtitle='Dữ liệu thực tế từ hệ thống DavidFood.', dashboard_kind='admin',
        customer_count=User.objects.filter(role='customer').count(), restaurant_count=Restaurant.objects.count(),
        chef_count=Chef.objects.count(), shipper_count=User.objects.filter(role='shipper').count(),
        dish_count=Dish.objects.count(), waiting=User.objects.filter(approval='pending').exclude(role='customer'),
        complaint_count=Complaint.objects.filter(status__in=['new', 'processing']).count(), registry=REGISTRY)
    data['waiting_count'] = data['waiting'].count()
    data.update(monthly_admin_charts(Order.objects.all(), Booking.objects.all()))
    data['order_completion_rate'] = round(data['completed_orders'] * 100 / data['total_orders']) if data['total_orders'] else 0
    data['admin_status_chart'] = {
        'labels': ['Hoàn thành', 'Đang xử lý', 'Hủy / từ chối'],
        'values': [data['completed_orders'], data['total_orders'] - data['completed_orders'] - data['cancelled_orders'], data['cancelled_orders']],
    }
    return render(request, 'dashboard/admin_overview.html', data)


@role_required('admin')
@require_POST
def partner_approve(request, pk):
    try:
        approve_partner(request.user, pk, request.POST.get('decision'))
        messages.success(request, 'Đã cập nhật phê duyệt đối tác.')
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
    return redirect('admin_dashboard')


@role_required('admin')
def manage_list(request, kind):
    if kind not in REGISTRY:
        raise PermissionDenied
    model, title, fields, columns = REGISTRY[kind]
    queryset = model.objects.all().order_by('-pk')
    total_count = queryset.count()
    list_metrics = [{'label': 'Tổng bản ghi', 'value': total_count, 'icon': 'layers-3', 'tone': 'orange'}]
    metric_specs = {
        'booking': [('Chờ xử lý', Q(status__in=['requested', 'quoted']), 'clock-3', 'amber'), ('Đã xác nhận', Q(status='confirmed'), 'calendar-check-2', 'blue'), ('Hoàn thành', Q(status='completed'), 'circle-check', 'green')],
        'order': [('Chờ xác nhận', Q(status='pending'), 'clock-3', 'amber'), ('Hoàn thành', Q(status='completed'), 'circle-check', 'green'), ('Hủy / từ chối', Q(status__in=['cancelled', 'rejected']), 'circle-x', 'rose')],
        'user': [('Khách hàng', Q(role='customer'), 'users-round', 'blue'), ('Đối tác chờ duyệt', Q(approval='pending') & ~Q(role='customer'), 'badge-check', 'amber'), ('Đang hoạt động', Q(is_active=True), 'circle-check', 'green')],
        'payment': [('Chờ thanh toán', Q(status='pending'), 'clock-3', 'amber'), ('Thành công', Q(status='success'), 'circle-check', 'green'), ('Thất bại', Q(status='failed'), 'circle-x', 'rose')],
        'complaint': [('Mới tiếp nhận', Q(status='new'), 'message-circle', 'amber'), ('Đang xử lý', Q(status='processing'), 'loader-circle', 'blue'), ('Đã xử lý', Q(status__in=['resolved', 'closed']), 'circle-check', 'green')],
    }
    for label, condition, icon, tone in metric_specs.get(kind, []):
        list_metrics.append({'label': label, 'value': queryset.filter(condition).count(), 'icon': icon, 'tone': tone})
    for field in model._meta.fields:
        if field.is_relation and (field.many_to_one or field.one_to_one):
            queryset = queryset.select_related(field.name)
    if request.GET.get('q'):
        condition = Q()
        for field in model._meta.fields:
            if field.get_internal_type() in ('CharField', 'TextField', 'EmailField'):
                condition |= Q(**{field.name + '__icontains': request.GET['q']})
            elif field.name in columns and field.is_relation and field.many_to_one:
                for related_field in field.related_model._meta.fields:
                    if related_field.name in ('name', 'full_name', 'email', 'code'):
                        condition |= Q(**{field.name + '__' + related_field.name + '__icontains': request.GET['q']})
        if condition:
            queryset = queryset.filter(condition)
    status_field = next((f for f in model._meta.fields if f.name == 'status'), None)
    status_choices = list(status_field.choices or []) if status_field else []
    if request.GET.get('status') in dict(status_choices):
        queryset = queryset.filter(status=request.GET['status'])
    if kind == 'partnerapplication':
        queryset = queryset.select_related('user')
    page_obj = Paginator(queryset, 20).get_page(request.GET.get('page'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'dashboard/manage_list.html', {'title': title, 'kind': kind, 'columns': columns,
        'labels': [LABELS.get(c, model._meta.get_field(c).verbose_name) for c in columns], 'page_obj': page_obj,
        'editable': fields is not None, 'creatable': fields is not None and kind not in ('user', 'review', 'complaint'), 'registry': REGISTRY,
        'total_count': total_count, 'list_metrics': list_metrics, 'status_choices': status_choices,
        'query_string': query.urlencode(), **metadata(kind)})


@role_required('admin')
@transaction.atomic
def manage_edit(request, kind, pk=None):
    if kind not in REGISTRY:
        raise PermissionDenied
    model, title, fields, _ = REGISTRY[kind]
    if fields is None or (pk is None and kind in ('user', 'review', 'complaint')):
        raise PermissionDenied('Đối tượng này được tạo qua quy trình nghiệp vụ.')
    obj = get_object_or_404(model, pk=pk) if pk else None
    form_class = modelform_factory(model, form=StyledModelForm, fields=fields)
    form = form_class(request.POST or None, request.FILES or None, instance=obj)
    if kind == 'restaurant':
        form.fields['owner'].queryset = User.objects.filter(role='restaurant', approval='approved', is_active=True)
    elif kind == 'chef':
        form.fields['user'].queryset = User.objects.filter(role='chef', approval='approved', is_active=True)
    elif kind == 'deliveryprofile':
        form.fields['user'].queryset = User.objects.filter(role='shipper', approval='approved', is_active=True)
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        audit(request.user, 'Cập nhật quản trị', saved)
        if kind == 'complaint' and saved.response:
            saved.resolved_at = timezone.now() if saved.status in ('resolved', 'closed') else None
            saved.save(update_fields=['resolved_at'])
            notify(saved.user, 'Đã có phản hồi khiếu nại', '/khieu-nai/', saved.response)
        messages.success(request, 'Đã lưu dữ liệu.')
        return redirect('manage_list', kind=kind)
    return render(request, 'dashboard/admin_form.html', {'form': form, 'title': ('Chỉnh sửa ' if pk else 'Thêm ') + title.lower(),
        'model_title': title, 'kind': kind, 'object': obj, 'submit': 'Lưu dữ liệu', **metadata(kind)})


@role_required('restaurant')
def restaurant_menu(request):
    return render(request, 'dashboard/menu.html', {'dishes': Dish.objects.filter(restaurant__owner=request.user).select_related('restaurant'),
        'restaurants': request.user.restaurants.all()})


@role_required('restaurant')
def edit_dish(request, pk=None):
    instance = get_object_or_404(Dish, pk=pk, restaurant__owner=request.user) if pk else None
    restaurant = request.user.restaurants.filter(approved=True).first()
    if not restaurant:
        messages.error(request, 'Vui lòng tạo hồ sơ nhà hàng trước.')
        return redirect('restaurant_profile')
    form = DishForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        dish = form.save(commit=False)
        dish.restaurant = instance.restaurant if instance else restaurant
        dish.save()
        audit(request.user, 'Cập nhật món ăn', dish)
        messages.success(request, 'Đã lưu món ăn.')
        return redirect('restaurant_menu')
    return render(request, 'shared/form.html', {'form': form, 'title': 'Chỉnh sửa món ăn' if pk else 'Thêm món mới', 'submit': 'Lưu món ăn'})


@role_required('restaurant')
def restaurant_profile(request):
    instance = request.user.restaurants.first()
    form = RestaurantForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.owner = request.user
        obj.approved = True
        obj.save()
        audit(request.user, 'Cập nhật nhà hàng', obj)
        messages.success(request, 'Đã lưu hồ sơ. Hãy thiết lập giờ hoạt động để nhận đơn.')
        return redirect('restaurant_dashboard')
    return render(request, 'shared/form.html', {'form': form, 'title': 'Hồ sơ nhà hàng', 'submit': 'Lưu nhà hàng'})


@role_required('chef')
def chef_profile(request):
    instance = Chef.objects.filter(user=request.user).first()
    form = ChefForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.approved = True
        obj.save()
        form.save_m2m()
        audit(request.user, 'Cập nhật hồ sơ đầu bếp', obj)
        messages.success(request, 'Đã lưu hồ sơ đầu bếp.')
        return redirect('chef_dashboard')
    return render(request, 'shared/form.html', {'form': form, 'title': 'Hồ sơ đầu bếp', 'submit': 'Lưu hồ sơ'})


@role_required('chef')
def packages(request, pk=None):
    chef = Chef.objects.filter(user=request.user).first()
    if not chef:
        return redirect('chef_profile')
    instance = get_object_or_404(ServicePackage, pk=pk, chef=chef) if pk else None
    form = PackageForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.chef = chef
        obj.save()
        messages.success(request, 'Đã lưu gói dịch vụ.')
        return redirect('packages')
    return render(request, 'dashboard/packages.html', {'chef': chef, 'form': form})


ACTIVE_BOOKING_STATES = ['confirmed', 'in_progress', 'awaiting_completion']
WEEKDAY_LABELS = ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'Chủ nhật']


def dayoff_error(chef, date, exclude_pk=None):
    """Why `date` cannot become a day off for `chef`, or None when it can."""
    midnight = timezone.make_aware(datetime.combine(date, time.min))
    if date < timezone.localdate():
        return 'Không chọn ngày quá khứ.'
    if chef.bookings.filter(starts_at__gte=midnight, starts_at__lt=midnight + timedelta(days=1), status__in=ACTIVE_BOOKING_STATES).exists():
        return 'Ngày này có lịch đã xác nhận. Vui lòng xử lý lịch trước.'
    if chef.days_off.filter(date=date).exclude(pk=exclude_pk).exists():
        return 'Ngày nghỉ đã tồn tại.'
    return None


def parse_month(value):
    """(year, month) from 'YYYY-MM', falling back to the current local month."""
    try:
        year, month = (int(part) for part in (value or '').split('-'))
        if 2000 <= year <= 2100 and 1 <= month <= 12:
            return year, month
    except ValueError:
        pass
    today = timezone.localdate()
    return today.year, today.month


def month_grid(chef, year, month):
    """Weeks (Monday first) covering the month, each day with its bookings, day off and working hours."""
    import calendar as pycalendar
    first = datetime(year, month, 1).date()
    start = first - timedelta(days=first.weekday())
    last = datetime(year, month, pycalendar.monthrange(year, month)[1]).date()
    end = last + timedelta(days=6 - last.weekday())
    span_start = timezone.make_aware(datetime.combine(start, time.min))
    span_end = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))
    bookings = defaultdict(list)
    for booking in chef.bookings.filter(starts_at__gte=span_start, starts_at__lt=span_end).exclude(status__in=['cancelled', 'rejected']).order_by('starts_at'):
        bookings[timezone.localtime(booking.starts_at).date()].append(booking)
    days_off = {day.date: day for day in chef.days_off.filter(date__gte=start, date__lte=end)}
    hours = {slot.weekday: slot for slot in chef.availability.all()}
    today = timezone.localdate()
    weeks, day = [], start
    while day <= end:
        week = []
        for _ in range(7):
            week.append({'date': day, 'in_month': day.month == month, 'today': day == today, 'past': day < today,
                         'bookings': bookings.get(day, []), 'dayoff': days_off.get(day), 'hours': hours.get(day.weekday())})
            day += timedelta(days=1)
        weeks.append(week)
    previous = (year, month - 1) if month > 1 else (year - 1, 12)
    following = (year, month + 1) if month < 12 else (year + 1, 1)
    return {'weeks': weeks, 'month_label': f'Tháng {month}/{year}', 'weekday_labels': WEEKDAY_LABELS,
            'prev_month': '%d-%02d' % previous, 'next_month': '%d-%02d' % following, 'current_month': '%d-%02d' % (year, month)}


@role_required('chef')
@transaction.atomic
def chef_calendar(request):
    chef = get_object_or_404(Chef.objects.select_for_update() if request.method == 'POST' else Chef.objects, user=request.user)
    form = DayOffForm(request.POST or None)
    month_value = request.POST.get('month') or request.GET.get('month')
    if request.method == 'POST' and form.is_valid():
        error = dayoff_error(chef, form.cleaned_data['date'])
        if error:
            form.add_error('date', error)
        else:
            obj = form.save(commit=False)
            obj.chef = chef
            obj.save()
            messages.success(request, 'Đã thêm ngày nghỉ.')
            return redirect(calendar_url(month_value))
    year, month = parse_month(month_value)
    return render(request, 'dashboard/calendar.html', {'chef': chef, 'form': form, **month_grid(chef, year, month),
        'bookings': chef.bookings.filter(ends_at__gte=timezone.now()).order_by('starts_at')})


def calendar_url(month_value):
    from django.urls import reverse
    year, month = parse_month(month_value)
    return reverse('chef_calendar') + '?month=%d-%02d' % (year, month)


@role_required('chef')
@require_POST
@transaction.atomic
def move_dayoff(request, pk):
    """Drag & drop on the calendar: move a declared day off to another date, with the same rules as adding one."""
    chef = get_object_or_404(Chef.objects.select_for_update(), user=request.user)
    day_off = get_object_or_404(DayOff, pk=pk, chef=chef)
    try:
        target = datetime.strptime(request.POST.get('date', ''), '%Y-%m-%d').date()
    except ValueError:
        messages.error(request, 'Ngày không hợp lệ.')
        return redirect(calendar_url(request.POST.get('month')))
    error = 'Không đổi ngày nghỉ đã qua.' if day_off.date < timezone.localdate() else dayoff_error(chef, target, exclude_pk=day_off.pk)
    if error:
        messages.error(request, error)
    else:
        day_off.date = target
        day_off.save(update_fields=['date'])
        messages.success(request, f'Đã chuyển ngày nghỉ sang {target:%d/%m/%Y}.')
    return redirect(calendar_url(request.POST.get('month')))


@role_required('chef')
@require_POST
def delete_dayoff(request, pk):
    get_object_or_404(DayOff, pk=pk, chef__user=request.user).delete()
    return redirect(calendar_url(request.POST.get('month')))


@login_required
def notifications(request):
    return render(request, 'account/notifications.html', {'page_obj': Paginator(request.user.notifications.all(), 20).get_page(request.GET.get('page'))})


@login_required
@require_POST
def read_notification(request, pk=None):
    queryset = request.user.notifications.all()
    if pk:
        item = get_object_or_404(queryset, pk=pk)
        item.read = True
        item.save(update_fields=['read'])
        return redirect(item.link if item.link.startswith('/') and not item.link.startswith('//') else '/thong-bao/')
    queryset.update(read=True)
    return redirect('notifications')


@login_required
def notification_count(request):
    # ?since=<id> also returns unread notifications newer than that id, so the page can pop a toast for each.
    items = request.user.notifications.all()
    data = {'unread': items.filter(read=False).count(), 'latest': items.order_by('-pk').values_list('pk', flat=True).first() or 0}
    since = request.GET.get('since', '')
    if since.isdigit():
        data['new'] = [{'id': n.pk, 'title': n.title, 'link': n.link}
                       for n in items.filter(pk__gt=int(since), read=False).order_by('pk')[:5]]
    return JsonResponse(data)


def promotions(request):
    vouchers = Voucher.objects.filter(active=True, starts_at__lte=timezone.now(), ends_at__gte=timezone.now())
    from .models import Banner
    return render(request, 'public/promotions.html', {'vouchers': vouchers, 'banners': Banner.objects.filter(active=True)})


def about(request):
    return render(request, 'public/about.html')


@role_required('customer')
def payments(request):
    return render(request, 'account/payments.html', {'payments': Payment.objects.filter(order__customer=request.user).select_related('order')})


@role_required('customer')
def complaints(request):
    return render(request, 'account/complaints.html', {'complaints': Complaint.objects.filter(user=request.user).order_by('-created_at')})


@role_required('admin', 'restaurant', 'chef', 'shipper')
def report_csv(request):
    from apps.commerce.services import visible_orders
    from apps.chefs.services import visible_bookings
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="bao-cao-davidfood.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow(['Mã', 'Loại', 'Trạng thái', 'Giá trị hoàn thành', 'Phí giao', 'Giảm giá'])
    if request.user.role != 'chef':
        for order in visible_orders(request.user).filter(status='completed'):
            writer.writerow([order.code, 'Đặt món', order.get_status_display(), order.subtotal, order.delivery_fee, order.discount])
    if request.user.role in ('chef', 'admin'):
        for booking in visible_bookings(request.user).filter(status='completed'):
            writer.writerow([booking.code, 'Đầu bếp', booking.get_status_display(), booking.total, 0, 0])
    return response


@role_required('admin', 'restaurant', 'chef', 'shipper')
def report_pdf(request):
    from apps.commerce.services import visible_orders
    from apps.chefs.services import visible_bookings
    from .pdf import revenue_report
    orders = visible_orders(request.user).filter(status='completed').select_related('restaurant').order_by('created_at')         if request.user.role != 'chef' else Order.objects.none()
    bookings = visible_bookings(request.user).filter(status='completed').select_related('chef').order_by('starts_at')         if request.user.role in ('chef', 'admin') else Booking.objects.none()
    response = HttpResponse(revenue_report(request.user, orders, bookings), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="bao-cao-davidfood.pdf"'
    return response


@role_required('restaurant', 'chef', 'shipper')
@transaction.atomic
def partner_settings(request, kind):
    from apps.catalog.forms import OpeningHourForm, OptionForm
    from apps.chefs.forms import AvailabilityForm
    from apps.commerce.models import DeliveryProfile
    if kind == 'hours' and request.user.role == 'restaurant':
        form_class = OpeningHourForm
        items = __import__('apps.catalog.models', fromlist=['OpeningHour']).OpeningHour.objects.filter(restaurant__owner=request.user)
        scope = ('restaurant', request.user.restaurants.all())
        title = 'Giờ hoạt động nhà hàng'
    elif kind == 'options' and request.user.role == 'restaurant':
        form_class = OptionForm
        items = __import__('apps.catalog.models', fromlist=['DishOption']).DishOption.objects.filter(dish__restaurant__owner=request.user)
        scope = ('dish', Dish.objects.filter(restaurant__owner=request.user))
        title = 'Tùy chọn món ăn'
    elif kind == 'availability' and request.user.role == 'chef':
        form_class = AvailabilityForm
        items = __import__('apps.chefs.models', fromlist=['Availability']).Availability.objects.filter(chef__user=request.user)
        scope = ('chef', Chef.objects.filter(user=request.user))
        title = 'Lịch làm việc đầu bếp'
    elif kind == 'delivery' and request.user.role == 'shipper':
        form_class = modelform_factory(DeliveryProfile, form=StyledModelForm, fields=['district', 'vehicle', 'available'])
        items = DeliveryProfile.objects.filter(user=request.user)
        scope = None
        title = 'Hồ sơ giao hàng'
    else:
        raise PermissionDenied
    instance = get_object_or_404(items, pk=request.GET['edit']) if request.GET.get('edit') else (items.first() if kind == 'delivery' else None)
    form = form_class(request.POST or None, instance=instance)
    if scope:
        form.fields[scope[0]].queryset = scope[1]
    if request.method == 'POST' and form.is_valid():
        saved = form.save(commit=False)
        if kind == 'delivery':
            saved.user = request.user
        saved.save()
        audit(request.user, 'Cập nhật thiết lập đối tác', saved)
        messages.success(request, 'Đã lưu thiết lập.')
        return redirect('partner_settings', kind=kind)
    return render(request, 'dashboard/partner_settings.html', {'form': form, 'title': title, 'items': items, 'kind': kind})


def error_403(request, exception):
    return render(request, 'errors/error.html', {'code': 403, 'title': 'Bạn chưa có quyền truy cập', 'detail': str(exception)}, status=403)


def error_404(request, exception):
    return render(request, 'errors/error.html', {'code': 404, 'title': 'Không tìm thấy trang này', 'detail': 'Mời bạn trở về trang chủ để tiếp tục khám phá.'}, status=404)


def error_500(request):
    from django.template.loader import render_to_string
    return HttpResponse(render_to_string('errors/500.html'), status=500)


# ---------------------------------------------------------------- location picker (address search / reverse geocode)
def _geo_rate_limited(request, limit=60):
    from django.core.cache import cache
    from .client_ip import rate_limit_ip
    key = f'geo:hits:{rate_limit_ip(request)}'
    cache.add(key, 0, 60)
    try:
        return cache.incr(key) > limit
    except ValueError:
        return False


def _float_param(request, name):
    try:
        value = float(request.GET[name])
    except (KeyError, ValueError):
        return None
    return value if value == value else None  # reject NaN


def geo_search(request):
    from . import geocoding
    if _geo_rate_limited(request):
        return JsonResponse({'error': 'Bạn tìm quá nhanh, vui lòng thử lại sau ít phút.', 'results': []}, status=429)
    lat, lng = _float_param(request, 'lat'), _float_param(request, 'lng')
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        lat = lng = None
    return JsonResponse({'results': geocoding.search(request.GET.get('q', ''), lat, lng)})


def geo_reverse(request):
    from . import geocoding
    if _geo_rate_limited(request):
        return JsonResponse({'error': 'Bạn thao tác quá nhanh, vui lòng thử lại sau ít phút.'}, status=429)
    lat, lng = _float_param(request, 'lat'), _float_param(request, 'lng')
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return JsonResponse({'error': 'Tọa độ không hợp lệ.'}, status=400)
    return JsonResponse(geocoding.reverse(lat, lng))


def image_credits(request):
    """Author, licence and source of every dish photo (Wikimedia Commons; CC BY / CC BY-SA require this credit)."""
    import json
    from pathlib import Path
    from django.conf import settings
    path = Path(settings.BASE_DIR) / 'apps/core/data/dish_images.json'
    credits = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    import unicodedata
    fold = lambda text: unicodedata.normalize('NFD', text.replace('đ', 'd').replace('Đ', 'D')).encode('ascii', 'ignore').decode().lower()
    rows = sorted(({'slug': key, **value} for key, value in credits.items()), key=lambda row: fold(row['dish']))
    return render(request, 'public/image_credits.html', {'rows': rows})
