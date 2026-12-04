"""H39-B3.26 Groq privacy and provider: all offline, no network calls."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from satou.core.cloud_privacy_gateway_h39 import (
    CloudContext, authorize_cloud_text, prepare_synthetic_messages,
)
from satou.providers.groq_preview_h39 import (
    call_synthetic_groq, classify_http_error, GroqPreviewError, ENDPOINT,
)
from scripts.preview_groq_privacy_h39 import main, FIXTURE


class FakeResponse:
    status = 200
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, n):
        return json.dumps({
            "choices": [{"message": {"content": "Karena hamburan cahaya."}}],
            "usage": {"prompt_tokens": 21, "completion_tokens": 9,
                      "total_tokens": 30},
        }).encode()


class GroqPrivacyPreviewTests(unittest.TestCase):
    def test_offline_never_reads_key_or_constructs_provider(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider=lambda *a, **kw: 1/0), 0)
        self.assertIn("OFFLINE", "\n".join(lines))

    def test_explicit_consent_and_trusted_provenance_required(self):
        with self.assertRaises(PermissionError):
            authorize_cloud_text(CloudContext("Halo", "public_synthetic", False))
        for origin in ("file", "memory", "screen", "camera",
                       "private_user_chat", "sanitized_summary"):
            with self.assertRaises(PermissionError):
                authorize_cloud_text(CloudContext("Halo", origin, True))
        self.assertEqual(authorize_cloud_text(
            CloudContext(FIXTURE, "public_synthetic", True)), FIXTURE)

    def test_arbitrary_text_is_denied_even_when_labeled_synthetic(self):
        with self.assertRaises(PermissionError):
            prepare_synthetic_messages("Halo ini informasi pribadi saya.", consent=True)

    def test_obvious_credentials_blocked(self):
        for text in ("password=abc123", "api_key: my-secret",
                     "token=some-token", "Bearer some-token",
                     "gsk_0123456789abcdefghij"):
            with self.assertRaises(PermissionError):
                prepare_synthetic_messages(text, consent=True)

    def test_payload_is_fixed_text_only_no_tools(self):
        messages = prepare_synthetic_messages(FIXTURE, consent=True)
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertEqual(messages[-1]["content"], FIXTURE)
        with self.assertRaises(PermissionError):
            call_synthetic_groq(messages, live_opt_in=False, key="example_key_12345")

    def test_fake_transport_and_usage(self):
        seen = []
        def transport(req, timeout):
            seen.append(req)
            self.assertEqual(req.full_url, ENDPOINT)
            self.assertEqual(req.get_method(), "POST")
            self.assertIn("Bearer ", req.get_header("Authorization"))
            payload = json.loads(req.data)
            self.assertEqual(payload["model"], "openai/gpt-oss-20b")
            self.assertFalse(payload["stream"])
            self.assertNotIn("tools", payload)
            self.assertEqual(len(payload["messages"]), 2)
            return FakeResponse()
        result = call_synthetic_groq(
            prepare_synthetic_messages(FIXTURE, consent=True),
            live_opt_in=True, key="example_key_123456", transport=transport)
        self.assertEqual(result["usage"]["total_tokens"], 30)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("example_key_123456", str(result))

    def test_429_and_401_are_not_retried_or_echoed(self):
        for status, category in ((401, "authentication_failed"),
                                 (403, "model_or_account_forbidden"),
                                 (429, "rate_limited"),
                                 (503, "service_unavailable")):
            requests = []
            def transport(req, timeout):
                requests.append(req)
                raise HTTPError(ENDPOINT, status, "SECRET_BEARER", {}, io.BytesIO(b"SECRET"))
            with self.assertRaises(GroqPreviewError) as ctx:
                call_synthetic_groq(
                    prepare_synthetic_messages(FIXTURE, consent=True),
                    live_opt_in=True, key="example_key_123456", transport=transport)
            self.assertEqual(ctx.exception.category, category)
            self.assertEqual(len(requests), 1)
            self.assertNotIn("SECRET", str(ctx.exception))
        self.assertEqual(classify_http_error(429), "rate_limited")

    def test_cli_live_fake_prints_only_synthetic_result(self):
        lines = []
        def fake(messages, *, live_opt_in):
            self.assertTrue(live_opt_in)
            self.assertEqual(messages[-1]["content"], FIXTURE)
            return {"answer": "Karena cahaya tersebar.",
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                              "total_tokens": 15}}
        self.assertEqual(main(["--live-groq"], emit=lines.append, provider=fake), 0)
        self.assertIn("elapsed_ms=", "\n".join(lines))

    def test_invalid_model_response_fails_closed(self):
        class Bad:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, n):
                return b'{"choices":[]}'
        with self.assertRaises(GroqPreviewError) as ctx:
            call_synthetic_groq(
                prepare_synthetic_messages(FIXTURE, consent=True),
                live_opt_in=True, key="example_key_123456",
                transport=lambda req, timeout: Bad())
        self.assertEqual(ctx.exception.category, "invalid_response")


if __name__ == "__main__":
    unittest.main()
