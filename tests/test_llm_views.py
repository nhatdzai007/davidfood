"""/api/chat, /api/health and the website widget in claude-server mode. The LLM is always a fake: no network."""
import json
import threading
import time
from unittest import mock

import httpx2
from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.intelligence import chat, llm_client, llm_views, views
from apps.intelligence.chat_service import HistoryStore
from apps.intelligence.llm_client import LLMClient, LLMError, LLMReply
from apps.intelligence.models import ChatConversation
from .base import BusinessCase
from .test_chat import ChatBase, events

LOCAL = dict(CHAT_LLM=True, CHAT_AI=False, CHAT_BACKEND_RESOLVED='local')
USAGE = {'prompt_tokens': 300, 'completion_tokens': 12, 'total_tokens': 312}


class FakeLLM:
    def __init__(self, *replies, delay=0):
        self.replies, self.calls, self.delay = list(replies), [], delay

    def chat(self, messages):
        self.calls.append(messages)
        time.sleep(self.delay)
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def ok(text='Mình gợi ý **Cơm gà** 50,000đ nhé.'):
    return LLMReply(text, 'stop', dict(USAGE))


def health_client(response_or_exc):
    def handler(request):
        if isinstance(response_or_exc, type):
            raise response_or_exc('scripted', request=request)
        return response_or_exc
    return LLMClient('http://localhost:3100/v1', 'none', 'claude-sonnet-5-5', 300, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))


class ApiChatTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        patches = [mock.patch.object(llm_views, 'api_store', HistoryStore()),
                   mock.patch.object(llm_views, 'public_facts', return_value='- [Cơm gà](/mon-an/com-ga/) – **50,000đ**')]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def post(self, body):
        return self.client.post('/api/chat', json.dumps(body), content_type='application/json')

    def ask(self, fake, message='Có cơm gà không?', session='sess-0001'):
        with mock.patch.object(llm_client, 'get_client', return_value=fake):
            return self.post({'session_id': session, 'message': message})

    def test_get_is_not_allowed_and_input_is_validated(self):
        self.assertEqual(self.client.get('/api/chat').status_code, 405)
        self.assertEqual(self.client.post('/api/chat', 'not json', content_type='application/json').status_code, 400)
        for body in [{'session_id': 'short', 'message': 'hi'}, {'session_id': 'bad id with spaces', 'message': 'hi'},
                     {'session_id': 'x' * 65, 'message': 'hi'}, {'session_id': 'sess-0001', 'message': '  '},
                     {'session_id': 'sess-0001', 'message': 'x' * 1001}, {'session_id': 'sess-0001'}, ['list']]:
            self.assertEqual(self.post(body).status_code, 400, body)

    @override_settings(**LOCAL)
    def test_reply_usage_and_history(self):
        fake = FakeLLM(ok('Một'), ok('Hai'))
        response = self.ask(fake)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'reply': 'Một', 'usage': USAGE, 'mode': 'llm'})
        self.assertIn('Cơm gà', fake.calls[0][1]['content'])  # public facts go in as a second system message
        self.ask(fake, 'Còn món chay?')
        self.assertEqual([m['content'] for m in fake.calls[1][2:]], ['Có cơm gà không?', 'Một', 'Còn món chay?'])

    @override_settings(**LOCAL)
    def test_errors_map_to_status_and_vietnamese_message(self):
        cases = [('not_running', 503), ('not_logged_in', 503), ('timeout', 504), ('programming', 500), ('server', 500), ('empty', 500)]
        for kind, status in cases:
            cache.clear()
            response = self.ask(FakeLLM(LLMError(kind, None, 'x')))
            self.assertEqual(response.status_code, status, kind)
            self.assertEqual(response.json(), {'error': llm_client.USER_MESSAGES[kind], 'kind': kind})

    @override_settings(**LOCAL)
    def test_failed_turn_is_not_stored_and_down_server_is_skipped(self):
        fake = FakeLLM(LLMError('not_running'))
        self.assertEqual(self.ask(fake).status_code, 503)
        self.assertEqual(llm_views.api_store.get('127.0.0.1:sess-0001'), [])
        self.assertEqual(self.ask(fake).status_code, 503)
        self.assertEqual(len(fake.calls), 1)  # second call skipped for a few seconds

    @override_settings(**LOCAL)
    def test_history_is_bound_to_the_caller(self):
        self.ask(FakeLLM(ok('Một')))
        self.assertEqual(len(llm_views.api_store.get('127.0.0.1:sess-0001')), 2)
        fake = FakeLLM(ok('Hai'))
        with mock.patch.object(llm_client, 'get_client', return_value=fake):
            self.client.post('/api/chat', json.dumps({'session_id': 'sess-0001', 'message': 'nhắc lại câu tôi hỏi'}),
                             content_type='application/json', REMOTE_ADDR='10.0.0.9')
        self.assertEqual([m['role'] for m in fake.calls[0]], ['system', 'system', 'user'])  # no one else's history

    @override_settings(**LOCAL)
    def test_success_clears_login_memo(self):
        llm_client.remember_down(LLMError('not_logged_in'))
        cache.delete(llm_client.DOWN_KEY)
        self.assertEqual(self.ask(FakeLLM(ok())).status_code, 200)
        self.assertFalse(llm_client.login_failed())

    def test_rules_mode_answers_with_facts(self):
        response = self.ask(FakeLLM())
        self.assertEqual(response.json(), {'reply': '- [Cơm gà](/mon-an/com-ga/) – **50,000đ**', 'usage': None, 'mode': 'rules'})

    def test_rate_limit(self):
        with mock.patch.dict(views.CHAT_RATE, {'guest': (1, 600)}):
            self.assertEqual(self.ask(FakeLLM()).status_code, 200)
            self.assertEqual(self.ask(FakeLLM()).status_code, 429)


class ApiHealthTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_rules_mode(self):
        self.assertEqual(self.client.get('/api/health').json(), {'ok': True, 'backend': 'rules', 'model': settings.LLM_MODEL, 'llm': None})

    @override_settings(**LOCAL)
    def test_up_but_not_logged_in_stays_down(self):
        up = health_client(httpx2.Response(200, json={'ok': True, 'running': 0, 'waiting': 0}))
        llm_client.remember_down(LLMError('not_logged_in'))
        with mock.patch.object(llm_client, 'get_client', return_value=up):
            body = self.client.get('/api/health').json()
        self.assertEqual((body['ok'], body['reason'], body['llm']['error']), (False, 'not_logged_in', 'Máy chưa đăng nhập Claude, chạy claude login'))
        self.assertEqual(llm_client.recently_down().kind, 'not_logged_in')  # the skip memo is kept
        llm_client.remember_down(LLMError('not_running'))
        with mock.patch.object(llm_client, 'get_client', return_value=up):
            self.client.get('/api/health')
        self.assertIsNone(llm_client.recently_down())  # a refused connection is cleared once /health answers

    @override_settings(**LOCAL)
    def test_local_ok_and_down(self):
        up = health_client(httpx2.Response(200, json={'ok': True, 'running': 0, 'waiting': 0}))
        with mock.patch.object(llm_client, 'get_client', return_value=up):
            body = self.client.get('/api/health').json()
        self.assertEqual((body['ok'], body['backend'], body['llm']['running']), (True, 'local', 0))
        with mock.patch.object(llm_client, 'get_client', return_value=health_client(httpx2.ConnectError)):
            body = self.client.get('/api/health').json()
        self.assertFalse(body['ok'])
        self.assertEqual(body['llm']['error'], 'Máy chủ LLM chưa khởi động, chạy npm start trong claude-server')
        self.assertEqual(llm_client.recently_down().kind, 'not_running')
        self.assertEqual(self.client.post('/api/health').status_code, 405)


class PublicFactsTests(BusinessCase):
    def test_api_context_never_contains_personal_data(self):
        self.new_order()
        facts = llm_views.public_facts('đơn hàng của tôi')
        self.assertIn('đăng nhập', facts)
        self.assertIn('Cơm gà', llm_views.public_facts('com ga gia bao nhieu'))


@override_settings(**LOCAL)
class WidgetLocalModeTests(ChatBase):
    def ask(self, fake, message='com ga gia bao nhieu'):
        self.client.force_login(self.customer)
        with mock.patch.object(llm_client, 'get_client', return_value=fake):
            return events(self.send(message))

    def test_llm_answer_with_usage(self):
        fake = FakeLLM(ok())
        evs = self.ask(fake)
        self.assertEqual(evs[0], {'type': 'status', 'text': 'Đang tra cứu dữ liệu…'})
        self.assertEqual(''.join(e['text'] for e in evs if e['type'] == 'delta'), 'Mình gợi ý **Cơm gà** 50,000đ nhé.')
        self.assertEqual(evs[-1], {'type': 'done', 'turns_left': 29, 'usage': USAGE, 'mode': 'llm'})
        messages = fake.calls[0]
        self.assertIn('Trợ lý DavidFood', messages[0]['content'])
        self.assertIn('Dữ liệu tra cứu từ hệ thống DavidFood', messages[1]['content'])
        self.assertIn('/mon-an/com-ga/', messages[1]['content'])
        self.assertIn('<ngu_canh>', messages[1]['content'])
        self.assertEqual(messages[-1], {'role': 'user', 'content': 'com ga gia bao nhieu'})
        conv = ChatConversation.objects.get()
        self.assertEqual((conv.transcript[-1]['mode'], conv.transcript[-1]['usage']), ('llm', USAGE))
        self.assertEqual((conv.input_tokens, conv.output_tokens), (300, 12))
        self.assertEqual(self.client.get('/api/tro-ly/lich-su/').json()['transcript'][-1]['usage'], USAGE)

    def test_history_is_resent(self):
        fake = FakeLLM(ok('Một'), ok('Hai'))
        self.ask(fake, 'chào')
        self.ask(fake, 'còn món chay?')
        self.assertEqual(fake.calls[1][2:], [{'role': 'user', 'content': 'chào'}, {'role': 'assistant', 'content': 'Một'},
                                             {'role': 'user', 'content': 'còn món chay?'}])

    def test_failure_falls_back_to_rule_answer_with_notice(self):
        fake = FakeLLM(LLMError('not_running'))
        evs = self.ask(fake)
        self.assertIn('Cơm gà', ''.join(e['text'] for e in evs if e['type'] == 'delta'))
        notice = next(e for e in evs if e['type'] == 'notice')
        # shoppers get a customer-facing text, never the operator instruction
        self.assertEqual(notice, {'type': 'notice', 'kind': 'not_running', 'text': chat.CUSTOMER_NOTICE['not_running']})
        self.assertEqual(evs[-1], {'type': 'done', 'turns_left': 29, 'usage': None, 'mode': 'rules'})
        self.assertFalse(any(e['type'] == 'error' for e in evs))
        entry = ChatConversation.objects.get().transcript[-1]
        self.assertEqual((entry['mode'], entry['notice']), ('rules', chat.CUSTOMER_NOTICE['not_running']))
        evs = self.ask(fake, 'còn món chay?')  # server known down: answered by rules without calling it again
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(evs[-1]['mode'], 'rules')

    def test_skipped_call_does_not_extend_the_skip(self):
        llm_client.remember_down(LLMError('not_running'))
        with mock.patch.object(llm_client, 'remember_down') as remember:
            evs = self.ask(FakeLLM())
        remember.assert_not_called()
        self.assertEqual(evs[-1]['mode'], 'rules')

    def test_staff_also_get_the_operator_detail(self):
        staff = self.users['admin']
        staff.is_staff = True
        staff.save(update_fields=['is_staff'])
        self.client.force_login(staff)
        with mock.patch.object(llm_client, 'get_client', return_value=FakeLLM(LLMError('not_logged_in'))):
            evs = events(self.send('com ga'))
        notice = next(e for e in evs if e['type'] == 'notice')
        self.assertEqual(notice['detail'], 'Máy chưa đăng nhập Claude, chạy claude login')

    def test_all_slots_busy_falls_back_without_calling(self):
        fake = FakeLLM(ok())
        with mock.patch.object(chat, 'LLM_SLOTS', threading.BoundedSemaphore(1)) as slots:
            slots.acquire()
            evs = self.ask(fake)
        self.assertEqual(fake.calls, [])
        self.assertEqual(next(e for e in evs if e['type'] == 'notice')['kind'], 'busy')
        self.assertEqual(evs[-1]['mode'], 'rules')

    def test_slot_is_released_after_the_call(self):
        with mock.patch.object(chat, 'LLM_SLOTS', threading.BoundedSemaphore(1)) as slots:
            self.ask(FakeLLM(ok()))
            time.sleep(0.05)  # done-callback runs in the worker thread
            self.assertTrue(slots.acquire(blocking=False))

    def test_add_to_cart_card_still_shown(self):
        evs = self.ask(FakeLLM(ok('Bạn bấm nút bên dưới nhé.')), 'đặt 2 phần cơm gà')
        action = next(e['action'] for e in evs if e['type'] == 'action')
        self.assertEqual((action['dish_id'], action['quantity']), (self.dish.pk, 2))

    def test_keep_alive_status_while_waiting(self):
        with mock.patch.object(chat, 'LLM_TICK', 0.05):
            evs = self.ask(FakeLLM(ok(), delay=0.3))
        waiting = [e for e in evs if e['type'] == 'status' and e.get('waiting') is not None]
        self.assertGreaterEqual(len(waiting), 2)
        self.assertEqual(waiting[0]['text'], 'Đang soạn câu trả lời…')
        self.assertEqual(evs[-1]['mode'], 'llm')

    def test_history_reports_backend(self):
        self.assertEqual(self.client.get('/api/tro-ly/lich-su/').json()['backend'], 'local')


class RulesModeDoneTests(ChatBase):
    def test_done_carries_mode_and_no_usage(self):
        evs = events(self.send('chào'))
        self.assertEqual((evs[-1]['mode'], evs[-1]['usage']), ('rules', None))
        self.assertEqual(self.client.get('/api/tro-ly/lich-su/').json()['backend'], 'rules')
