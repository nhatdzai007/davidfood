"""Real claude-server round trip. Skipped unless http://localhost:3100/health answers ok within 2 s."""
import unittest

import httpx2
from django.test import SimpleTestCase

from apps.intelligence.llm_client import LLMClient

BASE_URL = 'http://localhost:3100/v1'


def server_up():
    try:
        with httpx2.Client(trust_env=False, timeout=2) as client:
            return client.get('http://localhost:3100/health').json().get('ok') is True
    except Exception:
        return False


@unittest.skipUnless(server_up(), 'claude-server không chạy ở http://localhost:3100')
class ClaudeServerIntegrationTests(SimpleTestCase):
    def test_one_short_vietnamese_message(self):
        client = LLMClient(BASE_URL, 'none', 'claude-sonnet-5-5', 300)
        reply = client.chat([{'role': 'system', 'content': 'Trả lời bằng tiếng Việt, một câu ngắn.'},
                             {'role': 'user', 'content': 'Chào bạn, bạn khỏe không?'}])
        self.assertTrue(reply.content.strip())
        self.assertGreater(reply.usage['total_tokens'], 0)
