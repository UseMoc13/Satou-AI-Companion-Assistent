"""H39-B3.27 offline-only Groq opt-in/fallback and privacy boundaries."""
import inspect
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
import io

from satou.core.groq_chat_gateway_h39 import (
    GroqChatState, cloud_text_allowed, handle_groq_command,
    process_typed_turn, start, state, stop,
)
from satou.providers.groq_preview_h39 import GroqPreviewError
from satou.providers.groq_chat_h39 import groq_chat, USER_AGENT


class LocalStub:
    base_url = "http://127.0.0.1:11434"
    def __init__(self):
        self.calls = []
    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return "Jawaban Qwen lokal."


class FakeAI:
    def __init__(self, character="satou", feature=True):
        self.settings = SimpleNamespace(
            groq_chat_enabled=feature, character_id=character,
            companion_enabled=True, assistant_enabled=True,
            dual_model_chat_enabled=False,
        )
        self.local = LocalStub()


def fake_cloud(messages):
    return {"answer": "Jawaban Groq.", "total_tokens": 25}


class ProviderResponse:
    status = 200
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, n):
        return (b'{"choices":[{"message":{"content":"Respons Groq."}}],'
                b'"usage":{"total_tokens":40}}')


class GroqOptInTests(unittest.TestCase):
    def test_disabled_by_default_and_requires_manual_mode_and_key(self):
        ai = FakeAI(feature=False)
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_test_not_real_abcdefgh"}):
            with self.assertRaises(ValueError):
                start(ai)
        self.assertFalse(state(ai).active)
        enabled = FakeAI()
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_test_not_real_abcdefgh"}):
            self.assertIn("aktif", start(enabled))
        self.assertTrue(state(enabled).active)
        self.assertIn("nonaktif", stop(enabled))
        self.assertFalse(state(enabled).active)

    def test_managed_character_only(self):
        ai = FakeAI(character="")
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_test_not_real_abcdefgh"}):
            with self.assertRaises(ValueError):
                start(ai)

    def test_manual_mode_does_not_auth_tool(self):
        ai = FakeAI()
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_test_not_real_abcdefgh"}):
            output = []
            self.assertTrue(handle_groq_command("/groq-mode on", ai, emit=output.append))
        self.assertTrue(state(ai).active)
        self.assertFalse(hasattr(ai, "tool_permission"))
        self.assertTrue(handle_groq_command("/groq-mode off", ai, emit=output.append))
        self.assertFalse(state(ai).active)
        self.assertFalse(handle_groq_command("aktifkan groq", ai))

    def test_cloud_consent_history_is_ephemeral_and_only_typed(self):
        ai = FakeAI()
        state(ai).active = True
        for i in range(3):
            answer, backend = process_typed_turn(ai, "Halo " + str(i),
                                                  cloud=fake_cloud, now=100+i)
            self.assertEqual((answer, backend), ("Jawaban Groq.", "groq"))
        self.assertEqual(len(state(ai).history), 4)
        self.assertFalse(hasattr(ai, "history"))
        self.assertEqual(ai.local.calls, [])
        self.assertEqual(state(ai).history[-2]["content"], "Halo 2")
        stop(ai)
        self.assertEqual(state(ai).history, [])

    def test_sensitive_content_never_sent_to_cloud(self):
        for bad in ("gsk_abcdef123456", "password=abc", "lihat screenshot",
                    "Buka file rahasia", "Alamat rumah saya", "C:\\Users\\name",
                    "saya@example.com", "Nomor rekening 1234567890"):
            self.assertFalse(cloud_text_allowed(bad), bad)
            ai = FakeAI()
            state(ai).active = True
            def no_cloud(messages):
                self.fail("Sensitive prompt went to Groq")
            answer, backend = process_typed_turn(ai, bad, cloud=no_cloud, now=100)
            self.assertEqual(backend, "qwen-local-privacy")
            self.assertEqual(answer, "Jawaban Qwen lokal.")
            self.assertEqual(state(ai).history, [])

    def test_rate_limit_fallback_and_cooldown_no_spam(self):
        ai = FakeAI()
        state(ai).active = True
        calls = []
        def blocked(messages):
            calls.append(messages)
            raise GroqPreviewError("rate_limited", http_status=429)
        answer, backend = process_typed_turn(ai, "Halo", cloud=blocked, now=100)
        self.assertEqual(backend, "qwen-local-rate_limited")
        self.assertEqual(len(calls), 1)
        self.assertEqual(state(ai).cooldown_until, 160)
        self.assertEqual(state(ai).history, [])
        answer, backend = process_typed_turn(ai, "Halo lagi", cloud=blocked, now=105)
        self.assertEqual(backend, "qwen-local-cooldown")
        self.assertEqual(len(calls), 1)

    def test_local_memory_is_never_pulled_into_cloud_messages(self):
        ai = FakeAI()
        ai.history = [{"role": "user", "content": "DONOTUPLOAD-PRIVATE"}]
        ai.memory = object()
        state(ai).active = True
        observed = []
        def provider(messages):
            observed.extend(messages)
            return {"answer": "OK", "total_tokens": 12}
        process_typed_turn(ai, "Halo", cloud=provider, now=100)
        self.assertNotIn("DONOTUPLOAD-PRIVATE", str(observed))
        self.assertEqual(len(ai.history), 1)

    def test_cannot_enable_local_dual_mode_while_groq_active(self):
        from satou.core.dual_model_chat_runtime_h39 import choose_mode
        ai = FakeAI()
        ai.settings.dual_model_chat_enabled = True
        state(ai).active = True
        with self.assertRaises(ValueError):
            choose_mode(ai, "assistant")

    def test_network_error_fallback_without_cloud_memory_upload(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(ai, "Hai", cloud=fake_cloud, now=100)
        self.assertEqual(len(state(ai).history), 2)
        def broken(messages):
            raise GroqPreviewError("network_unavailable")
        answer, backend = process_typed_turn(ai, "Kabar?", cloud=broken, now=200)
        self.assertEqual(backend, "qwen-local-network_unavailable")
        self.assertEqual(state(ai).history, [])
        self.assertEqual(ai.local.calls[-1][0], "qwen3.5:4b-q4_K_M")
        self.assertEqual(len(ai.local.calls[-1][1]), 2)

    def test_local_endpoint_must_remain_loopback(self):
        ai = FakeAI()
        state(ai).active = True
        ai.local.base_url = "http://example.com:11434"
        with self.assertRaises(ValueError):
            process_typed_turn(ai, "Buka file saya", cloud=fake_cloud, now=100)

    def test_provider_single_fixed_endpoint_and_no_tools(self):
        sent = []
        def transport(req, timeout):
            sent.append(req)
            return ProviderResponse()
        result = groq_chat(
            [{"role":"system","content":"Tes karakter umum"},
             {"role":"user","content":"Halo"}],
            key="gsk_test_not_real_abcdefgh", transport=transport)
        self.assertEqual(result["total_tokens"], 40)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].get_header("User-agent"), USER_AGENT)
        payload = json.loads(sent[0].data)
        self.assertEqual(payload["model"], "openai/gpt-oss-20b")
        self.assertNotIn("tools", payload)
        self.assertEqual(len(payload["messages"]), 2)

    def test_provider_403_does_not_echo_headers(self):
        def transport(req, timeout):
            raise HTTPError(req.full_url, 403, "SENSITIVE-KEY",
                            {}, io.BytesIO(b"private"))
        with self.assertRaises(GroqPreviewError) as ctx:
            groq_chat(
                [{"role":"system","content":"Tes"},
                 {"role":"user","content":"Halo"}],
                key="gsk_test_not_real_abcdefgh", transport=transport)
        self.assertEqual(ctx.exception.category, "model_or_account_forbidden")
        self.assertNotIn("SENSITIVE", str(ctx.exception))

    def test_cli_routes_after_local_screen_guard_and_before_legacy(self):
        from satou.cli import main, handle_command
        text = inspect.getsource(main)
        self.assertLess(text.index("maybe_handle_local_screen_intent(text, ai)"),
                        text.index("process_typed_turn(ai, text)"))
        self.assertLess(text.index("process_typed_turn(ai, text)"),
                        text.index("answer, backend = ai.reply(text)"))
        cmd = inspect.getsource(handle_command)
        self.assertIn("handle_groq_command(command, ai)", cmd)

    def test_existing_character_identity_unchanged(self):
        for name in ("satou", "capri"):
            ai = FakeAI(character=name)
            state(ai).active = True
            process_typed_turn(ai, "Halo", cloud=fake_cloud)
            self.assertEqual(ai.settings.character_id, name)


if __name__ == "__main__":
    unittest.main()
