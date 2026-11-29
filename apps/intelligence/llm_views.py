"""JSON API for the claude-server assistant: POST /api/chat, GET /api/health.

/api/chat is stateless for the caller (history kept in MySQL per caller IP + session_id, see DatabaseHistoryStore) and only ever sees public shop data:
facts are looked up as an anonymous visitor, so no order, cart or account data can leak through it.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import chat_rules, llm_client
from .chat import LLM_CONTEXT_TITLE
from .chat_service import ChatService, DatabaseHistoryStore, load_system_prompt
from .llm_client import LLMError
from .views import CHAT_MAX_CHARS, _client_ip, _rate_limited

logger = logging.getLogger(__name__)

SESSION_ID = re.compile(r'[A-Za-z0-9_-]{8,64}')
ERROR_STATUS = {'not_running': 503, 'not_logged_in': 503, 'busy': 503, 'timeout': 504, 'bad_request': 502}  # others: 500
api_store = DatabaseHistoryStore()


def get_service() -> ChatService:
    return ChatService(llm_client.get_client(), load_system_prompt(settings.SYSTEM_PROMPT_FILE), api_store, settings.CHAT_HISTORY_LIMIT)


def public_facts(message: str) -> str:
    """Rule-based lookup as an anonymous visitor (dishes, prices, promotions, policies)."""
    facts, _ = chat_rules.answer(AnonymousUser(), message)
    return facts


def _bad(text: str, status: int = 400) -> JsonResponse:
    return JsonResponse({'error': text}, status=status)


def _parse(request: HttpRequest) -> tuple[str, str] | JsonResponse:
    try:
        payload = json.loads(request.body or b'{}')
    except ValueError:
        return _bad('Dữ liệu gửi lên không hợp lệ (cần JSON).')
    if not isinstance(payload, dict):
        return _bad('Dữ liệu gửi lên không hợp lệ (cần JSON).')
    session_id, message = payload.get('session_id'), payload.get('message')
    if not isinstance(session_id, str) or not SESSION_ID.fullmatch(session_id):
        return _bad('session_id phải gồm 8–64 ký tự chữ, số, "_" hoặc "-".')
    if not isinstance(message, str) or not message.strip():
        return _bad('Bạn hãy nhập câu hỏi nhé.')
    if len(message.strip()) > CHAT_MAX_CHARS:
        return _bad(f'Tin nhắn tối đa {CHAT_MAX_CHARS} ký tự.')
    return session_id, message.strip()


def _error_response(error: LLMError) -> JsonResponse:
    return JsonResponse({'error': error.user_message, 'kind': error.kind}, status=ERROR_STATUS.get(error.kind, 500))


@csrf_exempt
@require_POST
def api_chat(request: HttpRequest) -> JsonResponse:
    if not settings.CHAT_ENABLED:
        return _bad('Trợ lý tư vấn chưa được bật trên website này.', 503)
    parsed = _parse(request)
    if isinstance(parsed, JsonResponse):
        return parsed
    session_id, message = parsed
    if _rate_limited(request):
        return _bad('Bạn nhắn hơi nhanh, chờ vài phút rồi hỏi tiếp nhé.', 429)
    facts = public_facts(message)
    if not settings.CHAT_LLM:
        return JsonResponse({'reply': facts, 'usage': None, 'mode': 'rules'})
    error = llm_client.recently_down()
    if error:
        return _error_response(error)
    try:
        # History is keyed by caller IP + session_id, so a guessed session_id never reaches someone else's messages.
        result = get_service().reply(f'{_client_ip(request)}:{session_id}', message, LLM_CONTEXT_TITLE + facts)
    except LLMError as error:
        logger.warning('LLM API chat failed: %s', error)
        llm_client.remember_down(error)
        return _error_response(error)
    llm_client.mark_ok()
    return JsonResponse({'reply': result.reply, 'usage': result.usage, 'mode': 'llm'})


@require_GET
def api_health(request: HttpRequest) -> JsonResponse:
    backend = settings.CHAT_BACKEND_RESOLVED
    model = settings.CHAT_MODEL if backend == 'claude' else settings.LLM_MODEL
    body: dict[str, Any] = {'ok': bool(settings.CHAT_ENABLED), 'backend': backend, 'model': model, 'llm': None}
    if backend == 'local':
        llm = body['llm'] = llm_client.get_client().health()
        if llm['ok']:
            llm_client.clear_down()  # back up: the next chat message uses the LLM right away (a login failure stays)
            if llm_client.login_failed():  # /health is up but the last call got 401: chats still fail until `claude login`
                llm.update(ok=False, error=llm_client.USER_MESSAGES['not_logged_in'])
                body['reason'] = 'not_logged_in'
        elif llm['error'] == llm_client.USER_MESSAGES['not_running']:
            llm_client.remember_down(LLMError('not_running', None, 'health check refused'))
            body['reason'] = 'not_running'
        body['ok'] = body['ok'] and llm['ok']
    response = JsonResponse(body)
    response['Cache-Control'] = 'no-store'
    return response
