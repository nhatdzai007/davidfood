"""Conversation helpers for the claude-server LLM: history trimming, message building, in-memory history store."""
from __future__ import annotations

import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from django.core.exceptions import ImproperlyConfigured

from .llm_client import LLMReply

Message = dict[str, str]

# claude-server runs with JSON_ONLY=auto: when the system prompt or the prompt contains this phrase, it cuts the reply
# down to its {...} part. A customer (or partner data) writing it would break a normal chat answer, so it never leaves.
JSON_PHRASE = re.compile(r'json\s+object', re.IGNORECASE)


def guard_json_phrase(text: str) -> str:
    return JSON_PHRASE.sub('JSON-object', text)


def trim_history(history: list[Message], limit: int) -> list[Message]:
    """The last `limit` messages, starting with a user turn."""
    if limit <= 0:
        return []
    kept = list(history[-limit:])
    while kept and kept[0].get('role') == 'assistant':
        kept.pop(0)
    return kept


def build_messages(system: str, history: list[Message], message: str, context: str | None = None) -> list[Message]:
    """system prompt, optional data block, previous turns, new user message - all guarded against the JSON phrase."""
    messages = [{'role': 'system', 'content': system}]
    if context:
        messages.append({'role': 'system', 'content': context})
    messages += [{'role': m['role'], 'content': m['content']} for m in history]
    messages.append({'role': 'user', 'content': message})
    return [{'role': m['role'], 'content': guard_json_phrase(m['content'])} for m in messages]


@lru_cache(maxsize=4)
def load_system_prompt(path: str | Path) -> str:
    """Read once per path. A missing file or one containing the JSON phrase is a configuration error."""
    path = Path(path)
    try:
        text = path.read_text(encoding='utf-8').strip()
    except OSError as error:
        raise ImproperlyConfigured(f'Không đọc được SYSTEM_PROMPT_FILE: {path} ({error})') from error
    if not text:
        raise ImproperlyConfigured(f'SYSTEM_PROMPT_FILE rỗng: {path}')
    if JSON_PHRASE.search(text):
        raise ImproperlyConfigured(f'SYSTEM_PROMPT_FILE không được chứa cụm "JSON object" (claude-server sẽ cắt câu trả lời): {path}')
    return text


class HistoryStore:
    """Thread-safe in-memory history per API session id, LRU-evicted. Lost on restart by design (demo API)."""

    def __init__(self, max_sessions: int = 500, max_messages: int = 40) -> None:
        self.max_sessions, self.max_messages = max_sessions, max_messages
        self._data: OrderedDict[str, list[Message]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, session_id: str) -> list[Message]:
        with self._lock:
            if session_id not in self._data:
                return []
            self._data.move_to_end(session_id)
            return [dict(m) for m in self._data[session_id]]

    def append(self, session_id: str, *messages: Message) -> None:
        with self._lock:
            history = self._data.pop(session_id, [])
            history = (history + [dict(m) for m in messages])[-self.max_messages:]
            self._data[session_id] = history
            while len(self._data) > self.max_sessions:
                self._data.popitem(last=False)

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._data.pop(session_id, None)

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)


class ChatClient(Protocol):
    def chat(self, messages: list[Message]) -> LLMReply: ...


@dataclass
class ChatResult:
    reply: str
    usage: dict[str, int]


class ChatService:
    def __init__(self, client: ChatClient, system_prompt: str, store: HistoryStore, history_limit: int) -> None:
        self.client, self.system_prompt, self.store, self.history_limit = client, system_prompt, store, history_limit

    def reply(self, session_id: str, message: str, context: str | None = None) -> ChatResult:
        """Raises LLMError on failure; the turn is stored only when the LLM answered."""
        history = trim_history(self.store.get(session_id), self.history_limit)
        answer = self.client.chat(build_messages(self.system_prompt, history, message, context))
        self.store.append(session_id, {'role': 'user', 'content': message}, {'role': 'assistant', 'content': answer.content})
        return ChatResult(answer.content, answer.usage)


class DatabaseHistoryStore:
    """Same interface as HistoryStore, but kept in MySQL so /api/chat history survives restarts.

    Sessions idle longer than `max_age_days` are purged (checked at most once per process per hour)."""

    def __init__(self, max_messages: int = 40, max_age_days: int = 7) -> None:
        self.max_messages, self.max_age_days = max_messages, max_age_days
        self._last_purge: float | None = None

    @staticmethod
    def _key(session_id: str) -> str:
        import hashlib
        return hashlib.sha256(session_id.encode('utf-8')).hexdigest()

    def _model(self):
        from .models import ApiChatHistory
        return ApiChatHistory

    def get(self, session_id: str) -> list[Message]:
        row = self._model().objects.filter(key=self._key(session_id)).values_list('messages', flat=True).first()
        return [dict(m) for m in row] if row else []

    def append(self, session_id: str, *messages: Message) -> None:
        from django.db import transaction
        model = self._model()
        with transaction.atomic():
            row, _ = model.objects.select_for_update().get_or_create(key=self._key(session_id))
            row.messages = (list(row.messages) + [dict(m) for m in messages])[-self.max_messages:]
            row.save(update_fields=['messages', 'updated_at'])
        self._purge()

    def clear(self, session_id: str) -> None:
        self._model().objects.filter(key=self._key(session_id)).delete()

    def _purge(self) -> None:
        import time
        from datetime import timedelta
        from django.utils import timezone
        if self._last_purge is not None and time.monotonic() - self._last_purge < 3600:
            return
        self._last_purge = time.monotonic()
        self._model().objects.filter(updated_at__lt=timezone.now() - timedelta(days=self.max_age_days)).delete()

    def __len__(self) -> int:
        return self._model().objects.count()
