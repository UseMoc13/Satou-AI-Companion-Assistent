"""E5b isolated, offline tests for explicit guided fallback with no retry."""
from __future__ import annotations

import io
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.guided_fallback import GuidedLocalFallback
from satou.core.model_policy import StickyModelRouter, ModelPolicyError
from satou.core.multimodel_handoff import (
    benchmark_registry, ModelHandoffTracker, E5_CHAT_MODEL, E5_FAST_MODEL,
)
from satou.core.task_context import TaskContextManager
from satou.providers.ollama import ProviderError
from satou.cli import handle_command


def fake_assistant():
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        conversation_log=False, companion_memory=False,
        memory_response_mode="model", profile=False,
        fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
        num_ctx=4096, max_tokens=384, voice_max_tokens=384,
        keep_alive="30m",
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lengkap."
    ai.local.chat_stream.side_effect = lambda *a, **k: iter(
        ["Jawaban ", "lengkap."]
    )
    ai.local.last_done_reason = None
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._task_context = TaskContextManager()
    ai._thermal_guard = None
    ai._model_router = StickyModelRouter(benchmark_registry())
    ai._e5_handoff = ModelHandoffTracker()
    ai._e5_fallback = GuidedLocalFallback()
    return ai


def cli(ai, command):
    with redirect_stdout(io.StringIO()) as out:
        assert handle_command(command, ai) is True
    return out.getvalue()


class FailureTrackerTests(unittest.TestCase):
    def test_empty_status_is_safe_and_does_not_make_a_request(self):
        advisor = GuidedLocalFallback()
        output = "\n".join(advisor.status_lines())
        self.assertIn("Belum ada kegagalan", output)
        self.assertNotIn("!cloud", output)

    def test_chat_provider_failure_advises_manual_fast_with_caution(self):
        advisor = GuidedLocalFallback()
        advisor.record_failure(model=E5_CHAT_MODEL, category="provider_error", task_id=1)
        output = "\n".join(advisor.status_lines(task_id=1))
        self.assertIn("!fast", output)
        self.assertIn("kurang akurat", output)
        self.assertIn("Tidak ada retry otomatis", output)
        self.assertNotIn("!cloud", output)

    def test_fast_provider_failure_advises_explicit_local_chat(self):
        advisor = GuidedLocalFallback()
        advisor.record_failure(model=E5_FAST_MODEL, category="provider_error", task_id=None)
        self.assertIn("!local", "\n".join(advisor.status_lines()))

    def test_truncation_does_not_recommend_switching_provider(self):
        advisor = GuidedLocalFallback()
        advisor.record_failure(model=E5_CHAT_MODEL, category="generation_limit", task_id=None)
        output = "\n".join(advisor.status_lines())
        self.assertIn("batas token", output)
        self.assertNotIn("awalan !fast", output)
        self.assertNotIn("awalan !local", output)

    def test_invalid_model_kind_and_task_are_rejected_no_state_change(self):
        advisor = GuidedLocalFallback()
        for kwargs in (
            {"model":"unknown", "category":"provider_error", "task_id":None},
            {"model":E5_CHAT_MODEL, "category":"raw user prompt", "task_id":None},
            {"model":E5_CHAT_MODEL, "category":"provider_error", "task_id":True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ModelPolicyError):
                advisor.record_failure(**kwargs)
        self.assertEqual(advisor._failures, {})

    def test_task_isolation_clear_reset_and_bounded_storage(self):
        advisor = GuidedLocalFallback()
        advisor.record_failure(model=E5_FAST_MODEL, category="provider_error", task_id=1)
        advisor.record_failure(model=E5_CHAT_MODEL, category="generation_limit", task_id=2)
        self.assertIn("Belum ada", "\n".join(advisor.status_lines()))
        advisor.clear_success(task_id=1)
        self.assertNotIn(1, advisor._failures)
        self.assertIn(2, advisor._failures)
        advisor.forget_task(2)
        self.assertEqual(advisor._failures, {})
        for i in range(1,30):
            advisor.record_failure(model=E5_CHAT_MODEL, category="provider_error", task_id=i)
        self.assertLessEqual(len(advisor._failures), 6)
        advisor.reset()
        self.assertEqual(advisor._failures, {})


class AssistantFailureIntegrationTests(unittest.TestCase):
    def test_provider_failure_recorded_without_automatic_second_request(self):
        ai = fake_assistant()
        ai.local.chat.side_effect = ProviderError("private prompt 1234")
        with self.assertRaises(ProviderError):
            ai.reply("!local Kerjakan contoh normalisasi tabel inventori.")
        ai.local.chat.assert_called_once()
        ai.cloud.chat.assert_not_called()
        self.assertEqual(ai.history, [])
        self.assertEqual(ai._e5_handoff._last_model, {})
        status = cli(ai, "/e5-fallback-status")
        self.assertIn(E5_CHAT_MODEL, status)
        self.assertIn("!fast", status)
        self.assertNotIn("private prompt 1234", status)
        self.assertNotIn("normalisasi tabel", status)

    def test_failed_model_switch_keeps_prior_success_and_history(self):
        ai = fake_assistant()
        ai.reply("!local Kita ingin membahas normalisasi data.")
        ai.local.chat.side_effect = ProviderError("unavailable")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Tolong jelaskan kembali topik tadi.")
        self.assertEqual(ai._e5_handoff._last_model.get(0), E5_CHAT_MODEL)
        self.assertEqual(len(ai.history), 2)
        self.assertEqual(ai._e5_fallback._failures[0].model, E5_FAST_MODEL)

    def test_next_success_clears_only_current_scope_failure(self):
        ai = fake_assistant()
        cli(ai, "/task-start CRM")
        ai.local.chat.side_effect = ProviderError("no model")
        with self.assertRaises(ProviderError):
            ai.reply("!local Buatkan penjelasan normalisasi database.")
        self.assertIn(1, ai._e5_fallback._failures)
        cli(ai, "/task-pause")
        ai.local.chat.side_effect = ProviderError("no model")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Tolong buatkan satu ide humor.")
        self.assertIn(0, ai._e5_fallback._failures)
        cli(ai, "/task-switch 1")
        ai.local.chat.side_effect = None
        ai.reply("!local Jelaskan 3NF database dalam dua kalimat.")
        self.assertNotIn(1, ai._e5_fallback._failures)
        self.assertIn(0, ai._e5_fallback._failures)

    def test_stream_error_does_not_save_partial_or_retry(self):
        ai = fake_assistant()
        def broken(*args, **kwargs):
            yield "Potongan yang terlihat"
            raise ProviderError("partial error")
        ai.local.chat_stream.side_effect = broken
        emitted = []
        with self.assertRaises(ProviderError):
            for token in ai.reply_stream("!local Jelaskan kunci asing database.", threading.Event()):
                emitted.append(token)
        self.assertEqual(emitted, ["Potongan yang terlihat"])
        ai.local.chat_stream.assert_called_once()
        ai.cloud.chat.assert_not_called()
        self.assertEqual(ai.history, [])
        self.assertEqual(ai._e5_handoff._last_model, {})
        self.assertEqual(ai._e5_fallback._failures[0].category, "provider_error")

    def test_length_failure_is_identified_before_failed_first_turn_recovery(self):
        ai = fake_assistant()
        cli(ai, "/task-start Coding")
        ai.local.last_done_reason = "length"
        ai.local.chat.side_effect = ProviderError("token limit")
        with self.assertRaises(ProviderError):
            ai.reply("!local Tugas saya adalah menjelaskan normalisasi database.")
        self.assertEqual(ai._e5_fallback._failures[1].category, "generation_limit")
        self.assertEqual(ai._e5_handoff._last_model, {})
        self.assertEqual(ai.history, [])
        self.assertIn("normalisasi database", ai._task_context.active_brief())

    def test_cancel_stream_does_not_start_failure_or_recovery(self):
        ai = fake_assistant()
        cancel = threading.Event()
        def cancel_after_first(*args, **kwargs):
            yield "Pertama"
            cancel.set()
            yield "Kedua"
        ai.local.chat_stream.side_effect = cancel_after_first
        self.assertEqual(list(ai.reply_stream("!local Jelaskan indeks SQL.", cancel)), ["Pertama"])
        self.assertEqual(ai._e5_fallback._failures, {})
        self.assertEqual(ai.history, [])

    def test_cli_is_read_only_and_reset_forgets_failures(self):
        ai = fake_assistant()
        ai.local.chat.side_effect = ProviderError("oops")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Tolong buatkan pantun.")
        before = dict(ai._e5_fallback._failures)
        self.assertIn("provider_error", cli(ai, "/e5-fallback-status"))
        self.assertEqual(before, ai._e5_fallback._failures)
        ai.local.chat.assert_called_once()
        cli(ai, "/reset")
        self.assertEqual(ai._e5_fallback._failures, {})
        self.assertIn("Belum ada", cli(ai, "/e5-fallback-status"))

    def test_closing_task_drops_failure_without_affecting_general(self):
        ai = fake_assistant()
        ai.local.chat.side_effect = ProviderError("oops")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Buat satu ide petualangan.")
        cli(ai, "/task-start Gaming")
        with self.assertRaises(ProviderError):
            ai.reply("!local Jelaskan Hollow Knight secara singkat.")
        self.assertEqual(set(ai._e5_fallback._failures), {0, 1})
        cli(ai, "/task-pause")
        cli(ai, "/task-close 1")
        self.assertEqual(set(ai._e5_fallback._failures), {0})

    def test_enabled_construction_requires_both_flags_and_does_not_call_provider(self):
        settings = SimpleNamespace(
            data_dir=Path("unused"), ollama_url="http://127.0.0.1:11434",
            timeout=120, gemini_key="", gemini_model="unused",
            resource_profile="off", model_lifetime_enabled=False,
            model_keep_alive_fast="0", model_keep_alive_chat="30s",
            fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
            sticky_router_enabled=False, task_context_enabled=False,
            thermal_guard_enabled=False, e5_multimodel_enabled=False,
            e5_failure_advisor_enabled=True,
        )
        with patch("satou.core.assistant.Ollama") as ollama, patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            self.assertIsNone(Assistant(settings)._e5_fallback)
            settings.e5_multimodel_enabled = True
            ai = Assistant(settings)
            self.assertIsNotNone(ai._e5_fallback)
            self.assertEqual(ai._e5_fallback._failures, {})
            ollama.return_value.chat.assert_not_called()



class RealStreamFailureContractTests(unittest.TestCase):
    def test_real_stream_error_type_is_caught_by_e5b_advisor(self):
        from satou.providers.ollama_stream import StreamProviderError

        ai = fake_assistant()

        def failed(*args, **kwargs):
            yield "Sebagian"
            raise StreamProviderError("stream terhenti")

        ai.local.chat_stream.side_effect = failed
        with self.assertRaises(ProviderError):
            list(ai.reply_stream("!local Jelaskan normalisasi database."))
        self.assertEqual(ai.history, [])
        self.assertEqual(ai._e5_fallback._failures[0].category, "provider_error")
        ai.local.chat_stream.assert_called_once()
        ai.cloud.chat.assert_not_called()

    def test_real_stream_truncation_reports_length_and_clears_stale_stats(self):
        import json
        from satou.providers.ollama import Ollama
        from satou.providers.ollama_stream import StreamProviderError

        class FakeHTTPResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def __iter__(self):
                return iter([json.dumps({
                    "done": True,
                    "done_reason": "length",
                    "message": {"content": "partial"},
                }).encode("utf-8") + b"\\n"])

        client = Ollama("http://127.0.0.1:11434")
        client.last_stats = {"total_duration": 9000000}
        client.last_done_reason = "stop"
        with patch("satou.providers.ollama_stream.urlopen", return_value=FakeHTTPResponse()):
            with self.assertRaises(StreamProviderError):
                list(client.chat_stream("llama3.2:3b", [{
                    "role": "user", "content": "tes"
                }]))
        self.assertEqual(client.last_done_reason, "length")
        self.assertEqual(client.last_stats, {})

    def test_stream_length_error_is_recorded_as_generation_limit(self):
        from satou.providers.ollama_stream import StreamProviderError

        ai = fake_assistant()
        def limited(*args, **kwargs):
            ai.local.last_done_reason = "length"
            raise StreamProviderError("length")
            yield "unreachable"

        ai.local.chat_stream.side_effect = limited
        with self.assertRaises(ProviderError):
            list(ai.reply_stream("!local Jelaskan 3NF."))
        self.assertEqual(ai._e5_fallback._failures[0].category, "generation_limit")
        self.assertEqual(ai.history, [])



if __name__ == "__main__":
    unittest.main()
