from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from datetime import date, datetime, time, timedelta
from django.db.models import Avg, F, Q
from django.http import HttpResponse, JsonResponse
from django.utils.dateparse import parse_datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.utils import timezone
from apps.accounts.permissions import role_required
from apps.core.forms import ReviewForm, ComplaintForm
from apps.core.services import submit_review, submit_complaint
from apps.commerce.views import service_error
from .models import Chef, Booking
from .forms import BookingForm, QuoteForm
from . import services


def chefs(request):
    chefs = Chef.objects.filter(approved=True, user__is_active=True, user__approval='approved').order_by('pk')
    if request.GET.get('q'):
        chefs = chefs.filter(Q(name__icontains=request.GET['q']) | Q(specialty__icontains=request.GET['q']))
    if request.GET.get('district'):
        chefs = chefs.filter(districts__icontains=request.GET['district'])
    if request.GET.get('specialty'):
        chefs = chefs.filter(specialty__icontains=request.GET['specialty'])
    vegetarian = request.GET.get('vegetarian')
    if vegetarian in ('pure', 'capable'):
        chefs = chefs.filter(vegetarian_type=vegetarian)
    elif vegetarian == 'any':
        chefs = chefs.exclude(vegetarian_type='')
    for param, field in [('max_price', 'base_price__lte'), ('years', 'years__gte')]:
        try:
            if request.GET.get(param):
                chefs = chefs.filter(**{field: int(request.GET[param])})
        except ValueError:
            chefs = chefs.none()
    if request.GET.get('accepting') == '1':
        chefs = chefs.filter(accepting=True)
    free_date = parse_free_date(request.GET.get('date'))
    if free_date:
        chefs = available_on(chefs, free_date)
    chefs = chefs.annotate(avg_rating=Avg('bookings__review__stars', filter=Q(bookings__review__visible=True)))
    try:
        if request.GET.get('min_rating'):
            chefs = chefs.filter(avg_rating__gte=float(request.GET['min_rating']))
    except ValueError:
        chefs = chefs.none()
    sort = request.GET.get('sort')
    chefs = chefs.order_by(*CHEF_SORTS.get(sort, ('pk',)))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'chefs/list.html', {'page_obj': Paginator(chefs, 12).get_page(request.GET.get('page')),
        'free_date': free_date, 'today': timezone.localdate(), 'query_string': query.urlencode(),
        'specialty_choices': [('Việt', 'Món Việt'), ('Âu', 'Món Âu'), ('chay', 'Ăn chay'), ('Healthy', 'Healthy'), ('Tiệc', 'Tiệc gia đình')]})


CHEF_SORTS = {'price_asc': ('base_price', 'pk'), 'price_desc': ('-base_price', 'pk'), 'years': ('-years', 'pk'),
              'rating': (F('avg_rating').desc(nulls_last=True), 'pk')}


def parse_free_date(value):
    """A requested service date (today or later), or None when missing/invalid."""
    try:
        day = date.fromisoformat(value or '')
    except ValueError:
        return None
    return day if day >= timezone.localdate() else None


def available_on(chefs, day):
    """Chefs who work that weekday, have not declared it a day off and have no confirmed booking that day."""
    midnight = timezone.make_aware(datetime.combine(day, time.min))
    busy = Booking.objects.filter(starts_at__gte=midnight, starts_at__lt=midnight + timedelta(days=1),
                                  status__in=['confirmed', 'in_progress', 'awaiting_completion']).values('chef_id')
    return (chefs.filter(availability__weekday=day.weekday()).exclude(days_off__date=day)
            .exclude(pk__in=busy).distinct())


def chef_detail(request, slug):
    chef = get_object_or_404(Chef, slug=slug, approved=True)
    from apps.core.models import Review
    return render(request, 'chefs/detail.html', {'chef': chef, 'packages': chef.packages.filter(active=True),
        'reviews': Review.objects.filter(booking__chef=chef, visible=True).select_related('user'),
        'busy': chef.bookings.filter(status__in=['confirmed', 'in_progress', 'awaiting_completion'], ends_at__gte=timezone.now()).order_by('starts_at')})


@role_required('customer')
def book(request, slug):
    chef = get_object_or_404(Chef, slug=slug, approved=True)
    address = request.user.addresses.filter(is_default=True).first()
    initial = {'phone': request.user.phone, 'budget': chef.base_price + 300000, 'package': request.GET.get('package')}
    if address:
        initial.update(address=address.street, district=address.district)
    if request.GET.get('people', '').isdigit():
        initial['people'] = min(int(request.GET['people']), 100) or 1
    from apps.catalog.models import Dish
    wanted = Dish.objects.filter(slug=request.GET.get('dish', '')).first()
    if wanted:
        from .offers import chef_offer
        offer = chef_offer(wanted, initial.get('people', 4))
        initial['requirements'] = f'Thực đơn mong muốn: {wanted.name}. Nhờ đầu bếp liệt kê rõ nguyên liệu trong báo giá.'
        if offer and offer['chef'] == chef:
            initial['budget'] = offer['total']
    form = BookingForm(chef, request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            data = form.cleaned_data.copy()
            package = data.pop('package')
            booking = services.request_booking(request.user, package.pk, **data)
            messages.success(request, 'Đã gửi yêu cầu. Đầu bếp sẽ gửi báo giá chi tiết cho bạn.')
            return redirect('booking_detail', pk=booking.pk)
        except ValidationError as error:
            form.add_error('starts_at' if getattr(error, 'code', '') == 'busy' else None, error)
    return render(request, 'chefs/book.html', {'form': form, 'chef': chef})


def check_slot(request, slug):
    """Live check for the booking wizard: is the chef free for this package at this time?"""
    chef = get_object_or_404(Chef, slug=slug, approved=True)
    package = chef.packages.filter(active=True, pk=request.GET.get('package') or 0).first()
    starts = parse_datetime(request.GET.get('starts_at', ''))
    if not starts:
        return JsonResponse({'ok': None, 'busy': []})
    if timezone.is_naive(starts):
        starts = timezone.make_aware(starts)
    ends = starts + timedelta(hours=package.duration_hours if package else 2)
    busy = [{'from': a.strftime('%H:%M'), 'to': b.strftime('%H:%M')} for a, b in services.busy_slots(chef, timezone.localtime(starts).date())]
    try:
        services.validate_schedule(chef, starts, ends, None)
    except ValidationError as error:
        return JsonResponse({'ok': False, 'busy_conflict': getattr(error, 'code', '') == 'busy', 'message': error.messages[0], 'busy': busy})
    return JsonResponse({'ok': True, 'message': f'Đầu bếp còn trống từ {timezone.localtime(starts):%H:%M} đến {timezone.localtime(ends):%H:%M}.', 'busy': busy})


@role_required('customer', 'chef', 'admin')
def bookings(request):
    items = services.visible_bookings(request.user).select_related('chef', 'package').order_by('-created_at')
    if request.GET.get('status'):
        items = items.filter(status=request.GET['status'])
    return render(request, 'chefs/bookings.html', {'page_obj': Paginator(items, 15).get_page(request.GET.get('page'))})


@role_required('customer', 'chef', 'admin')
def booking_detail(request, pk):
    booking = get_object_or_404(services.visible_bookings(request.user).select_related('chef', 'package', 'current_quote'), pk=pk)
    targets = []
    if request.user.role == 'customer':
        if booking.status in ('requested', 'quoted', 'confirmed'):
            targets.append(('cancelled', 'Hủy lịch đặt'))
        if booking.status == 'quoted':
            targets.append(('requested', 'Yêu cầu điều chỉnh báo giá'))
        if booking.status == 'awaiting_completion':
            targets.append(('completed', 'Xác nhận dịch vụ hoàn thành'))
    else:
        targets = {'requested': [('rejected', 'Từ chối yêu cầu')], 'quoted': [('rejected', 'Từ chối yêu cầu')],
            'confirmed': [('in_progress', 'Bắt đầu phục vụ')], 'in_progress': [('awaiting_completion', 'Đã hoàn tất, gửi khách xác nhận')]}.get(booking.status, [])
    form = QuoteForm(initial={'labor': booking.package.price, 'ingredients': 0 if not booking.ingredients_by_chef else 200000,
        'travel': 0, 'surcharge': 0, 'discount': 0})
    from apps.core.models import Review
    my_review = Review.objects.filter(booking=booking, user=request.user).first()
    return render(request, 'chefs/booking_detail.html', {'booking': booking, 'quote_form': form, 'targets': targets,
        'review_form': ReviewForm(instance=my_review, auto_id='review_%s'), 'my_review': my_review, 'complaint_form': ComplaintForm(auto_id='complaint_%s'),
        'detail_base': 'dashboard/admin_detail_base.html' if request.user.role == 'admin' else 'base.html',
        'title': 'Lịch thuê đầu bếp', 'admin_detail_kind': 'booking'})


@role_required('chef')
@require_POST
def quote(request, pk):
    get_object_or_404(Booking, pk=pk, chef__user=request.user)
    form = QuoteForm(request.POST)
    if form.is_valid():
        try:
            services.send_quote(request.user, pk, **form.cleaned_data)
            messages.success(request, 'Đã gửi báo giá đến khách hàng.')
        except ValidationError as error:
            service_error(request, error)
    else:
        messages.error(request, 'Các khoản tiền trong báo giá chưa hợp lệ.')
    return redirect('booking_detail', pk=pk)


@role_required('customer')
@require_POST
def confirm(request, pk):
    get_object_or_404(Booking, pk=pk, customer=request.user)
    try:
        services.confirm_booking(request.user, pk, int(request.POST.get('quote_id', 0)))
        messages.success(request, 'Đã xác nhận lịch đặt đầu bếp.')
    except ValidationError as error:
        service_error(request, error)
    except ValueError:
        messages.error(request, 'Phiên bản báo giá không hợp lệ.')
    return redirect('booking_detail', pk=pk)


@role_required('customer', 'chef', 'admin')
@require_POST
def action(request, pk):
    get_object_or_404(services.visible_bookings(request.user), pk=pk)
    try:
        services.transition_booking(request.user, pk, request.POST.get('target'))
        messages.success(request, 'Đã cập nhật lịch đặt.')
    except ValidationError as error:
        service_error(request, error)
    return redirect('booking_detail', pk=pk)


@role_required('customer')
@require_POST
def review_booking(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    form = ReviewForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            submit_review(request.user, booking, **form.cleaned_data)
            messages.success(request, 'Cảm ơn bạn đã đánh giá đầu bếp!')
        except ValidationError as error:
            service_error(request, error)
    else:
        messages.error(request, 'Đánh giá chưa hợp lệ.')
    return redirect('booking_detail', pk=pk)


@role_required('customer')
@require_POST
def complaint_booking(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    form = ComplaintForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            submit_complaint(request.user, booking, **form.cleaned_data)
            messages.success(request, 'Đã tiếp nhận khiếu nại.')
        except ValidationError as error:
            service_error(request, error)
    else:
        messages.error(request, 'Nội dung hoặc ảnh khiếu nại chưa hợp lệ.')
    return redirect('booking_detail', pk=pk)


@role_required('customer', 'chef', 'admin')
def booking_pdf(request, pk):
    from apps.core.pdf import booking_receipt
    booking = get_object_or_404(services.visible_bookings(request.user).select_related('chef', 'current_quote'), pk=pk)
    response = HttpResponse(booking_receipt(booking), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="phieu-dat-{booking.code}.pdf"'
    return response
