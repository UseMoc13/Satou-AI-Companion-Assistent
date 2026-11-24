"""Offline regression tests: Groq Python urllib edge compatibility."""
import json
import unittest

from satou.core.cloud_privacy_gateway_h39 import FIXTURE, prepare_synthetic_messages
from satou.providers.groq_preview_h39 import (
    ENDPOINT, USER_AGENT, call_synthetic_groq,
)


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return b'{"choices":[{"message":{"content":"Langit biru karena hamburan Rayleigh."}}],"usage":{"total_tokens":21}}'


class GroqUserAgentFixTests(unittest.TestCase):
    def test_descriptive_user_agent_replaces_urllib_default(self):
        captured = []

        def fake_transport(request, timeout):
            captured.append(request)
            return FakeResponse()

        output = call_synthetic_groq(
            prepare_synthetic_messages(FIXTURE, consent=True),
            live_opt_in=True, key="example_key_123456",
            request_variant="minimal", transport=fake_transport,
        )
        self.assertEqual(len(captured), 1)
        req = captured[0]
        self.assertEqual(req.full_url, ENDPOINT)
        self.assertEqual(req.get_header("User-agent"), USER_AGENT)
        self.assertNotIn("Python-urllib", USER_AGENT)
        self.assertEqual(req.get_header("Accept"), "application/json")
        self.assertEqual(output["usage"]["total_tokens"], 21)

    def test_full_variant_gets_same_header_and_has_no_tools(self):
        captured = []
        def fake_transport(request, timeout):
            captured.append(request)
            return FakeResponse()
        call_synthetic_groq(
            prepare_synthetic_messages(FIXTURE, consent=True),
            live_opt_in=True, key="example_key_123456",
            request_variant="full", transport=fake_transport,
        )
        req = captured[0]
        self.assertEqual(req.get_header("User-agent"), USER_AGENT)
        body = json.loads(req.data)
        self.assertEqual(body["messages"][-1]["content"], FIXTURE)
        self.assertNotIn("tools", body)

    def test_no_live_consent_blocks_before_http_transport(self):
        with self.assertRaises(PermissionError):
            call_synthetic_groq(
                prepare_synthetic_messages(FIXTURE, consent=True),
                live_opt_in=False, key="example_key_123456",
                transport=lambda *args, **kwargs: self.fail("network called"),
            )


if __name__ == "__main__":
    unittest.main()
