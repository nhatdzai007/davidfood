import tempfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from apps.intelligence.chat_service import (ChatResult, ChatService, HistoryStore, build_messages, guard_json_phrase,
                                            load_system_prompt, trim_history)
from apps.intelligence.llm_client import LLMError, LLMReply


def turns(n):
    """n messages alternating user/assistant, starting with user."""
    return [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': f'm{i}'} for i in range(n)]


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def chat(self, messages):
        self.calls.append(messages)
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def ok(text='Chào bạn', tokens=(10, 5)):
    return LLMReply(text, 'stop', {'prompt_tokens': tokens[0], 'completion_tokens': tokens[1], 'total_tokens': sum(tokens)})


class TrimHistoryTests(SimpleTestCase):
    def test_keeps_last_messages_and_starts_with_user(self):
        self.assertEqual(trim_history(turns(6), 4), turns(6)[2:])
        self.assertEqual(trim_history(turns(6), 3), turns(6)[4:])  # cut started on an assistant message
        self.assertEqual(trim_history(turns(3), 20), turns(3))

    def test_edge_cases(self):
        self.assertEqual(trim_history([], 5), [])
        self.assertEqual(trim_history(turns(4), 0), [])
        self.assertEqual(trim_history(turns(4), -1), [])
        self.assertEqual(trim_history([{'role': 'assistant', 'content': 'a'}], 5), [])

    def test_does_not_mutate_input(self):
        history = turns(4)
        trim_history(history, 1)
        self.assertEqual(history, turns(4))


class BuildMessagesTests(SimpleTestCase):
    def test_order_with_context(self):
        messages = build_messages('SYS', turns(2), 'Hỏi', context='Dữ liệu')
        self.assertEqual(messages, [{'role': 'system', 'content': 'SYS'}, {'role': 'system', 'content': 'Dữ liệu'},
                                    *turns(2), {'role': 'user', 'content': 'Hỏi'}])

    def test_without_context(self):
        self.assertEqual(build_messages('SYS', [], 'Hỏi'), [{'role': 'system', 'content': 'SYS'}, {'role': 'user', 'content': 'Hỏi'}])

    def test_json_phrase_never_leaves(self):
        self.assertEqual(guard_json_phrase('trả về JSON object nhé'), 'trả về JSON-object nhé')
        self.assertEqual(guard_json_phrase('a json\n  OBJECT b'), 'a JSON-object b')
        self.assertEqual(guard_json_phrase('JSON-object, jsonobject'), 'JSON-object, jsonobject')
        messages = build_messages('sys', [{'role': 'assistant', 'content': 'a Json Object'}], 'json object?', context='JSON  object')
        self.assertFalse(any('json object' in m['content'].lower() for m in messages))


class SystemPromptTests(SimpleTestCase):
    def test_project_prompt_loads(self):
        prompt = load_system_prompt(settings.SYSTEM_PROMPT_FILE)
        self.assertIn('Trợ lý DavidFood', prompt)
        self.assertNotIn('json object', ' '.join(prompt.lower().split()))

    def test_missing_or_unsafe_prompt_is_a_config_error(self):
        with self.assertRaises(ImproperlyConfigured):
            load_system_prompt(Path(settings.BASE_DIR) / 'prompts' / 'khong-ton-tai.md')
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / 'bad.md'
            bad.write_text('Trả lời bằng một JSON\nobject.', encoding='utf-8')
            with self.assertRaises(ImproperlyConfigured):
                load_system_prompt(bad)


class HistoryStoreTests(SimpleTestCase):
    def test_evicts_least_recently_used_session(self):
        store = HistoryStore(max_sessions=2)
        store.append('aaaaaaaa', {'role': 'user', 'content': '1'})
        store.append('bbbbbbbb', {'role': 'user', 'content': '2'})
        store.get('aaaaaaaa')  # touch: b becomes the oldest
        store.append('cccccccc', {'role': 'user', 'content': '3'})
        self.assertEqual(len(store), 2)
        self.assertEqual(store.get('bbbbbbbb'), [])
        self.assertEqual(store.get('aaaaaaaa'), [{'role': 'user', 'content': '1'}])

    def test_per_session_cap_and_copies(self):
        store = HistoryStore(max_messages=3)
        store.append('s1234567', *turns(5))
        history = store.get('s1234567')
        self.assertEqual(history, turns(5)[2:])
        history.append({'role': 'user', 'content': 'x'})
        self.assertEqual(len(store.get('s1234567')), 3)
        store.clear('s1234567')
        self.assertEqual(store.get('s1234567'), [])


class ChatServiceTests(SimpleTestCase):
    def service(self, client, limit=20):
        return ChatService(client, 'SYS', HistoryStore(), limit)

    def test_stores_only_successful_turns(self):
        client = FakeClient(ok('Một'), LLMError('server', 500), ok('Hai', (20, 7)))
        service = self.service(client)
        self.assertEqual(service.reply('sess0001', 'Câu 1'), ChatResult('Một', {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}))
        with self.assertRaises(LLMError):
            service.reply('sess0001', 'Câu lỗi')
        result = service.reply('sess0001', 'Câu 2', context='CTX')
        self.assertEqual(result.reply, 'Hai')
        self.assertEqual(client.calls[2], [{'role': 'system', 'content': 'SYS'}, {'role': 'system', 'content': 'CTX'},
                                           {'role': 'user', 'content': 'Câu 1'}, {'role': 'assistant', 'content': 'Một'},
                                           {'role': 'user', 'content': 'Câu 2'}])
        self.assertEqual([m['content'] for m in service.store.get('sess0001')], ['Câu 1', 'Một', 'Câu 2', 'Hai'])

    def test_history_is_trimmed_and_sessions_are_separate(self):
        client = FakeClient(ok('a'), ok('b'), ok('c'))
        service = self.service(client, limit=2)
        service.reply('sess0001', 'x')
        service.reply('sess0001', 'y')
        service.reply('sess0002', 'z')
        self.assertEqual(client.calls[1][1:], [{'role': 'user', 'content': 'x'}, {'role': 'assistant', 'content': 'a'}, {'role': 'user', 'content': 'y'}])
        self.assertEqual(client.calls[2][1:], [{'role': 'user', 'content': 'z'}])
