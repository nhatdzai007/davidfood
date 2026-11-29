from django.contrib import messages as flash
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.catalog.models import Restaurant
from apps.chefs.models import Chef
from . import services
from .models import Thread

PARTICIPANTS = ('customer', 'restaurant', 'chef')


def _thread(request, pk):
    qs = services.visible_threads(request.user).select_related('restaurant__owner', 'chef__user', 'customer')
    return get_object_or_404(qs, pk=pk)   # someone else's conversation: 404, its existence is not revealed


def _payload(message, viewer_side):
    mine = message.kind == viewer_side
    return {'id': message.pk, 'kind': message.kind, 'mine': mine, 'body': message.body,
            'time': timezone.localtime(message.created_at).strftime('%H:%M %d/%m')}


def _state(thread):
    return {'mode': thread.mode, 'needs_human': thread.needs_human}


@role_required(*PARTICIPANTS)
def inbox(request):
    threads = list(services.visible_threads(request.user).select_related('restaurant__owner', 'chef__user', 'customer')
                   .order_by('-last_message_at'))
    for t in threads:
        t.unread = services.unread_for(t, request.user)
        t.last = t.messages.exclude(kind='system').last() or t.messages.last()
    return render(request, 'messaging/inbox.html', {'threads': threads})


@role_required('customer')
def start_restaurant(request, slug):
    restaurant = get_object_or_404(Restaurant, slug=slug, approved=True, source='partner')
    return redirect('message_thread', pk=services.open_thread(request.user, restaurant=restaurant).pk)


@role_required('customer')
def start_chef(request, slug):
    chef = get_object_or_404(Chef, slug=slug, approved=True)
    return redirect('message_thread', pk=services.open_thread(request.user, chef=chef).pk)


@role_required(*PARTICIPANTS)
def thread_view(request, pk):
    thread = _thread(request, pk)
    side = thread.side_of(request.user)
    services.mark_read(thread, request.user)
    items = list(thread.messages.all())
    return render(request, 'messaging/thread.html', {
        'thread': thread, 'side': side, 'items': items, 'last_id': items[-1].pk if items else 0,
        'title': (thread.partner_name if side == 'customer' else thread.customer.full_name)})


@role_required(*PARTICIPANTS)
@require_POST
def send(request, pk):
    thread = _thread(request, pk)
    try:
        services.send(thread, request.user, request.POST.get('body', ''))
    except ValidationError as error:
        if request.headers.get('Accept') == 'application/json':
            return JsonResponse({'error': ' '.join(error.messages)}, status=400)
        flash.error(request, ' '.join(error.messages))
    if request.headers.get('Accept') == 'application/json':
        return poll(request, pk)
    return redirect('message_thread', pk=pk)


@role_required(*PARTICIPANTS)
@require_POST
def change_mode(request, pk):
    thread = _thread(request, pk)
    services.set_mode(thread, request.user, request.POST.get('mode', ''))
    if request.headers.get('Accept') == 'application/json':
        return poll(request, pk)
    return redirect('message_thread', pk=pk)


@role_required(*PARTICIPANTS)
def poll(request, pk):
    """New messages after ?after=<id>, plus the current mode; opening it marks the conversation read."""
    thread = Thread.objects.select_related('restaurant__owner', 'chef__user', 'customer').get(pk=_thread(request, pk).pk)
    side = thread.side_of(request.user)
    after = request.GET.get('after', '') or request.POST.get('after', '')
    items = thread.messages.filter(pk__gt=int(after)) if after.isdigit() else thread.messages.none()
    data = {'messages': [_payload(m, side) for m in items[:100]], **_state(thread)}
    services.mark_read(thread, request.user)
    return JsonResponse(data)
