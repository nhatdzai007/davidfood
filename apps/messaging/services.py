"""Business rules for customer <-> partner messaging.

auto mode : every customer message gets an instant answer from the assistant (bot.py) on behalf of the partner.
human mode: the assistant is silent; the restaurant / chef answers in person.
Switching: the partner takes over by pressing "Tiếp quản" or simply by sending a message; the customer asks for a
person with "Gặp người thật" (or the assistant escalates a complaint). Either side can turn auto-reply back on.
"""
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.services import notify
from . import bot
from .models import Message, Thread

MAX_LENGTH = 1000
PER_MINUTE = 20


def thread_link(thread):
    return f'/tin-nhan/{thread.pk}/'


def open_thread(customer, restaurant=None, chef=None):
    if customer.role != 'customer':
        raise PermissionDenied('Chỉ khách hàng mới bắt đầu cuộc trò chuyện với nhà hàng hoặc đầu bếp.')
    thread, created = Thread.objects.get_or_create(customer=customer, restaurant=restaurant, chef=chef)
    if created:
        hello = (f'Xin chào! Đây là kênh nhắn tin với {thread.partner_kind} {thread.partner_name}. Trợ lý tự động sẽ trả lời anh/chị '
                 f'ngay; bấm “Gặp người thật” bất cứ lúc nào để {thread.partner_kind} trả lời trực tiếp.')
        Message.objects.create(thread=thread, kind='system', body=hello)
    return thread


def visible_threads(user):
    if user.role == 'customer':
        return Thread.objects.filter(customer=user)
    if user.role == 'restaurant':
        return Thread.objects.filter(restaurant__owner=user)
    if user.role == 'chef':
        return Thread.objects.filter(chef__user=user)
    return Thread.objects.none()


def unread_for(thread, user):
    side = thread.side_of(user)
    read_at = thread.customer_read_at if side == 'customer' else thread.partner_read_at
    others = ['partner', 'bot', 'system'] if side == 'customer' else ['customer']
    messages = thread.messages.filter(kind__in=others)
    return (messages.filter(created_at__gt=read_at) if read_at else messages).count()


def unread_threads(user):
    return sum(1 for t in visible_threads(user).select_related('restaurant__owner', 'chef__user') if unread_for(t, user))


def mark_read(thread, user):
    side = thread.side_of(user)
    field = 'customer_read_at' if side == 'customer' else 'partner_read_at'
    setattr(thread, field, timezone.now())
    thread.save(update_fields=[field])


def _check(thread, user, text):
    side = thread.side_of(user)
    if side is None:
        raise PermissionDenied('Bạn không thuộc cuộc trò chuyện này.')
    text = (text or '').strip()
    if not text:
        raise ValidationError('Tin nhắn trống.')
    if len(text) > MAX_LENGTH:
        raise ValidationError(f'Tin nhắn tối đa {MAX_LENGTH} ký tự.')
    key = f'msg-rate:{user.pk}'
    count = cache.get(key, 0)
    if count >= PER_MINUTE:
        raise ValidationError('Bạn gửi nhanh quá, chờ một chút rồi gửi tiếp nhé.')
    cache.set(key, count + 1, 60)
    return side, text


def _system(thread, body):
    return Message.objects.create(thread=thread, kind='system', body=body)


def _notify_partner(thread, title, urgent=False):
    # One notification per unread burst: again only after the partner has opened the conversation (urgent always).
    if urgent or not thread.partner_notified_at or (thread.partner_read_at and thread.partner_read_at > thread.partner_notified_at):
        notify(thread.partner_user, title, thread_link(thread))
        thread.partner_notified_at = timezone.now()


def _notify_customer(thread, title):
    if not thread.customer_notified_at or (thread.customer_read_at and thread.customer_read_at > thread.customer_notified_at):
        notify(thread.customer, title, thread_link(thread))
        thread.customer_notified_at = timezone.now()


def _to_human(thread, by):
    thread.mode, thread.needs_human = 'human', by == 'customer'
    if by == 'customer':
        _system(thread, f'Đã báo {thread.partner_kind} {thread.partner_name}. Nhân viên sẽ trả lời trực tiếp, trợ lý tự động tạm dừng.')
    else:
        _system(thread, f'{thread.partner_name} đã vào trò chuyện trực tiếp. Trợ lý tự động tạm dừng.')


@transaction.atomic
def send(thread, user, text):
    thread = Thread.objects.select_for_update().select_related('restaurant__owner', 'chef__user', 'customer').get(pk=thread.pk)
    side, text = _check(thread, user, text)
    message = Message.objects.create(thread=thread, kind=side, sender=user, body=text)
    now = timezone.now()
    if side == 'customer':
        thread.customer_read_at = now
        name = thread.customer.full_name
        if thread.mode == 'auto' and bot.wants_human(text):
            _to_human(thread, 'customer')
            _notify_partner(thread, f'Khách {name} muốn trò chuyện trực tiếp với bạn', urgent=True)
        elif thread.mode == 'auto':
            answer = bot.reply(thread, text)
            Message.objects.create(thread=thread, kind='bot', body=answer.text)
            if answer.reason == 'complaint':
                _to_human(thread, 'customer')
                _notify_partner(thread, f'Khách {name} đang phàn nàn, cần bạn trả lời ngay', urgent=True)
            elif answer.escalate:
                thread.needs_human = True
                _notify_partner(thread, f'Khách {name} hỏi một câu trợ lý chưa trả lời được', urgent=True)
            else:
                _notify_partner(thread, f'Tin nhắn mới từ khách {name} (trợ lý đã trả lời tự động)')
        else:
            _notify_partner(thread, f'Tin nhắn mới từ khách {name}')
    else:
        thread.partner_read_at = now
        if thread.mode == 'auto':           # typing a reply is taking over
            _to_human(thread, 'partner')
        thread.needs_human = False
        _notify_customer(thread, f'{thread.partner_name} đã trả lời bạn')
    thread.last_message_at = timezone.now()
    thread.save()
    return message


@transaction.atomic
def set_mode(thread, user, mode):
    thread = Thread.objects.select_for_update().select_related('restaurant__owner', 'chef__user', 'customer').get(pk=thread.pk)
    side = thread.side_of(user)
    if side is None:
        raise PermissionDenied('Bạn không thuộc cuộc trò chuyện này.')
    if mode not in ('auto', 'human'):
        raise ValidationError('Chế độ không hợp lệ.')
    if mode == thread.mode:
        return thread
    if mode == 'human':
        _to_human(thread, side)
        if side == 'customer':
            _notify_partner(thread, f'Khách {thread.customer.full_name} muốn trò chuyện trực tiếp với bạn', urgent=True)
    else:
        thread.mode, thread.needs_human = 'auto', False
        who = 'Khách hàng' if side == 'customer' else thread.partner_name
        _system(thread, f'{who} đã bật lại trả lời tự động. Trợ lý sẽ trả lời các tin nhắn tiếp theo.')
    thread.last_message_at = timezone.now()
    thread.save()
    return thread
