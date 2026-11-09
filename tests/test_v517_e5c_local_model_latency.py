"""E5c offline tests for local Ollama duration metadata and trust boundaries."""
from __future__ import annotations

import io
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.core.assistant import Assistant
from satou.core.guided_fallback import GuidedLocalFallback
from satou.core.local_model_latency import (
    MAX_RECENT_SAMPLES, LocalModelLatency,
)
from satou.core.model_policy import ModelPolicyError, StickyModelRouter
from satou.core.multimodel_handoff import (
    E5_FAST_MODEL, E5_CHAT_MODEL, ModelHandoffTracker, benchmark_registry,
)
from satou.core.task_context import TaskContextManager
from satou.providers.ollama import ProviderError
from satou.providers.ollama_stream import StreamProviderError


def stats(*, load_s=2.0, prompt_s=0.5, generate_s=1.5, total_s=4.0):
    return {
        "total_duration": int(total_s * 1_000_000_000),
        "load_duration": int(load_s * 1_000_000_000),
        "prompt_eval_duration": int(prompt_s * 1_000_000_000),
        "eval_duration": int(generate_s * 1_000_000_000),
        "prompt_eval_count": 40,
        "eval_count": 32,
    }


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
    ai.local.chat.return_value = "Jawaban valid."
    ai.local.chat_stream.side_effect = lambda *a, **k: iter(
        ["Jawaban ", "stream valid."]
    )
    ai.local.last_stats = stats()
    ai.local.last_done_reason = "stop"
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
    ai._e5_latency = LocalModelLatency()
    return ai


def cli(ai, command):
    with redirect_stdout(io.StringIO()) as output:
        result = handle_command(command, ai)
    assert result is True
    return output.getvalue()


class LatencyCollectorTests(unittest.TestCase):
    def test_empty_status_offline_contains_no_fabricated_measurement(self):
        ledger = LocalModelLatency()
        msg = "\n".join(ledger.status_lines())
        self.assertIn("timed=0", msg)
        self.assertIn("BUKAN waktu total STT/TTS", msg)
        self.assertEqual(ledger._switches, 0)

    def test_single_valid_ollama_metric_set_is_formatted(self):
        ledger = LocalModelLatency()
        ledger.record_completed(model=E5_CHAT_MODEL, stats=stats(
            load_s=8.24, prompt_s=1.12, generate_s=2.87, total_s=12.33
        ))
        text = "\n".join(ledger.status_lines())
        self.assertIn("median load=8.24s", text)
        self.assertIn("prompt=1.12s", text)
        self.assertIn("generate=2.87s", text)
        self.assertIn("Ollama total=12.33s", text)
        self.assertIn("completed=1, timed=1", text)

    def test_switches_track_completed_global_reply_order_not_task_labels(self):
        ledger = LocalModelLatency()
        ledger.record_completed(model=E5_CHAT_MODEL, stats=stats())
        ledger.record_completed(model=E5_CHAT_MODEL, stats=stats())
        ledger.record_completed(model=E5_FAST_MODEL, stats=stats())
        ledger.record_completed(model=E5_CHAT_MODEL, stats=stats())
        self.assertEqual(ledger._switches, 2)
        self.assertEqual(ledger._completed[E5_CHAT_MODEL], 3)
        self.assertEqual(ledger._completed[E5_FAST_MODEL], 1)

    def test_median_uses_bounded_last_twelve_samples_per_model(self):
        ledger = LocalModelLatency()
        for n in range(20):
            ledger.record_completed(
                model=E5_CHAT_MODEL,
                stats=stats(load_s=n, prompt_s=1, generate_s=1, total_s=30),
            )
        self.assertEqual(len(ledger._samples[E5_CHAT_MODEL]), MAX_RECENT_SAMPLES)
        self.assertEqual(
            [sample.load_s for sample in ledger._samples[E5_CHAT_MODEL]],
            list(range(8, 20)),
        )
        self.assertIn("median load=13.50s", "\n".join(ledger.status_lines()))

    def test_missing_invalid_and_stale_metrics_are_never_invented(self):
        bad = (
            None, [], {}, {"load_duration": 123},
            stats(total_s=0),
            {**stats(), "load_duration": -1},
            {**stats(), "load_duration": True},
            {**stats(), "load_duration": float("nan")},
            {**stats(), "eval_duration": "private"},
            {**stats(), "total_duration": 10**30},
        )
        ledger = LocalModelLatency()
        for value in bad:
            ledger.record_completed(model=E5_CHAT_MODEL, stats=value)
        self.assertEqual(len(ledger._samples[E5_CHAT_MODEL]), 0)
        self.assertEqual(ledger._completed[E5_CHAT_MODEL], len(bad))
        self.assertIn("timed=0", "\n".join(ledger.status_lines()))

    def test_invalid_model_and_unexpected_model_family_rejected(self):
        ledger = LocalModelLatency()
        for model in ("!cloud", "qwen3.5:2b", "", None, False):
            with self.subTest(model=model), self.assertRaises(ModelPolicyError):
                ledger.record_completed(model=model, stats=stats())
        self.assertEqual(ledger._last_model, None)

    def test_reset_wipes_samples_counters_and_last_model(self):
        ledger = LocalModelLatency()
        ledger.record_completed(model=E5_CHAT_MODEL, stats=stats())
        ledger.record_completed(model=E5_FAST_MODEL, stats=stats())
        ledger.reset()
        self.assertEqual(ledger._switches, 0)
        self.assertIsNone(ledger._last_model)
        self.assertEqual(sum(ledger._completed.values()), 0)
        self.assertTrue(all(not v for v in ledger._samples.values()))


class LatencyIntegrationTests(unittest.TestCase):
    def test_real_constructor_needs_e5a_and_e5c_flags(self):
        settings = SimpleNamespace(
            data_dir=Path("unused"), ollama_url="http://127.0.0.1:11434",
            timeout=120, gemini_key="", gemini_model="unused",
            resource_profile="off", model_lifetime_enabled=False,
            model_keep_alive_fast="0", model_keep_alive_chat="30s",
            fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
            sticky_router_enabled=False, task_context_enabled=False,
            thermal_guard_enabled=False, e5_multimodel_enabled=False,
            e5_local_timing_enabled=True,
        )
        with patch("satou.core.assistant.Ollama") as ollama, patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            self.assertIsNone(Assistant(settings)._e5_latency)
            settings.e5_multimodel_enabled = True
            self.assertIsNotNone(Assistant(settings)._e5_latency)
            ollama.return_value.chat.assert_not_called()

    def test_two_local_completions_commit_twice_and_count_switch(self):
        ai = fake_assistant()
        ai.reply("!local Kita membahas Hollow Knight.")
        ai.local.last_stats = stats(
            load_s=5.78, prompt_s=0.66, generate_s=0.94, total_s=7.38
        )
        ai.reply("!fast Game apa yang kita bicarakan?")
        self.assertEqual(ai._e5_latency._switches, 1)
        self.assertEqual(len(ai._e5_latency._samples[E5_CHAT_MODEL]), 1)
        self.assertEqual(len(ai._e5_latency._samples[E5_FAST_MODEL]), 1)
        self.assertEqual(len(ai.history), 4)
        self.assertIn("median load=5.78s", cli(ai, "/e5-timing-status"))

    def test_stream_completion_collects_only_once_with_provider_stats(self):
        ai = fake_assistant()
        self.assertTrue(list(ai.reply_stream("!fast Buat satu pantun.")))
        self.assertEqual(ai._e5_latency._completed[E5_FAST_MODEL], 1)
        self.assertEqual(len(ai._e5_latency._samples[E5_FAST_MODEL]), 1)

    def test_cancelled_stream_does_not_count_a_completion(self):
        ai = fake_assistant()
        cancel = threading.Event()
        def cancelled(*args, **kwargs):
            yield "sebagian"
            cancel.set()
            yield "tidak boleh"
        ai.local.chat_stream.side_effect = cancelled
        self.assertEqual(
            list(ai.reply_stream("!fast Satu pantun saja.", cancel)),
            ["sebagian"],
        )
        self.assertEqual(sum(ai._e5_latency._completed.values()), 0)
        self.assertEqual(len(ai.history), 0)

    def test_actual_stream_provider_error_cannot_reuse_old_metrics(self):
        ai = fake_assistant()
        ai.reply("!local Bahas SQL.")
        def broken(*args, **kwargs):
            yield "sebagian"
            ai.local.last_stats = {}
            raise StreamProviderError("local failure")
        ai.local.chat_stream.side_effect = broken
        with self.assertRaises(ProviderError):
            list(ai.reply_stream("!fast Jelaskan primary key."))
        self.assertEqual(ai._e5_latency._completed[E5_FAST_MODEL], 0)
        self.assertEqual(ai._e5_latency._completed[E5_CHAT_MODEL], 1)
        self.assertEqual(len(ai.history), 2)
        self.assertEqual(ai._e5_fallback._failures[0].model, E5_FAST_MODEL)

    def test_nonstream_failure_cannot_record_stale_completed_stats(self):
        ai = fake_assistant()
        ai.local.chat.side_effect = ProviderError("private failure")
        with self.assertRaises(ProviderError):
            ai.reply("!local Jelaskan foreign key.")
        self.assertEqual(sum(ai._e5_latency._completed.values()), 0)
        self.assertEqual(ai.history, [])

    def test_cloud_denial_and_deterministic_shortcuts_record_no_timing(self):
        ai = fake_assistant()
        with self.assertRaises(ValueError):
            ai.reply("!cloud Baca file privat saya.")
        self.assertEqual(sum(ai._e5_latency._completed.values()), 0)
        # Satou's deliberately narrow arithmetic parser accepts words
        # such as "tambah", not symbolic expressions like "2+2".
        answer, backend = ai.reply("2 tambah 2")
        self.assertEqual((answer, backend), ("2 + 2 = 4.", "arithmetic"))
        self.assertEqual(sum(ai._e5_latency._completed.values()), 0)
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_unrecognized_symbolic_math_is_counted_when_model_is_called(self):
        ai = fake_assistant()
        answer, backend = ai.reply("2+2")
        self.assertEqual(answer, "Jawaban valid.")
        self.assertEqual(backend, "chat")
        ai.local.chat.assert_called_once()
        self.assertEqual(ai._e5_latency._completed[E5_CHAT_MODEL], 1)
        self.assertEqual(len(ai._e5_latency._samples[E5_CHAT_MODEL]), 1)

    def test_status_read_only_no_ollama_cloud_or_private_text(self):
        ai = fake_assistant()
        ai._e5_latency.record_completed(model=E5_CHAT_MODEL, stats=stats())
        status = cli(ai, "/e5-timing-status")
        self.assertIn("Ollama total", status)
        self.assertNotIn("Hollow Knight", status)
        ai.local.chat.assert_not_called()
        ai.local.models.assert_not_called()
        ai.cloud.chat.assert_not_called()
        ai._e5_latency = None
        self.assertIn("OFF", cli(ai, "/e5-timing-status"))

    def test_task_close_does_not_reset_global_machine_gpu_observations(self):
        ai = fake_assistant()
        cli(ai, "/task-start Coding")
        ai.reply("!local Jelaskan migration Laravel.")
        self.assertEqual(ai._e5_latency._completed[E5_CHAT_MODEL], 1)
        cli(ai, "/task-pause")
        cli(ai, "/task-close 1")
        self.assertEqual(ai._e5_latency._completed[E5_CHAT_MODEL], 1)

    def test_reset_drops_all_observations_and_handoff_history(self):
        ai = fake_assistant()
        ai.reply("!local Jelaskan 3NF.")
        cli(ai, "/reset")
        self.assertEqual(sum(ai._e5_latency._completed.values()), 0)
        self.assertEqual(ai._e5_latency._switches, 0)
        self.assertEqual(ai.history, [])


if __name__ == "__main__":
    unittest.main()
