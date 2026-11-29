"""Client for claude-server, an OpenAI-compatible LLM server on this machine (http://localhost:3100/v1).

The server does not support streaming (stream=true -> 400), is stateless (history is resent every turn), runs 2 requests
at a time and can take 10-60 s per answer, so the timeout is long and there is no SDK retry: we retry once ourselves,
only on 500/504.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

import httpx2
import openai
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

ErrorKind = Literal['not_running', 'not_logged_in', 'timeout', 'bad_request', 'programming', 'server', 'empty', 'busy']
USER_MESSAGES: dict[str, str] = {
    'busy': 'Trợ lý AI đang bận nhiều yêu cầu, thử lại sau ít phút',
    'not_running': 'Máy chủ LLM chưa khởi động, chạy npm start trong claude-server',
    'not_logged_in': 'Máy chưa đăng nhập Claude, chạy claude login',
    'timeout': 'LLM trả lời quá lâu, thử lại',
    'programming': 'Lỗi lập trình: client đã gửi stream=true, claude-server không hỗ trợ stream',
    'bad_request': 'Máy chủ LLM từ chối yêu cầu (dữ liệu gửi lên không hợp lệ)',
    'server': 'Máy chủ LLM gặp lỗi, thử lại sau',
    'empty': 'LLM trả về câu trả lời rỗng, thử lại',
}
RETRY_STATUSES = {500, 504}
HEALTH_TIMEOUT = 3.0
DOWN_KEY = 'llm-down'      # cache key: the LLM was found unavailable recently
DOWN_SECONDS = 15
DOWN_KINDS = {'not_running', 'not_logged_in'}
LOGIN_KEY = 'llm-login-failed'  # /health cannot see a missing `claude login`: remember the last 401 until a call succeeds
LOGIN_SECONDS = 600


class LLMError(Exception):
    def __init__(self, kind: ErrorKind, status: int | None = None, detail: str = '') -> None:
        self.kind, self.status = kind, status
        self.user_message: str = USER_MESSAGES[kind]
        super().__init__(f'{kind} (HTTP {status}): {detail}' if status else f'{kind}: {detail}')


@dataclass
class LLMReply:
    content: str
    finish_reason: str | None
    usage: dict[str, int] = field(default_factory=dict)


def health_root(base_url: str) -> str:
    """Server root for /health: the base URL without a trailing '/v1'."""
    root = base_url.rstrip('/')
    return root[:-3] if root.endswith('/v1') else root


def _error_text(error: openai.APIStatusError) -> str:
    body = error.body
    if isinstance(body, dict) and isinstance(body.get('message'), str):
        return body['message']
    return str(error.message)


def to_llm_error(error: Exception) -> LLMError:
    """Maps an SDK exception to a kind and a Vietnamese message. APITimeoutError subclasses APIConnectionError."""
    if isinstance(error, openai.APITimeoutError):
        return LLMError('timeout', None, str(error))
    if isinstance(error, openai.APIConnectionError):
        return LLMError('not_running', None, str(error))
    if not isinstance(error, openai.APIStatusError):
        return LLMError('server', None, repr(error))
    status, text = error.status_code, _error_text(error)
    if status == 401:
        return LLMError('not_logged_in', status, text)
    if status == 400:
        return LLMError('programming' if 'stream' in text.lower() else 'bad_request', status, text)
    if status == 504:
        return LLMError('timeout', status, text)
    return LLMError('server', status, text)


def _usage(usage: Any) -> dict[str, int]:
    names = ('prompt_tokens', 'completion_tokens', 'total_tokens')
    return {name: int(getattr(usage, name, 0) or 0) for name in names}


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float, http_client: httpx2.Client | None = None) -> None:
        self.base_url, self.model, self.timeout = base_url, model, timeout
        # Local server: ignore proxy environment variables so requests never leave this machine.
        self.http = http_client or httpx2.Client(trust_env=False, timeout=timeout)
        self.sdk = openai.OpenAI(base_url=base_url, api_key=api_key or 'none', timeout=timeout, max_retries=0, http_client=self.http)

    def _complete(self, messages: list[dict[str, str]]) -> LLMReply:
        # stream=False: claude-server answers 400 to stream=true.
        response = self.sdk.chat.completions.create(model=self.model, messages=messages, stream=False)
        choice = response.choices[0] if response.choices else None
        content = (choice.message.content or '').strip() if choice else ''
        if not content:
            raise LLMError('empty', 200, 'no content')
        return LLMReply(content, choice.finish_reason, _usage(response.usage))

    def chat(self, messages: list[dict[str, str]]) -> LLMReply:
        """One answer; exactly one retry when the server answers 500 or 504."""
        for attempt in (1, 2):
            try:
                return self._complete(messages)
            except openai.APIStatusError as error:
                if attempt == 1 and error.status_code in RETRY_STATUSES:
                    logger.warning('LLM: HTTP %s, retrying once', error.status_code)
                    continue
                raise to_llm_error(error) from error
            except openai.OpenAIError as error:
                raise to_llm_error(error) from error
        raise AssertionError('unreachable')

    def health(self) -> dict[str, Any]:
        """GET <root>/health -> {'ok', 'running', 'waiting', 'error'}; never raises."""
        result: dict[str, Any] = {'ok': False, 'running': None, 'waiting': None, 'error': None}
        try:
            response = self.http.get(f'{health_root(self.base_url)}/health', timeout=HEALTH_TIMEOUT)
            data = response.json() if response.status_code == 200 else None
        except httpx2.TimeoutException:
            result['error'] = 'Máy chủ LLM không phản hồi'
            return result
        except httpx2.HTTPError:
            result['error'] = USER_MESSAGES['not_running']
            return result
        except ValueError:
            data = None
        if not isinstance(data, dict):
            result['error'] = f'Máy chủ LLM trả về trạng thái lạ (HTTP {response.status_code})'
            return result
        result.update(ok=data.get('ok') is True, running=_int(data.get('running')), waiting=_int(data.get('waiting')))
        if not result['ok']:
            result['error'] = 'Máy chủ LLM báo chưa sẵn sàng'
        return result


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


@lru_cache(maxsize=4)
def _cached_client(base_url: str, api_key: str, model: str, timeout: float) -> LLMClient:
    return LLMClient(base_url, api_key, model, timeout)


def get_client() -> LLMClient:
    """Shared client built from settings (re-built if the settings change, e.g. in tests)."""
    return _cached_client(settings.LLM_BASE_URL, settings.LLM_API_KEY, settings.LLM_MODEL, float(settings.LLM_TIMEOUT))


# ------------------------------------------------------------------ "recently down" memo
def remember_down(error: LLMError) -> None:
    """After a refused connection / missing login, skip LLM calls for a few seconds and answer with rules."""
    if error.kind in DOWN_KINDS:
        cache.set(DOWN_KEY, error.kind, DOWN_SECONDS)
    if error.kind == 'not_logged_in':
        cache.set(LOGIN_KEY, True, LOGIN_SECONDS)


def clear_down() -> None:
    """The server answers /health again. Only a refused connection is cleared: /health says nothing about the login."""
    if cache.get(DOWN_KEY) == 'not_running':
        cache.delete(DOWN_KEY)


def mark_ok() -> None:
    """A real answer arrived: the server is up and logged in."""
    cache.delete_many([DOWN_KEY, LOGIN_KEY])


def login_failed() -> bool:
    return bool(cache.get(LOGIN_KEY))


def recently_down() -> LLMError | None:
    kind = cache.get(DOWN_KEY)
    return LLMError(kind, None, 'skipped: failed within the last seconds') if kind in DOWN_KINDS else None
