"""LLMClient against a mocked claude-server (httpx2.MockTransport): no real network."""
import json

import httpx2
from django.test import SimpleTestCase

from apps.intelligence.llm_client import LLMClient, LLMError, LLMReply, health_root

BASE = 'http://localhost:3100/v1'


def completion(content='Chào bạn!', finish='stop', usage=None):
    body = {'id': 'c1', 'object': 'chat.completion', 'created': 1, 'model': 'claude-sonnet-5-5',
            'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': content}, 'finish_reason': finish}]}
    if usage is not False:
        body['usage'] = usage or {'prompt_tokens': 300, 'completion_tokens': 12, 'total_tokens': 312}
    return httpx2.Response(200, json=body)


def error(status, message='boom', kind='server_error'):
    return httpx2.Response(status, json={'error': {'message': message, 'type': kind}})


class Server:
    """Scripted claude-server: each request consumes the next item (a Response or an exception class)."""
    def __init__(self, *script):
        self.script, self.requests = list(script), []

    def __call__(self, request):
        self.requests.append(request)
        item = self.script.pop(0)
        if isinstance(item, type) and issubclass(item, Exception):
            raise item('scripted', request=request)
        return item

    def client(self, base_url=BASE):
        return LLMClient(base_url, 'none', 'claude-sonnet-5-5', 300, http_client=httpx2.Client(transport=httpx2.MockTransport(self)))

    def bodies(self):
        return [json.loads(r.content) for r in self.requests]


MESSAGES = [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'Xin chào'}]


class ChatTests(SimpleTestCase):
    def test_success_is_parsed(self):
        server = Server(completion())
        reply = server.client().chat(MESSAGES)
        self.assertEqual(reply, LLMReply('Chào bạn!', 'stop', {'prompt_tokens': 300, 'completion_tokens': 12, 'total_tokens': 312}))
        request = server.requests[0]
        self.assertEqual((request.method, str(request.url)), ('POST', f'{BASE}/chat/completions'))
        self.assertEqual(server.bodies()[0]['model'], 'claude-sonnet-5-5')
        self.assertEqual(server.bodies()[0]['messages'], MESSAGES)

    def test_stream_is_never_requested(self):
        server = Server(completion())
        server.client().chat(MESSAGES)
        self.assertIsNot(server.bodies()[0].get('stream'), True)

    def test_missing_usage_counts_as_zero(self):
        reply = Server(completion(usage=False)).client().chat(MESSAGES)
        self.assertEqual(reply.usage, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0})

    def test_empty_content_is_an_error(self):
        for content in ('', '   ', None):
            with self.assertRaises(LLMError) as ctx:
                Server(completion(content)).client().chat(MESSAGES)
            self.assertEqual(ctx.exception.kind, 'empty')

    def test_retries_once_on_500_and_504(self):
        for status in (500, 504):
            server = Server(error(status), completion('Ok'))
            self.assertEqual(server.client().chat(MESSAGES).content, 'Ok')
            self.assertEqual(len(server.requests), 2)

    def test_gives_up_after_one_retry(self):
        server = Server(error(500), error(500), completion())
        with self.assertRaises(LLMError) as ctx:
            server.client().chat(MESSAGES)
        self.assertEqual((ctx.exception.kind, ctx.exception.status, len(server.requests)), ('server', 500, 2))

    def test_no_retry_on_client_errors_and_connection_problems(self):
        for item in (error(401, 'Not logged in'), error(400, 'bad body'), httpx2.ConnectError, httpx2.ReadTimeout):
            server = Server(item, completion())
            with self.assertRaises(LLMError):
                server.client().chat(MESSAGES)
            self.assertEqual(len(server.requests), 1, item)

    def test_each_error_kind_has_its_message(self):
        cases = [
            (httpx2.ConnectError, 'not_running', None, 'Máy chủ LLM chưa khởi động, chạy npm start trong claude-server'),
            (error(401, 'Not logged in'), 'not_logged_in', 401, 'Máy chưa đăng nhập Claude, chạy claude login'),
            (httpx2.ReadTimeout, 'timeout', None, 'LLM trả lời quá lâu, thử lại'),
            (error(400, 'stream=true is not supported'), 'programming', 400,
             'Lỗi lập trình: client đã gửi stream=true, claude-server không hỗ trợ stream'),
            (error(400, 'messages must be a non-empty array'), 'bad_request', 400, None),
            (error(502, 'bad gateway'), 'server', 502, 'Máy chủ LLM gặp lỗi, thử lại sau'),
        ]
        for item, kind, status, message in cases:
            with self.assertRaises(LLMError) as ctx:
                Server(item).client().chat(MESSAGES)
            err = ctx.exception
            self.assertEqual((err.kind, err.status), (kind, status), item)
            if message:
                self.assertEqual(err.user_message, message)
            self.assertTrue(err.user_message)

    def test_504_twice_is_a_timeout(self):
        with self.assertRaises(LLMError) as ctx:
            Server(error(504, 'over 300 s'), error(504, 'over 300 s')).client().chat(MESSAGES)
        self.assertEqual((ctx.exception.kind, ctx.exception.user_message), ('timeout', 'LLM trả lời quá lâu, thử lại'))


class HealthTests(SimpleTestCase):
    def test_root_strips_v1(self):
        self.assertEqual(health_root('http://localhost:3100/v1'), 'http://localhost:3100')
        self.assertEqual(health_root('http://localhost:3100/v1/'), 'http://localhost:3100')
        self.assertEqual(health_root('http://localhost:3100'), 'http://localhost:3100')
        self.assertEqual(health_root('http://h/api/v1x'), 'http://h/api/v1x')

    def test_ok(self):
        server = Server(httpx2.Response(200, json={'ok': True, 'running': 1, 'waiting': 2}))
        self.assertEqual(server.client().health(), {'ok': True, 'running': 1, 'waiting': 2, 'error': None})
        self.assertEqual(str(server.requests[0].url), 'http://localhost:3100/health')

    def test_refused(self):
        result = Server(httpx2.ConnectError).client().health()
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'Máy chủ LLM chưa khởi động, chạy npm start trong claude-server')
        self.assertIsNone(result['running'])

    def test_bad_answers_are_not_ok(self):
        for response in (httpx2.Response(500, text='x'), httpx2.Response(200, text='not json'), httpx2.Response(200, json={'ok': False})):
            result = Server(response).client().health()
            self.assertFalse(result['ok'])
            self.assertTrue(result['error'])
