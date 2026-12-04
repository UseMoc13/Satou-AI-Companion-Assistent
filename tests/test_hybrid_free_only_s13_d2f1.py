"""S13-D2F1: opt-in free Gemini and privacy-preserving local fallback."""
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.core.cloud_policy import (
    FREE_TIER_TEXT_MODELS,
    cloud_backoff_seconds, is_transient_cloud_error, validate_cloud_request,
)
from satou.settings import Settings
from satou.providers.gemini import Gemini


class FakeApiError(Exception):
    def __init__(self, code):
        super().__init__("mock provider failed")
        self.code = code


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            enable_cloud=True, gemini_free_only=True,
            gemini_free_project_confirmed=True,
            gemini_model="gemini-3.5-flash-lite", gemini_key="test-key")

    def test_allowlist_is_explicit_and_stable(self):
        self.assertIn("gemini-3.5-flash-lite", FREE_TIER_TEXT_MODELS)
        self.assertIn("gemini-3.8-flash", FREE_TIER_TEXT_MODELS)
        self.assertNotIn("gemini-4-argon", FREE_TIER_TEXT_MODELS)
        self.assertNotIn("gemini-2.5-pro", FREE_TIER_TEXT_MODELS)
        validate_cloud_request(self.settings)

    def test_cloud_disabled_never_dispatches(self):
        with self.assertRaisesRegex(ValueError, "nonaktif"):
            validate_cloud_request(replace(self.settings, enable_cloud=False))

    def test_missing_key_never_dispatches(self):
        with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
            validate_cloud_request(replace(self.settings, gemini_key=""))

    def test_paid_mode_cannot_be_enabled(self):
        with self.assertRaisesRegex(ValueError, "berbayar"):
            validate_cloud_request(replace(self.settings, gemini_free_only=False))

    def test_unconfirmed_project_is_blocked_even_with_api_key(self):
        with self.assertRaisesRegex(ValueError, "SATOU_GEMINI_FREE_PROJECT_CONFIRMED"):
            validate_cloud_request(replace(
                self.settings, gemini_free_project_confirmed=False))

    def test_non_free_model_and_near_match_rejected(self):
        for model in ("gemini-4-argon", "gemini-3.5-flash-lite-premium",
                      "", "gemini-2.5-flash"):
            with self.subTest(model=model), self.assertRaisesRegex(ValueError, "allowlist"):
                validate_cloud_request(replace(self.settings, gemini_model=model))

    def test_gemini_provider_rejects_history_without_sdk(self):
        cloud = Gemini("mock-key", "gemini-3.5-flash-lite")
        with self.assertRaisesRegex(ValueError, "satu prompt"):
            cloud.chat([
                {"role": "system", "content": "Minimal."},
                {"role": "user", "content": "First."},
                {"role": "assistant", "content": "History."},
                {"role": "user", "content": "Second."},
            ])
        with self.assertRaisesRegex(ValueError, "satu prompt"):
            cloud.chat([{"role": "user", "content": "Only user."}])

    def test_transient_classification(self):
        for code in (429, 500, 502, 503, 504):
            self.assertTrue(is_transient_cloud_error(FakeApiError(code)))
        for code in (400, 401, 403, 404):
            self.assertFalse(is_transient_cloud_error(FakeApiError(code)))
        self.assertTrue(is_transient_cloud_error(TimeoutError()))
        self.assertTrue(is_transient_cloud_error(ConnectionError()))
        self.assertFalse(is_transient_cloud_error(ValueError("bad request")))
        self.assertEqual(cloud_backoff_seconds(FakeApiError(429)), 60.0)
        self.assertEqual(cloud_backoff_seconds(FakeApiError(503)), 30.0)


class HybridIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        settings = configure_character(Settings(
            data_dir=self.root, enable_cloud=True, gemini_free_only=True,
            gemini_free_project_confirmed=True,
            gemini_key="fake", gemini_model="gemini-3.5-flash-lite",
            companion_memory=False, companion_auto_capture=False,
            memory_suggest_enabled=False, knowledge_enabled=False,
            conversation_log=False, profile=False), "satou")
        self.ai = Assistant(settings)
        # Opt into persistent dialogue in tests to prove cloud never writes it.
        self.ai._persistent_context.configure("satou", True)
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Jawaban Gemini."
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Jawaban Qwen."
        self.ai.local.chat_stream.side_effect = (
            lambda *args, **kwargs: iter(("Jawaban ", "Qwen.")))

    def test_ordinary_chat_is_always_local(self):
        answer, backend = self.ai.reply("Ceritakan sebuah cerita singkat.")
        self.assertEqual(answer, "Jawaban Qwen.")
        self.assertEqual(backend, "chat")
        self.ai.cloud.chat.assert_not_called()

    def test_explicit_cloud_success_is_isolated_from_stored_data(self):
        self.ai.memory.remember_fact("user", "likes", "PRIVATE_HOLLOW_KNIGHT")
        self.ai._structured_store.add(
            "shared", "satou", "note", "Catatan", "PRIVATE_STRUCTURED_NOTE")
        self.ai.history = [
            {"role": "user", "content": "PRIVATE_PREVIOUS_TURN"},
            {"role": "assistant", "content": "PRIVATE_PREVIOUS_ANSWER"},
        ]
        answer, backend = self.ai.reply("!cloud Jelaskan konsep vektor.")
        self.assertEqual((answer, backend), ("Jawaban Gemini.", "cloud"))
        self.ai.local.chat.assert_not_called()
        outbound = str(self.ai.cloud.chat.call_args.args[0])
        self.assertIn("Jelaskan konsep vektor.", outbound)
        for secret in ("PRIVATE_HOLLOW_KNIGHT", "PRIVATE_STRUCTURED_NOTE",
                       "PRIVATE_PREVIOUS_TURN", "PRIVATE_PREVIOUS_ANSWER"):
            self.assertNotIn(secret, outbound)
        self.assertEqual(self.ai._persistent_context.history("satou"), [])

    def test_unmanaged_session_never_forwards_previous_turns(self):
        self.ai.settings = replace(self.ai.settings, character_id="")
        self.ai.history = [
            {"role": "user", "content": "PRIVATE_UNMANAGED_USER"},
            {"role": "assistant", "content": "PRIVATE_UNMANAGED_ASSISTANT"},
        ]
        answer, backend = self.ai.reply("!cloud Jelaskan Python.")
        self.assertEqual((answer, backend), ("Jawaban Gemini.", "cloud"))
        payload = str(self.ai.cloud.chat.call_args.args[0])
        self.assertNotIn("PRIVATE_UNMANAGED_USER", payload)
        self.assertNotIn("PRIVATE_UNMANAGED_ASSISTANT", payload)

    def test_no_legacy_auto_capture_from_cloud(self):
        self.ai.settings = replace(self.ai.settings, companion_auto_capture=True)
        self.ai.reply("!cloud Aku suka bermain Arknights.")
        self.assertEqual(self.ai.memory.list_facts("user"), [])

    def test_cloud_quota_falls_back_without_retry_and_cooldown(self):
        self.ai.cloud.chat.side_effect = FakeApiError(429)
        answer, backend = self.ai.reply("!cloud Jelaskan struktur data.")
        self.assertEqual((answer, backend), ("Jawaban Qwen.", "local-fallback"))
        self.ai.cloud.chat.assert_called_once()
        self.ai.local.chat.assert_called_once()
        self.assertEqual(self.ai._persistent_context.history("satou")[-1]["content"],
                         "Jawaban Qwen.")
        self.ai.reply("!cloud Jelaskan algoritma.")
        self.assertEqual(self.ai.cloud.chat.call_count, 1)
        self.assertEqual(self.ai.local.chat.call_count, 2)

    def test_transient_network_failure_falls_back(self):
        self.ai.cloud.chat.side_effect = ConnectionError("mock offline")
        answer, backend = self.ai.reply("!cloud Apa itu concurrency?")
        self.assertEqual((answer, backend), ("Jawaban Qwen.", "local-fallback"))

    def test_auth_error_does_not_hide_configuration_problem(self):
        self.ai.cloud.chat.side_effect = FakeApiError(401)
        with self.assertRaises(FakeApiError):
            self.ai.reply("!cloud Jelaskan struktur data.")
        self.ai.local.chat.assert_not_called()
        self.assertEqual(self.ai.history, [])

    def test_model_restriction_fails_before_network(self):
        self.ai.settings = replace(self.ai.settings, gemini_model="gemini-4-argon")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            self.ai.reply("!cloud Coba model berbayar.")
        self.ai.cloud.chat.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_cloud_disabled_fails_before_network(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=False)
        with self.assertRaisesRegex(ValueError, "nonaktif"):
            self.ai.reply("!cloud Jelaskan konsep vektor.")
        self.ai.cloud.chat.assert_not_called()

    def test_cloud_stream_success_keeps_dialogue_private(self):
        self.ai.history = [{"role": "user", "content": "PRIVATE_EARLIER"}]
        self.assertEqual("".join(self.ai.reply_stream("!cloud Jelaskan array.")),
                         "Jawaban Gemini.")
        outbound = str(self.ai.cloud.chat.call_args.args[0])
        self.assertNotIn("PRIVATE_EARLIER", outbound)
        self.ai.local.chat_stream.assert_not_called()
        self.assertEqual(self.ai._persistent_context.history("satou"), [])

    def test_cloud_stream_quota_fallback_generates_local_chunks(self):
        self.ai.cloud.chat.side_effect = FakeApiError(429)
        answer = "".join(self.ai.reply_stream("!cloud Jelaskan array."))
        self.assertEqual(answer, "Jawaban Qwen.")
        self.ai.cloud.chat.assert_called_once()
        self.ai.local.chat_stream.assert_called_once()
        self.assertEqual(self.ai._persistent_context.history("satou")[-1]["content"],
                         "Jawaban Qwen.")

    def test_cloud_stream_auth_failure_does_not_fallback(self):
        self.ai.cloud.chat.side_effect = FakeApiError(403)
        with self.assertRaises(FakeApiError):
            list(self.ai.reply_stream("!cloud Jelaskan array."))
        self.ai.local.chat_stream.assert_not_called()
        self.assertEqual(self.ai.history, [])

    def test_cancelled_before_submission_never_calls_cloud(self):
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(list(self.ai.reply_stream("!cloud Jelaskan array.", cancel=cancel)), [])
        self.ai.cloud.chat.assert_not_called()
        self.ai.local.chat_stream.assert_not_called()

    def test_cancelled_after_cloud_result_does_not_save(self):
        cancel = threading.Event()
        def respond(_):
            cancel.set()
            return "Never sent"
        self.ai.cloud.chat.side_effect = respond
        self.assertEqual(list(self.ai.reply_stream("!cloud Jelaskan array.", cancel=cancel)), [])
        self.assertEqual(self.ai.history, [])
        self.ai.local.chat_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
