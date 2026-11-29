import json
import logging
import uuid
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET, require_POST
from apps.accounts.permissions import role_required
from apps.core.client_ip import client_ip, rate_limit_ip
from . import chat
from .forms import RecommendationForm
from .services import recommend, suggest_menu, servings_label, dinner_after_lunch
from .models import ChatConversation, RecommendationResult, RecommendationFeedback

logger = logging.getLogger(__name__)


def recommendations(request):
    results, menu, query, portions = [], [], None, ''
    form = RecommendationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data.copy()
        data['children'] = data.get('children') or 0
        portions = servings_label(data['people'], data['children'])
        data['category'] = data['category'].pk if data.get('category') else None
        if request.user.is_authenticated and data.get('latitude') is None and data.get('longitude') is None:
            address = request.user.addresses.filter(is_default=True).first()
            if address:
                data.update(latitude=str(address.latitude), longitude=str(address.longitude))
        try:
            if data['mode'] == 'menu':
                query, menu = suggest_menu(request.user, data)
            else:
                query, results = recommend(request.user, data)
        except ValidationError as error:
            form.add_error(None, error)
    return render(request, 'intelligence/recommendations.html', {'form': form, 'results': results, 'menu': menu, 'query': query, 'portions': portions,
        'dinner': dinner_after_lunch(request.user)})


CHAT_MAX_CHARS = 1000
# (messages, window seconds). Guests are counted per IP address, so new cookies or sessions do not reset the limit.
CHAT_RATE = {'user': (40, 600), 'guest': (15, 600), 'guest_day': (60, 86400)}
CHAT_LOCK_SECONDS = 900   # longer than the slowest possible turn (6 model calls with retries)


def _client_ip(request):
    # REMOTE_ADDR, or the visitor's address from X-Forwarded-For when settings.NUM_PROXIES trusted proxies are in front.
    return client_ip(request)


def _conversation(request, create=False):
    """The visitor's current conversation. Its id lives in the server-side session, so it cannot be guessed or forged.
    A conversation only ever belongs to the account (or anonymous visitor) that started it."""
    chat_id = request.session.get('chat_id')
    conv = ChatConversation.objects.filter(pk=chat_id).first() if chat_id else None
    user = request.user if request.user.is_authenticated else None
    if conv and conv.user_id != getattr(user, 'pk', None):
        conv = None  # e.g. a guest chat on a shared computer is never handed to whoever logs in next
    if conv is None and create:
        if not request.session.session_key:
            request.session.save()
        conv = ChatConversation.objects.create(user=user, session_key=request.session.session_key)
        request.session['chat_id'] = str(conv.pk)
    return conv


def _parse_location(value):
    """Browser GPS sent with a message: used for this request only, never stored, rounded to ~100 m."""
    if not isinstance(value, dict):
        return None
    lat, lng = value.get('lat'), value.get('lng')
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lat, lng)):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return round(float(lat), 3), round(float(lng), 3)


def _hit(key, limit, window):
    cache.add(key, 0, window)
    try:
        return cache.incr(key) > limit
    except ValueError:  # key expired between add and incr
        cache.set(key, 1, window)
        return False


def _rate_limited(request):
    if request.user.is_authenticated:
        return _hit(f'chat-rate:u{request.user.pk}', *CHAT_RATE['user'])
    ip = rate_limit_ip(request)  # IPv6 counted per /64
    return _hit(f'chat-rate:ip:{ip}', *CHAT_RATE['guest']) or _hit(f'chat-rate:ipday:{ip}', *CHAT_RATE['guest_day'])


@require_GET
def chat_history(request):
    conv = _conversation(request)  # read-only: never creates a session or a conversation
    return JsonResponse({'enabled': settings.CHAT_ENABLED, 'ai': settings.CHAT_AI, 'backend': settings.CHAT_BACKEND_RESOLVED,
                         'transcript': conv.transcript if conv else [],
                         'turns_left': settings.CHAT_MAX_TURNS - (conv.turns if conv else 0)})


@require_POST
def chat_reset(request):
    request.session.pop('chat_id', None)
    return JsonResponse({'ok': True})


@require_POST
def chat_send(request):
    if not settings.CHAT_ENABLED:
        return JsonResponse({'error': 'Trợ lý tư vấn chưa được bật trên website này.'}, status=503)
    try:
        payload = json.loads(request.body or b'{}')
    except ValueError:
        return JsonResponse({'error': 'Dữ liệu gửi lên không hợp lệ.'}, status=400)
    text = payload.get('message') if isinstance(payload, dict) else None
    if not isinstance(text, str) or not text.strip():
        return JsonResponse({'error': 'Bạn hãy nhập câu hỏi nhé.'}, status=400)
    text = text.strip()
    if len(text) > CHAT_MAX_CHARS:
        return JsonResponse({'error': f'Tin nhắn tối đa {CHAT_MAX_CHARS} ký tự.'}, status=400)
    if _rate_limited(request):
        return JsonResponse({'error': 'Bạn nhắn hơi nhanh, chờ vài phút rồi hỏi tiếp nhé.'}, status=429)
    if settings.CHAT_AI and chat.daily_tokens_used() >= settings.CHAT_DAILY_TOKEN_LIMIT:
        return JsonResponse({'error': 'Trợ lý đã hết lượt tư vấn hôm nay, mời bạn quay lại vào ngày mai.'}, status=503)
    conv = _conversation(request, create=True)
    if conv.turns >= settings.CHAT_MAX_TURNS:
        return JsonResponse({'error': 'Cuộc trò chuyện đã khá dài, mình bắt đầu cuộc trò chuyện mới nhé.', 'reset': True}, status=409)
    lock, token = f'chat-lock:{conv.pk}', uuid.uuid4().hex
    if not cache.add(lock, token, CHAT_LOCK_SECONDS):
        return JsonResponse({'error': 'Trợ lý đang trả lời tin nhắn trước của bạn.'}, status=409)

    location = _parse_location(payload.get('location'))

    def stream():
        try:
            yield from chat.run_turn(conv, request.user, text, payload.get('page', '/'), location)
        except Exception:
            logger.exception('Chat turn failed')
            yield chat.sse({'type': 'error', 'text': 'Trợ lý gặp sự cố, bạn thử lại sau nhé.'})
        finally:
            if cache.get(lock) == token:  # never release a lock taken by a later request
                cache.delete(lock)

    response = StreamingHttpResponse(stream(), content_type='text/event-stream; charset=utf-8')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@role_required('customer')
@require_POST
def feedback(request, pk):
    result = get_object_or_404(RecommendationResult, pk=pk, query__user=request.user)
    RecommendationFeedback.objects.update_or_create(user=request.user, result=result, defaults={'liked': request.POST.get('liked') == 'yes'})
    messages.success(request, 'Đã ghi nhận phản hồi để cải thiện những gợi ý tiếp theo.')
    return redirect('recommendations')
