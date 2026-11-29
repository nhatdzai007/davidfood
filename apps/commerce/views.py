import uuid
from decimal import Decimal
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.core.forms import ReviewForm, ComplaintForm
from apps.core.services import submit_review, submit_complaint
from .forms import CheckoutForm
from .models import Cart, CartItem, Order, DeliveryProfile, DeliveryAssignment
from . import group, services
from apps.chefs.offers import chef_offer
from apps.core.money import vnd as vnd_text


def service_error(request, error):
    messages.error(request, ' '.join(error.messages))


def cart_json(summary):
    """Floating cart bar data for the add-to-cart JSON reply (same fields the page renders on load)."""
    if not summary:
        return {'count': 0, 'subtotal_text': vnd_text(0), 'restaurant': '', 'restaurant_slug': '', 'quantities': {}}
    return {'count': summary['count'], 'subtotal_text': vnd_text(summary['subtotal']), 'restaurant': summary['restaurant'],
            'restaurant_slug': summary['restaurant_slug'], 'quantities': {str(k): v for k, v in summary['quantities'].items()}}


@role_required('customer')
@require_POST
def add_cart(request, pk):
    from apps.catalog.models import Dish
    wants_json = 'application/json' in request.headers.get('Accept', '')  # the chat widget adds to cart without leaving the page
    replace = request.POST.get('replace') == 'yes'
    error = None
    try:
        services.add_to_cart(request.user, pk, int(request.POST.get('quantity', 1)),
            [int(v) for v in request.POST.getlist('options')], replace, request.POST.get('note', '')[:250],
            request.POST.get('person', ''))
        person = ' '.join(request.POST.get('person', '').split())[:40]
        if wants_json:
            cart = cart_json(services.cart_summary(request.user))
            return JsonResponse({'ok': True, 'cart_count': cart['count'], 'cart': cart, 'dish': Dish.objects.get(pk=pk).name})
        messages.success(request, f'Đã thêm món cho {person}.' if person else 'Đã thêm món vào giỏ hàng.')
        return redirect('cart')
    except ValidationError as exc:
        error = ' '.join(exc.messages)
    except (ValueError, TypeError):
        error = 'Số lượng hoặc tùy chọn không hợp lệ.'
    dish = get_object_or_404(Dish, pk=pk)
    if wants_json:
        others = [] if replace else list(CartItem.objects.filter(cart__user=request.user).exclude(
            dish__restaurant_id=dish.restaurant_id).select_related('dish__restaurant').order_by('pk'))
        # The dialog names what will be lost: "Cơm gà của Bếp Mẹ Nấu" -> "Phở bò của Phở Hà Nội 24H".
        current_items = list(dict.fromkeys(item.dish.name for item in others))
        return JsonResponse({'ok': False, 'error': error, 'need_replace': bool(others),
                             'current_restaurant': others[0].dish.restaurant.name if others else '',
                             'current_items': current_items, 'new_restaurant': dish.restaurant.name, 'new_dish': dish.name}, status=400)
    messages.error(request, error)
    return redirect('dish_detail', slug=dish.slug)


@role_required('customer')
def cart(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    items = list(cart.items.select_related('dish__restaurant', 'dish__category').prefetch_related('options').order_by('pk'))
    groups = group.group_items(items)
    from apps.catalog.selectors import more_from_restaurant
    more = more_from_restaurant(items[0].dish.restaurant, {i.dish_id for i in items}, 6, sides_first=True) if items else []
    vouchers = services.voucher_options(request.user, cart.subtotal, Decimal(0), items[0].dish.restaurant, fee_known=False) if items else []
    return render(request, 'commerce/cart.html', {'cart': cart, 'items': items, 'groups': groups, 'is_group': any(i.person for i in items),
        'more_dishes': more, 'cart_restaurant': items[0].dish.restaurant if items else None,
        'usable_vouchers': [v for v in vouchers if v['usable']], 'best_vouchers': [v for v in vouchers if v['best']], 'next_voucher': next((v for v in vouchers if v['reason'].startswith('Mua thêm')), None),
        'next_person': group.next_person(groups), 'group_suggestions': group.suggestions_for_next(items),
        'chef_offer': chef_offer(items[0].dish, len([g for g in groups if g['key']]) or sum(i.quantity for i in items), cart.subtotal) if items else None})


@role_required('customer')
@require_POST
def copy_person(request):
    target = ' '.join(request.POST.get('target', '').split())
    try:
        if request.POST.get('mode') == 'assign':
            group.assign_unassigned(request.user, target)
            messages.success(request, f'Các món hiện tại là phần của {target}. Giờ chọn món cho người tiếp theo nhé.')
        else:
            count = group.copy_person(request.user, request.POST.get('source', ''), target)
            messages.success(request, f'Đã thêm {count} món giống hệt cho {target}.')
    except ValidationError as error:
        service_error(request, error)
    return redirect('cart')


@role_required('customer')
@require_POST
def update_cart(request, pk):
    get_object_or_404(CartItem, pk=pk, cart__user=request.user)
    try:
        services.update_cart(request.user, pk, int(request.POST.get('quantity', 0)))
        messages.success(request, 'Đã cập nhật giỏ hàng.')
    except ValidationError as error:
        service_error(request, error)
    except ValueError:
        messages.error(request, 'Số lượng không hợp lệ.')
    return redirect('cart')


@role_required('customer')
def checkout(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    if not cart.items.exists() and request.method == 'GET':
        return redirect('cart')
    token = request.session.get('checkout_token') or str(uuid.uuid4())
    request.session['checkout_token'] = token
    form = CheckoutForm(request.user, request.POST or None, initial={'token': token, 'address': request.user.addresses.filter(is_default=True).first()})
    if request.method == 'POST' and form.is_valid():
        try:
            order = services.checkout(request.user, form.cleaned_data['address'].pk, form.cleaned_data['method'],
                form.cleaned_data['voucher'], form.cleaned_data['note'], form.cleaned_data['token'])
            request.session.pop('checkout_token', None)
            messages.success(request, 'Đặt hàng thành công! Mã đơn: ' + order.code)
            return redirect('order_detail', pk=order.pk)
        except ValidationError as error:
            form.add_error(None, error)
    data = form.data if form.is_bound else {}
    default = form.initial['address']
    quote = services.checkout_quote(request.user, _int(data.get('address')) if form.is_bound else default and default.pk,
        data.get('voucher', ''), data.get('method', form.fields['method'].choices[0][0]), token)
    return render(request, 'commerce/checkout.html', {'form': form, 'cart': cart, 'items': cart.items.select_related('dish'),
        'quote': quote, 'bank_ready': services.bank_configured()})


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@role_required('customer')
def checkout_quote(request):
    """Live total for the checkout page as the customer changes address, voucher or payment method."""
    q = services.checkout_quote(request.user, _int(request.GET.get('address')), request.GET.get('voucher', '')[:200],
        request.GET.get('method', ''), request.session.get('checkout_token'))
    amounts = {key: None if q[key] is None else int(q[key]) for key in ('subtotal', 'fee', 'discount', 'total')}
    texts = {key + '_text': None if q[key] is None else vnd_text(q[key]) for key in amounts}
    qr = q['qr'] and {**q['qr'], 'amount': int(q['qr']['amount']), 'amount_text': vnd_text(q['qr']['amount'])}
    vouchers = [{**v, 'amount': int(v['amount']), 'amount_text': vnd_text(v['amount'])} for v in q['vouchers']]
    applied = [{**a, 'amount': int(a['amount']), 'amount_text': vnd_text(a['amount'])} for a in q['applied']]
    return JsonResponse({**amounts, **texts, 'address_error': q['address_error'], 'voucher': q['voucher'], 'qr': qr,
                         'vouchers': vouchers, 'applied': applied, 'codes': q['codes']})


@role_required('customer', 'restaurant', 'shipper', 'admin')
def orders(request):
    items = services.visible_orders(request.user).select_related('restaurant', 'customer').order_by('-created_at')
    if request.GET.get('status'):
        items = items.filter(status=request.GET['status'])
    if request.GET.get('q'):
        items = items.filter(code__icontains=request.GET['q'])
    from .models import ORDER_STATES
    return render(request, 'commerce/orders.html', {'page_obj': Paginator(items, 15).get_page(request.GET.get('page')), 'states': ORDER_STATES})


@role_required('customer', 'restaurant', 'shipper', 'admin')
def order_detail(request, pk):
    order = get_object_or_404(services.visible_orders(request.user).select_related('restaurant', 'customer', 'shipper', 'payment'), pk=pk)
    targets = []
    if request.user.role == 'customer':
        targets = [('cancelled', 'Hủy đơn')] if order.status == 'pending' else [('completed', 'Xác nhận đã nhận đủ món')] if order.status == 'delivered' else []
    elif request.user.role in ('restaurant', 'admin'):
        targets = {'pending': [('accepted', 'Chấp nhận đơn'), ('rejected', 'Từ chối')], 'accepted': [('preparing', 'Bắt đầu chế biến')],
            'preparing': [('ready_for_pickup', 'Món đã sẵn sàng')]}.get(order.status, [])
        if request.user.role == 'admin' and order.status == 'delivered':
            targets = [('completed', 'Hoàn tất đơn')]
    elif request.user.role == 'shipper':
        targets = {'ready_for_pickup': [('picked_up', 'Đã lấy món')], 'picked_up': [('delivering', 'Bắt đầu giao')], 'delivering': [('delivered', 'Đã giao thành công')]}.get(order.status, [])
    transfer = services.transfer_info(order) if order.payment.method == 'qr' and services.bank_configured() else None
    split = []
    if any(item.person for item in order.items.all()):
        groups = group.group_items(order.items.all())
        share = (order.delivery_fee - order.discount) / len(groups)
        split = [{'person': g['person'], 'food': g['subtotal'], 'total': services.money(g['subtotal'] + share)} for g in groups]
    from apps.core.models import Review
    my_review = Review.objects.filter(order=order, user=request.user).first()
    return render(request, 'commerce/order_detail.html', {'order': order, 'targets': targets, 'transfer': transfer, 'split': split,
        'review_form': ReviewForm(instance=my_review, auto_id='review_%s'), 'my_review': my_review, 'complaint_form': ComplaintForm(auto_id='complaint_%s'),
        'detail_base': 'dashboard/admin_detail_base.html' if request.user.role == 'admin' else 'base.html',
        'title': 'Đơn hàng', 'admin_detail_kind': 'order', 'tracking': services.tracking_info(order)})


@role_required('customer', 'restaurant', 'shipper', 'admin')
def order_status(request, pk):
    order = get_object_or_404(services.visible_orders(request.user).select_related('restaurant', 'shipper'), pk=pk)
    return JsonResponse({'code': order.code, 'status': order.status, 'label': order.get_status_display(),
        'history': [{'label': h.get_status_display(), 'at': h.created_at.isoformat()} for h in order.history.all()],
        'tracking': services.tracking_info(order)})   # shipper's live position while the order is on its way


@role_required('customer', 'restaurant', 'shipper', 'admin')
@require_POST
def order_action(request, pk):
    get_object_or_404(services.visible_orders(request.user), pk=pk)
    try:
        services.transition_order(request.user, pk, request.POST.get('target'))
        messages.success(request, 'Đã cập nhật trạng thái đơn hàng.')
    except ValidationError as error:
        service_error(request, error)
    except PermissionDenied as error:
        messages.error(request, str(error))
    return redirect('order_detail', pk=pk)


@role_required('customer', 'admin')
@require_POST
def payment(request, pk):
    get_object_or_404(services.visible_orders(request.user), pk=pk)
    result = request.POST.get('result')
    try:
        if request.user.role == 'admin' and result in ('received', 'not_received'):
            services.confirm_transfer(request.user, pk, result == 'received')
            messages.success(request, 'Đã ghi nhận kết quả đối soát chuyển khoản.')
        elif request.user.role == 'customer' and result == 'transferred':
            services.report_transfer(request.user, pk)
            messages.success(request, 'Cảm ơn bạn! DavidFood sẽ đối soát và xác nhận trong ít phút.')
        elif request.user.role == 'customer' and result in ('success', 'failed'):
            payment = services.pay_demo(request.user, pk, result == 'success')
            messages.success(request, 'Thanh toán demo ' + payment.get_status_display().lower())
        else:
            messages.error(request, 'Kết quả thanh toán không hợp lệ.')
    except ValidationError as error:
        service_error(request, error)
    return redirect('order_detail', pk=pk)


@role_required('customer')
@require_POST
def reorder(request, pk):
    order = get_object_or_404(Order, pk=pk, customer=request.user)
    from django.db import transaction
    try:
        with transaction.atomic():
            for index, item in enumerate(order.items.all()):
                services.add_to_cart(request.user, item.dish_id, item.quantity, replace=index == 0)
        messages.success(request, 'Đã thêm các món vào giỏ. Topping có thể chọn lại ở trang món ăn.')
    except ValidationError as error:
        service_error(request, error)
    return redirect('cart')


@role_required('customer')
@require_POST
def review_order(request, pk):
    order = get_object_or_404(Order, pk=pk, customer=request.user)
    form = ReviewForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            submit_review(request.user, order, **form.cleaned_data)
            messages.success(request, 'Cảm ơn bạn đã đánh giá!')
        except ValidationError as error:
            service_error(request, error)
    else:
        messages.error(request, 'Đánh giá không hợp lệ: ' + form.errors.as_text())
    return redirect('order_detail', pk=pk)


@role_required('customer')
@require_POST
def complaint_order(request, pk):
    order = get_object_or_404(Order, pk=pk, customer=request.user)
    form = ComplaintForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            submit_complaint(request.user, order, **form.cleaned_data)
            messages.success(request, 'Đã gửi khiếu nại đến quản trị viên.')
        except ValidationError as error:
            service_error(request, error)
    else:
        messages.error(request, 'Vui lòng kiểm tra nội dung và ảnh khiếu nại.')
    return redirect('order_detail', pk=pk)


@role_required('shipper')
def delivery_dashboard(request):
    profile, _ = DeliveryProfile.objects.get_or_create(user=request.user)
    open_orders = Order.objects.filter(status='ready_for_pickup', shipper__isnull=True, district=profile.district).select_related('restaurant').order_by('created_at')
    page_obj = Paginator(open_orders, 10).get_page(request.GET.get('page'))
    from django.db.models import Sum
    assignments = DeliveryAssignment.objects.filter(shipper=request.user)
    return render(request, 'dashboard/delivery.html', {'profile': profile, 'open_orders': page_obj, 'page_obj': page_obj, 'query_string': '',
        'active_orders': request.user.deliveries.exclude(status__in=['completed', 'cancelled', 'delivered']),
        'delivered': assignments.filter(delivered_at__isnull=False).count(),
        'income': assignments.filter(delivered_at__isnull=False).aggregate(total=Sum('income'))['total'] or 0})


@role_required('shipper')
@require_POST
def delivery_toggle(request):
    profile, _ = DeliveryProfile.objects.get_or_create(user=request.user)
    profile.available = not profile.available
    profile.save(update_fields=['available'])
    return redirect('delivery_dashboard')


@role_required('shipper')
@require_POST
def delivery_location(request):
    """The shipper's browser posts its GPS fix here every few seconds while a delivery is active."""
    try:
        tracking = services.update_shipper_location(request.user, request.POST.get('lat'), request.POST.get('lng'), request.POST.get('accuracy'))
    except ValidationError as error:
        return JsonResponse({'ok': False, 'error': ' '.join(error.messages)}, status=400)
    return JsonResponse({'ok': True, 'tracking': tracking})


@role_required('shipper')
@require_POST
def delivery_claim(request, pk):
    try:
        services.claim_delivery(request.user, pk)
        messages.success(request, 'Bạn đã nhận đơn giao.')
        return redirect('order_detail', pk=pk)
    except ValidationError as error:
        service_error(request, error)
        return redirect('delivery_dashboard')


@role_required('shipper')
@require_POST
def delivery_arrive(request, pk):
    from django.utils import timezone
    assignment = get_object_or_404(DeliveryAssignment, order_id=pk, shipper=request.user, order__status='ready_for_pickup')
    assignment.arrived_at = timezone.now()
    assignment.save(update_fields=['arrived_at'])
    messages.success(request, 'Đã xác nhận đến nhà hàng.')
    return redirect('order_detail', pk=pk)


@role_required('customer', 'restaurant', 'shipper', 'admin')
def order_pdf(request, pk):
    from apps.core.pdf import order_invoice
    order = get_object_or_404(services.visible_orders(request.user).select_related('restaurant', 'payment', 'voucher'), pk=pk)
    response = HttpResponse(order_invoice(order), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="hoa-don-{order.code}.pdf"'
    return response
