import json
from types import SimpleNamespace
from unittest import mock

import anthropic
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from apps.commerce.models import CartItem
from apps.intelligence import chat, chat_rules, chat_tools, views
from apps.intelligence.models import ChatConversation, ChatUsageDay
from .base import BusinessCase


class Block:
    def __init__(self, **fields):
        self.__dict__.update(fields)

    def to_dict(self, **_):
        return dict(self.__dict__)


def text(t):
    return Block(type='text', text=t)


def tool(name, args, tid='toolu_1'):
    return Block(type='tool_use', id=tid, name=name, input=args)


def usage(i=100, o=20, iterations=None):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_creation_input_tokens=0, cache_read_input_tokens=0, iterations=iterations)


def reply(*blocks, stop=None, use=None):
    stop = stop or ('tool_use' if any(b.type == 'tool_use' for b in blocks) else 'end_turn')
    return SimpleNamespace(content=list(blocks), stop_reason=stop, usage=use or usage())


class FakeStream:
    def __init__(self, final, fail_after=None):
        self.final, self.fail_after = final, fail_after
        self.current_message_snapshot = SimpleNamespace(usage=final.usage)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        for b in self.final.content:
            if b.type == 'text':
                yield SimpleNamespace(type='text', text=b.text)
            elif b.type == 'tool_use':
                yield SimpleNamespace(type='content_block_start', content_block=b)
        if self.fail_after:
            raise self.fail_after

    def get_final_message(self):
        return self.final


class FakeClient:
    """Scripted stand-in for anthropic.Anthropic(): each stream() call consumes the next scripted item."""
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **kwargs):
        self.calls.append(json.loads(json.dumps(kwargs, default=str)))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, FakeStream):
            return item
        return FakeStream(item)


def events(response):
    body = b''.join(response.streaming_content).decode()
    return [json.loads(chunk[6:]) for chunk in body.split('\n\n') if chunk.startswith('data: ')]


def api_error(cls, status):
    import httpx2
    request = httpx2.Request('POST', 'https://api.anthropic.com/v1/messages')
    return cls('boom', response=httpx2.Response(status, request=request), body=None)


class ChatBase(BusinessCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def send(self, message='Có món cơm nào ngon không?', client=None):
        return (client or self.client).post('/api/tro-ly/gui/', json.dumps({'message': message, 'page': '/goi-y-mon-an/'}),
                                            content_type='application/json')

    def run_chat(self, fake, message='Có món cơm nào ngon không?', login=True):
        if login:
            self.client.force_login(self.customer)
        with mock.patch.object(chat, 'get_client', return_value=fake):
            response = self.send(message)
            return response, events(response) if response.status_code == 200 else []


@override_settings(CHAT_AI=True)
class AIChatTests(ChatBase):
    def test_tool_roundtrip_streams_answer_and_persists_history(self):
        fake = FakeClient(reply(text('Để mình tìm nhé.'), tool('search_dishes', {'query': 'Cơm'})), reply(text('Có **Cơm gà** giá 50,000đ.')))
        response, evs = self.run_chat(fake)
        self.assertEqual(response['Content-Type'], 'text/event-stream; charset=utf-8')
        self.assertIn('Có **Cơm gà** giá 50,000đ.', ''.join(e['text'] for e in evs if e['type'] == 'delta'))
        self.assertEqual(evs[-1]['type'], 'done')
        conv = ChatConversation.objects.get()
        self.assertEqual([m['role'] for m in conv.messages], ['user', 'assistant', 'user', 'assistant'])
        self.assertEqual(conv.prompt_hash, chat.PROMPT_HASH)
        result = conv.messages[2]['content'][0]
        self.assertEqual(result['tool_use_id'], 'toolu_1')
        self.assertIn('Cơm gà', result['content'])
        self.assertEqual(conv.transcript[-1]['text'], 'Để mình tìm nhé.\n\nCó **Cơm gà** giá 50,000đ.')
        first = fake.calls[0]
        self.assertEqual((first['model'], first['fallbacks']), ('claude-opus-5-5', 'default'))
        self.assertEqual(first['betas'], [chat.BINDING_BETA, chat.FALLBACK_BETA])
        self.assertEqual(first['thinking'], {'type': 'adaptive', 'block_binding': {'prefix_mismatch_behavior': 'drop_block'}})
        self.assertEqual(first['cache_control'], {'type': 'ephemeral'})
        self.assertTrue(all(t['eager_input_streaming'] for t in first['tools']))
        self.assertNotIn('tool_choice', first)

    def test_history_is_append_only_across_turns(self):
        self.run_chat(FakeClient(reply(text('Chào bạn!'))))
        first = ChatConversation.objects.get().messages
        fake = FakeClient(reply(text('Ok.')))
        self.run_chat(fake, 'Còn món chay?')
        self.assertEqual(fake.calls[0]['messages'][:len(first)], first)
        self.assertEqual(ChatConversation.objects.get().turns, 2)

    def test_changed_prompt_starts_a_fresh_model_context(self):
        self.run_chat(FakeClient(reply(text('Chào bạn!'))))
        ChatConversation.objects.update(prompt_hash='old')
        fake = FakeClient(reply(text('Ok.')))
        self.run_chat(fake, 'Còn món chay?')
        self.assertEqual(len(fake.calls[0]['messages']), 1)
        self.assertEqual(len(ChatConversation.objects.get().transcript), 4)  # what the customer sees is kept

    def test_bad_request_resets_context_instead_of_failing_forever(self):
        self.run_chat(FakeClient(reply(text('Chào bạn!'))))
        _, evs = self.run_chat(FakeClient(api_error(anthropic.BadRequestError, 400)), 'Tiếp nhé')
        self.assertEqual(evs[-1]['type'], 'error')
        self.assertEqual(ChatConversation.objects.get().messages, [])

    def test_propose_add_to_cart_only_shows_a_button(self):
        fake = FakeClient(reply(tool('propose_add_to_cart', {'dish_id': self.dish.pk, 'quantity': 2, 'person': 'Người 1'})), reply(text('Bạn bấm nút để thêm nhé.')))
        _, evs = self.run_chat(fake, 'Cho mình 2 cơm gà')
        action = next(e['action'] for e in evs if e['type'] == 'action')
        self.assertEqual((action['dish_id'], action['quantity'], action['person']), (self.dish.pk, 2, 'Người 1'))
        self.assertEqual(action['post_url'], f'/gio-hang/them/{self.dish.pk}/')
        self.assertFalse(CartItem.objects.exists())

    def test_refusal_and_empty_answers_are_not_saved(self):
        _, evs = self.run_chat(FakeClient(reply(text('...'), stop='refusal')))
        self.assertTrue(any(e['type'] == 'reset_turn' for e in evs))
        _, evs = self.run_chat(FakeClient(reply(Block(type='thinking', thinking='', signature='s'))))
        self.assertEqual(evs[-1]['type'], 'error')
        self.assertEqual(ChatConversation.objects.get().messages, [])

    def test_unsigned_thinking_block_is_never_stored(self):
        self.run_chat(FakeClient(reply(Block(type='thinking', thinking='', signature=''), text('Hết token'), stop='max_tokens')))
        stored = ChatConversation.objects.get().messages[1]['content']
        self.assertEqual([b['type'] for b in stored], ['text'])

    def test_unparseable_tool_json_is_retried_then_gives_up_without_saving(self):
        _, evs = self.run_chat(FakeClient(ValueError('bad json'), ValueError('bad json'), ValueError('bad json')))
        self.assertEqual(evs[-1]['type'], 'error')
        self.assertEqual(ChatConversation.objects.get().messages, [])

    def test_last_step_is_steered_by_text_not_tool_choice(self):
        replies = [reply(tool('get_store_info', {}, tid=f'toolu_{i}')) for i in range(chat.MAX_STEPS - 1)] + [reply(text('Tóm lại…'))]
        fake = FakeClient(*replies)
        self.run_chat(fake)
        self.assertTrue(all('tool_choice' not in call for call in fake.calls))
        self.assertEqual(fake.calls[-1]['messages'][-1]['content'][-1], {'type': 'text', 'text': chat.LAST_STEP_NOTE})

    def test_usage_counts_fallback_iterations_and_aborted_steps(self):
        iterations = [SimpleNamespace(input_tokens=50, output_tokens=5), SimpleNamespace(input_tokens=60, output_tokens=7)]
        self.run_chat(FakeClient(reply(text('Hi'), use=usage(60, 7, iterations))))
        day = ChatUsageDay.objects.get(date=timezone.localdate())
        self.assertEqual((day.input_tokens, day.output_tokens), (110, 12))
        aborted = FakeStream(reply(text('Đang nói dở'), use=usage(500, 30)), fail_after=api_error(anthropic.InternalServerError, 500))
        self.run_chat(FakeClient(aborted), 'Tiếp')
        day.refresh_from_db()
        self.assertEqual(day.output_tokens, 42)

    def test_daily_limit_enforced(self):
        self.run_chat(FakeClient(reply(text('Hi'))))
        with override_settings(CHAT_DAILY_TOKEN_LIMIT=50):
            response, _ = self.run_chat(FakeClient())
        self.assertEqual(response.status_code, 503)

    def test_concurrent_turn_is_not_merged(self):
        self.client.force_login(self.customer)
        with mock.patch.object(chat, 'get_client', return_value=FakeClient(reply(text('a')))):
            response = self.send()
            ChatConversation.objects.update(turns=5)  # another request finished a turn meanwhile
            evs = events(response)
        self.assertEqual(evs[-1]['type'], 'done')
        self.assertEqual(ChatConversation.objects.get().transcript, [])

    def test_no_fallback_param_for_models_without_it(self):
        with override_settings(CHAT_MODEL='claude-haiku-5-5'):
            kwargs = chat._request_kwargs([])
        self.assertNotIn('fallbacks', kwargs)
        self.assertEqual(kwargs['betas'], [chat.BINDING_BETA])


class FreeModeTests(ChatBase):
    def ask(self, message, login=True):
        if login:
            self.client.force_login(self.customer)
        response = self.send(message)
        evs = events(response)
        return ''.join(e.get('text', '') for e in evs if e['type'] == 'delta'), [e['action'] for e in evs if e['type'] == 'action']

    def test_answers_without_any_api_call(self):
        with mock.patch.object(chat, 'get_client', side_effect=AssertionError('no API call in free mode')):
            reply_text, _ = self.ask('com ga gia bao nhieu')
        self.assertIn('Cơm gà', reply_text)
        self.assertIn('/mon-an/com-ga/', reply_text)
        conv = ChatConversation.objects.get()
        self.assertEqual((conv.turns, conv.messages), (1, []))

    def test_vegetarian_and_price_filters(self):
        reply_text, _ = self.ask('món chay dưới 40k')
        self.assertIn('Cơm rau', reply_text)
        self.assertNotIn('Cơm gà', reply_text)

    def test_people_and_budget_use_recommendation_with_children(self):
        reply_text, _ = self.ask('nhà mình 1 người lớn 2 bé, 100 nghìn')
        self.assertIn('1 người lớn, 2 trẻ em', reply_text)

    def test_orders_need_login(self):
        reply_text, _ = self.ask('đơn hàng của tôi', login=False)
        self.assertIn('đăng nhập', reply_text)

    def test_order_lookup_and_promotions(self):
        order = self.new_order()
        reply_text, _ = self.ask(f'kiểm tra đơn {order.code.lower()}')
        self.assertIn(order.code, reply_text)
        reply_text, _ = self.ask('có mã giảm giá không')
        self.assertIn('TEST20', reply_text)

    def test_order_a_dish_shows_button_only(self):
        reply_text, actions = self.ask('đặt 2 phần cơm gà')
        self.assertEqual((actions[0]['dish_id'], actions[0]['quantity']), (self.dish.pk, 2))
        self.assertFalse(CartItem.objects.exists())

    def test_allergen_question(self):
        reply_text, _ = self.ask('cơm gà có thành phần gì, mình dị ứng')
        self.assertIn('đậu nành', reply_text)

    def test_browser_gps_is_used_for_nearby_places_but_not_stored(self):
        self.client.force_login(self.customer)
        places = [{'name': 'Quán Thật', 'kind': 'restaurant', 'kind_label': 'Nhà hàng', 'cuisine_label': 'Món Việt', 'distance': 0.2,
                   'address': 'Lê Lợi', 'lat': 10.778, 'lng': 106.701}]
        with mock.patch('apps.catalog.nearby.real_places', return_value=places) as real:
            response = self.client.post('/api/tro-ly/gui/', json.dumps({'message': 'quán gần đây', 'location': {'lat': 10.77689123, 'lng': 106.70091987}}),
                                        content_type='application/json')
            reply_text = ''.join(e.get('text', '') for e in events(response) if e['type'] == 'delta')
        self.assertEqual(real.call_args.args[:2], (10.777, 106.701))  # rounded to ~100 m before use
        self.assertIn('Quán Thật', reply_text)
        self.assertIn('vị trí hiện tại của bạn', reply_text)
        self.assertNotIn('10.77', json.dumps(ChatConversation.objects.get().transcript))  # the mini map is shown live only

    def test_nearby_answer_comes_with_a_mini_map(self):
        self.client.force_login(self.customer)
        places = [{'name': 'Quán Thật', 'kind': 'restaurant', 'kind_label': 'Nhà hàng', 'cuisine_label': '', 'distance': 0.2,
                   'address': '', 'lat': 21.025, 'lng': 105.791}]
        with mock.patch('apps.catalog.nearby.real_places', return_value=places):
            response = self.client.post('/api/tro-ly/gui/', json.dumps({'message': 'quán gần đây', 'location': {'lat': 21.0241, 'lng': 105.7902}}),
                                        content_type='application/json')
            card = next(e['action'] for e in events(response) if e['type'] == 'action')
        self.assertEqual((card['type'], card['center'], card['places'][0]['name']), ('map', [21.024, 105.79], 'Quán Thật'))

    def test_invalid_location_is_ignored(self):
        for bad in [{'lat': 'x', 'lng': 1}, {'lat': 95, 'lng': 1}, {'lat': True, 'lng': 1}, [10, 106], None]:
            self.assertIsNone(views._parse_location(bad), bad)
        reply_text, _ = self.ask('quán quanh đây', login=False)
        self.assertIn('Chia sẻ vị trí', reply_text)

    def test_unknown_question_gets_menu(self):
        reply_text, _ = self.ask('thời tiết hôm nay thế nào')
        self.assertIn('Mình có thể giúp bạn', reply_text)

    def test_parsers(self):
        n = chat_rules.normalized
        self.assertEqual(chat_rules.parse_money(n('dưới 50k')), [50000])
        self.assertEqual(chat_rules.parse_money(n('1tr5')), [1500000])
        self.assertEqual(chat_rules.parse_money(n('300.000đ')), [300000])
        self.assertEqual(chat_rules.parse_money(n('300 nghìn')), [300000])
        self.assertEqual(chat_rules.parse_people(n('2 người lớn 3 trẻ em')), (2, 3))
        self.assertEqual(chat_rules.parse_people(n('năm người')), (5, 0))
        self.assertEqual(chat_rules.parse_people(n('5 người trong đó 2 bé')), (3, 2))


class ChatSecurityTests(ChatBase):
    def test_validation_and_limits(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.send('   ').status_code, 400)
        self.assertEqual(self.send('x' * 1001).status_code, 400)
        with mock.patch.dict(views.CHAT_RATE, {'user': (1, 600)}):
            self.assertEqual(self.send().status_code, 200)
            self.assertEqual(self.send().status_code, 429)
        with override_settings(CHAT_ENABLED=False):
            self.assertEqual(self.send().status_code, 503)

    def test_guest_limit_is_per_ip_not_per_session(self):
        with mock.patch.dict(views.CHAT_RATE, {'guest': (2, 600)}):
            for _ in range(2):
                fresh = self.client_class()  # new cookies every time
                self.assertEqual(self.send(client=fresh).status_code, 200)
            self.assertEqual(self.send(client=self.client_class()).status_code, 429)

    def test_history_does_not_create_sessions(self):
        response = self.client.get('/api/tro-ly/lich-su/')
        self.assertEqual(response.json()['transcript'], [])
        self.assertNotIn('sessionid', response.cookies)

    def test_turn_limit(self):
        with override_settings(CHAT_MAX_TURNS=1):
            self.client.force_login(self.customer)
            events(self.send())
            response = self.send()
        self.assertEqual(response.status_code, 409)
        self.assertTrue(response.json()['reset'])

    def test_conversation_belongs_to_one_account(self):
        self.client.force_login(self.customer)
        events(self.send('chào'))
        other = self.client_class()
        other.force_login(self.users['customer2'])
        self.assertEqual(other.get('/api/tro-ly/lich-su/').json()['transcript'], [])
        self.assertEqual(len(self.client.get('/api/tro-ly/lich-su/').json()['transcript']), 2)
        self.client.post('/api/tro-ly/moi/')
        self.assertEqual(self.client.get('/api/tro-ly/lich-su/').json()['transcript'], [])

    def test_guest_chat_is_not_handed_to_the_next_login(self):
        events(self.send('mình dị ứng tôm'))  # anonymous
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/api/tro-ly/lich-su/').json()['transcript'], [])

    def test_add_cart_json_branch_for_the_chat(self):
        self.client.force_login(self.customer)
        url, headers = f'/gio-hang/them/{self.dish.pk}/', {'HTTP_ACCEPT': 'application/json'}
        self.assertEqual(self.client.post(url, {'quantity': 2}, **headers).json()['cart_count'], 2)
        conflict = self.client.post(f'/gio-hang/them/{self.other_dish.pk}/', {'quantity': 1}, **headers)
        self.assertEqual((conflict.status_code, conflict.json()['need_replace']), (400, True))
        replaced = self.client.post(f'/gio-hang/them/{self.other_dish.pk}/', {'quantity': 1, 'replace': 'yes'}, **headers)
        self.assertEqual((replaced.json()['ok'], replaced.json()['cart_count']), (True, 1))
        restaurant_user = self.client_class()
        restaurant_user.force_login(self.users['restaurant'])
        self.assertEqual(restaurant_user.post(url, {'quantity': 1}, **headers).status_code, 403)

    def test_widget_rendered(self):
        self.assertContains(self.client.get('/'), 'data-chat-open')
        page = self.client.get('/goi-y-mon-an/')
        self.assertContains(page, 'chat-inline')
        self.assertNotContains(page, 'data-chat-open')


class FallbackEchoTests(BusinessCase):
    def test_internal_blocks_before_last_fallback_are_dropped(self):
        content = [Block(type='thinking', thinking='', signature='s1'), text('Phần đầu'), tool('search_dishes', {}),
                   Block(type='fallback', **{'from': {'model': 'a'}, 'to': {'model': 'b'}}),
                   Block(type='thinking', thinking='', signature='s2'), text('Phần sau')]
        self.assertEqual([b['type'] for b in chat.echo_content(content)], ['text', 'thinking', 'text'])

    def test_no_fallback_keeps_everything(self):
        content = [Block(type='thinking', thinking='', signature='s'), text('a')]
        self.assertEqual(len(chat.echo_content(content)), 2)


class ChatToolTests(BusinessCase):
    def ctx(self, user):
        return {'user': user, 'actions': []}

    def test_input_validation(self):
        anon = mock.Mock(is_authenticated=False)
        for args in [{'limit': 'x'}, {'unknown': 1}, {'limit': 99}, {'vegetarian': 'yes'}, {'max_price': True}, 'not-a-dict']:
            _, is_error = chat_tools.run_tool('search_dishes', args, self.ctx(anon))
            self.assertTrue(is_error, args)
        self.assertTrue(chat_tools.run_tool('get_dish_details', {}, self.ctx(anon))[1])
        self.assertTrue(chat_tools.run_tool('drop_database', {}, self.ctx(anon))[1])
        self.assertFalse(chat_tools.run_tool('get_store_info', {}, self.ctx(anon))[1])  # tools without parameters

    def test_search_returns_only_sellable_dishes_with_links(self):
        self.dish.available = False
        self.dish.save()
        result, is_error = chat_tools.run_tool('search_dishes', {'query': 'Cơm'}, self.ctx(self.customer))
        self.assertFalse(is_error)
        self.assertNotIn('Cơm gà', [d['name'] for d in result['dishes']])
        self.assertTrue(all(d['url'].startswith('/mon-an/') for d in result['dishes']))

    def test_private_tools_need_login_and_only_show_own_orders(self):
        anon = mock.Mock(is_authenticated=False)
        self.assertTrue(chat_tools.run_tool('my_orders', {}, self.ctx(anon))[1])
        self.new_order()
        mine, _ = chat_tools.run_tool('my_orders', {}, self.ctx(self.customer))
        theirs, _ = chat_tools.run_tool('my_orders', {}, self.ctx(self.users['customer2']))
        self.assertEqual(len(mine['orders']), 1)
        self.assertEqual(theirs['orders'], [])

    def test_recommend_meal_uses_children_portions(self):
        result, is_error = chat_tools.run_tool('recommend_meal', {'budget': 100000, 'adults': 1, 'children': 2}, self.ctx(self.customer))
        self.assertFalse(is_error)
        self.assertEqual(result['portions'], '1 người lớn, 2 trẻ em ≈ 2 suất')
        self.assertTrue(all(int(d['price'].rstrip('đ').replace('.', '')) <= 50000 for d in result['results']))

    def test_unavailable_dish_cannot_be_proposed(self):
        self.dish.stock = 1
        self.dish.save()
        self.assertTrue(chat_tools.run_tool('propose_add_to_cart', {'dish_id': self.dish.pk, 'quantity': 5}, self.ctx(self.customer))[1])

    def test_store_info_and_chef_tools(self):
        info, _ = chat_tools.run_tool('get_store_info', {}, self.ctx(self.customer))
        self.assertIn('Chuyển khoản ngân hàng (VietQR)', info['payment_methods'])
        chefs, _ = chat_tools.run_tool('find_chefs', {'vegetarian': 'any'}, self.ctx(self.customer))
        self.assertEqual(chefs['chefs'], [])
        offer, _ = chat_tools.run_tool('chef_offer_for_dish', {'dish_id': self.dish.pk, 'people': 4}, self.ctx(self.customer))
        self.assertIn('book_url', offer)
