"""E5e-b single-primary local LLM, no unrequested model churn.

Fully offline tests: no real Ollama, models, GPU, microphone, Piper,
cloud, web or persistent user data. All model calls are mocked.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from types import SimpleNamespace
import sys
import threading
import unittest
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.core.assistant import Assistant
from satou.core.model_policy import ModelPolicyError, ModelRegistry, StickyModelRouter
from satou.core.multimodel_handoff import (
    E5_CHAT_MODEL, E5_FAST_MODEL, ModelHandoffTracker, benchmark_registry,
)
from satou.core.resource_profiles import ResourceProfileManager
from satou.core.task_context import TaskContextManager
from satou.providers.ollama import ProviderError
from satou.voice.engine import VoiceEngine


def settings(*, primary=True, e5=False, chat=E5_CHAT_MODEL,
             fast=E5_FAST_MODEL, resource="interactive"):
    return SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="", gemini_model="none",
        conversation_log=False, companion_memory=False,
        memory_response_mode="model", profile=False,
        fast_model=fast, chat_model=chat,
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", resource_profile=resource,
        single_primary_enabled=primary, e5_multimodel_enabled=e5,
        model_lifetime_enabled=False, sticky_router_enabled=False,
        e5_failure_advisor_enabled=False, e5_local_timing_enabled=False,
        task_context_enabled=False, thermal_guard_enabled=False,
        nro_latency_mode="off", nro_event_mode="off",
        ollama_url="http://127.0.0.1:11434", timeout=120,
        data_dir=Path("unused"),
        warmup_voice=True, stt_model="base", stt_device="cpu",
        stt_compute="int8", tts_backend="piper", piper_model="fake.onnx",
    )


def fake_assistant(*, primary=True, e5=False, resource="interactive"):
    ai = Assistant.__new__(Assistant)
    ai.settings = settings(primary=primary, e5=e5, resource=resource)
    registry = benchmark_registry() if e5 else ModelRegistry(
        fast_model=ai.settings.fast_model,
        chat_model=ai.settings.chat_model,
    )
    ai._model_router = StickyModelRouter(
        registry, primary_chat_only=primary
    ) if primary or e5 else None
    ai._e5_handoff = ModelHandoffTracker() if e5 else None
    ai._e5_fallback = None
    ai._e5_latency = None
    ai._thermal_guard = None
    ai._model_lifetime = None
    ai._resource_profile = ResourceProfileManager(resource)
    ai._task_context = None
    ai._nro = None
    ai.history = []
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban selesai."
    ai.local.chat_stream.side_effect = lambda *a, **k: iter(
        ["Jawaban ", "selesai."]
    )
    ai.local.last_stats = {}
    ai.local.last_done_reason = "stop"
    ai.local.preload.return_value = {"load_duration": 0}
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.clear_answer_candidates = Mock()
    ai._prepare_research_turn = Mock(return_value=None)
    ai._memory_context = Mock(return_value="")
    ai._knowledge_context = Mock(return_value="")
    ai._maybe_capture_fact = Mock()
    ai._capture_answer_candidates = Mock()
    return ai


def cli(ai, cmd):
    with redirect_stdout(io.StringIO()) as buf:
        result = handle_command(cmd, ai)
    assert result is True
    return buf.getvalue()


class PrimaryRouterTests(unittest.TestCase):
    def test_disabled_preserves_original_auto_fast_allowlist(self):
        router = StickyModelRouter(benchmark_registry())
        self.assertEqual(router.decide(text="Buat satu pantun lucu").backend, "fast")
        self.assertEqual(router.decide(text="Buat kode Python").backend, "chat")

    def test_optin_routes_every_implicit_turn_to_chat(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        for raw in (
            "Buat satu pantun lucu", "beri aku semangat singkat",
            "Buat kode Python", "Buat satu pantun lucu!",
        ):
            with self.subTest(raw=raw):
                choice = router.decide(text=raw)
                self.assertEqual((choice.model, choice.backend),
                                 (E5_CHAT_MODEL, "chat"))
                self.assertEqual(choice.reason, "single_primary_chat")
        self.assertEqual(
            router.decide(text="Buat satu pantun lucu", task_id=5).backend,
            "chat",
        )

    def test_manual_pin_fast_still_works_and_unpin_returns_primary(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        router.pin("fast", 17)
        decision = router.decide(text="Jelaskan foreign key", task_id=17)
        self.assertEqual((decision.backend, decision.model),
                         ("fast", E5_FAST_MODEL))
        self.assertEqual(decision.reason, "manual_pin")
        router.unpin(17)
        decision = router.decide(text="Jelaskan foreign key", task_id=17)
        self.assertEqual(decision.backend, "chat")
        self.assertEqual(decision.reason, "single_primary_chat")

    def test_explicit_user_model_override_remains_one_turn(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        fast = router.decide(
            text="Buat satu pantun", backend="fast", explicit=True,
        )
        self.assertEqual((fast.model, fast.reason),
                         (E5_FAST_MODEL, "explicit_user_override"))
        router.commit_success(fast)
        self.assertEqual(router._sticky, {})
        self.assertEqual(router.decide(text="Lanjutkan").model, E5_CHAT_MODEL)

    def test_no_cloud_from_any_implicit_request(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        for text in ("cari internet", "tolong debug program",
                     "apa password saya", "buat satu pantun lucu"):
            self.assertEqual(router.decide(text=text).backend, "chat")

    def test_success_records_single_primary_without_hidden_fast(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        router.commit_success(router.decide(text="Buat satu pantun lucu"))
        self.assertEqual(router._sticky.get(0), "chat")
        self.assertEqual(router.decide(text="Buat satu pantun lucu").backend,
                         "chat")

    def test_invalid_flag_rejected_without_network(self):
        for v in ("true", 1, None):
            with self.subTest(v=v), self.assertRaises(ModelPolicyError):
                StickyModelRouter(benchmark_registry(), primary_chat_only=v)

    def test_status_explains_primary_and_overrides(self):
        router = StickyModelRouter(
            benchmark_registry(), primary_chat_only=True
        )
        status = "\n".join(router.status_lines())
        self.assertIn("single-primary: ON", status)
        self.assertIn(E5_CHAT_MODEL, status)
        self.assertIn("Manual pin fast", status)


class AssistantIntegrationTests(unittest.TestCase):
    def test_implicit_chat_and_manual_fast_select_expected_ollama_model(self):
        ai = fake_assistant()
        answer, backend = ai.reply("Jelaskan primary key")
        self.assertEqual((answer, backend), ("Jawaban selesai.", "chat"))
        self.assertEqual(ai.local.chat.call_args.args[0], E5_CHAT_MODEL)
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        ai.reply("!fast Buat satu pantun")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_FAST_MODEL)
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "0")
        ai.reply("Buat satu pantun lucu")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_CHAT_MODEL)
        self.assertEqual(ai.local.chat.call_count, 3)
        ai.cloud.chat.assert_not_called()
        self.assertEqual(len(ai.history), 6)

    def test_streaming_voice_also_uses_primary_after_fast(self):
        ai = fake_assistant()
        answer = "".join(ai.reply_stream("Buat satu pantun lucu"))
        self.assertEqual(answer, "Jawaban selesai.")
        self.assertEqual(ai.local.chat_stream.call_args.args[0], E5_CHAT_MODEL)
        self.assertEqual(
            ai.local.chat_stream.call_args.kwargs["keep_alive"], "120s",
        )
        answer = "".join(ai.reply_stream("!fast Berikan ide"))
        self.assertEqual(answer, "Jawaban selesai.")
        self.assertEqual(ai.local.chat_stream.call_args.args[0], E5_FAST_MODEL)
        self.assertEqual(len(ai.history), 4)
        ai.cloud.chat.assert_not_called()

    def test_failed_fast_turn_does_not_change_primary_or_commit(self):
        ai = fake_assistant()
        ai.local.chat.side_effect = ProviderError("mock error")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Berikan ide")
        self.assertEqual(ai.history, [])
        self.assertEqual(ai._model_router._sticky, {})
        ai.local.chat.side_effect = None
        ai.local.chat.return_value = "Selesai"
        ai.reply("Buat satu pantun lucu")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_CHAT_MODEL)
        self.assertEqual(ai.local.chat.call_count, 2)

    def test_explicit_cloud_still_blocked_when_permission_off(self):
        ai = fake_assistant()
        with self.assertRaises(ValueError):
            ai.reply("!cloud Jelaskan tipe data")
        ai.cloud.chat.assert_not_called()
        ai.local.chat.assert_not_called()
        self.assertEqual(ai.history, [])

    def test_cli_diagnostic_and_manual_pin_without_provider_call(self):
        ai = fake_assistant()
        status = cli(ai, "/model-status")
        self.assertIn("single-primary: ON", status)
        preview = cli(ai, "/model-preview Buat satu pantun lucu")
        self.assertIn("single_primary_chat", preview)
        self.assertIn(E5_CHAT_MODEL, preview)
        self.assertIn("dipilih", cli(ai, "/model-pin fast"))
        ai.local.chat.assert_not_called()
        ai.reply("Beri contoh struktur data")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_FAST_MODEL)
        cli(ai, "/model-unpin")
        ai.reply("Buat satu pantun lucu")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_CHAT_MODEL)

    def test_cancelled_stream_has_no_model_request_or_history(self):
        ai = fake_assistant()
        cancel = threading.Event()
        cancel.set()
        result = list(ai.reply_stream("Jelaskan tabel", cancel=cancel))
        self.assertEqual(result, [])
        ai.local.chat_stream.assert_not_called()
        self.assertEqual(ai.history, [])


class VoiceWarmupTests(unittest.TestCase):
    def test_off_uses_legacy_warmup_target_and_ttl(self):
        ai = fake_assistant(primary=False, e5=True)
        self.assertEqual(ai.preferred_voice_warmup_model(), E5_CHAT_MODEL)
        self.assertEqual(ai.preferred_voice_warmup_keep_alive(), "30m")
        # Explicitly mismatched legacy setting remains legacy when OFF.
        ai.settings.chat_model = "qwen3.5:2b"
        self.assertEqual(ai.preferred_voice_warmup_model(), "qwen3.5:2b")

    def test_primary_voice_warmup_matches_chat_ttl(self):
        ai = fake_assistant(primary=True, e5=True)
        self.assertEqual(ai.preferred_voice_warmup_model(), E5_CHAT_MODEL)
        self.assertEqual(ai.preferred_voice_warmup_keep_alive(), "120s")
        ai._resource_profile.select("low-memory")
        self.assertEqual(ai.preferred_voice_warmup_keep_alive(), "30s")

    def test_voice_engine_calls_one_matching_preload_no_second_llm(self):
        ai = fake_assistant(primary=True, e5=True)
        engine = VoiceEngine(ai)
        whisper = SimpleNamespace(WhisperModel=Mock(return_value=object()))
        with patch.dict(sys.modules, {"faster_whisper": whisper}), patch(
            "satou.voice.tts.tts_backend", return_value="piper"
        ), patch("satou.voice.tts.warmup_piper", return_value=0.1), redirect_stdout(io.StringIO()):
            engine.warmup()
        ai.local.preload.assert_called_once_with(
            E5_CHAT_MODEL, keep_alive="120s", num_ctx=4096
        )
        ai.local.chat.assert_not_called()

    def test_e5a_primary_model_mismatch_fails_before_clients_or_sqlite(self):
        mismatch = settings(primary=True, e5=True, chat="qwen3.5:2b")
        with patch("satou.core.assistant.Ollama") as ollama, patch(
            "satou.core.assistant.Gemini"
        ) as gemini, patch(
            "satou.core.assistant.MemoryStore"
        ) as store:
            with self.assertRaisesRegex(ModelPolicyError,
                                        "SATOU_MODEL_CHAT"):
                Assistant(mismatch)
        ollama.assert_not_called()
        gemini.assert_not_called()
        store.assert_not_called()

    def test_e5a_primary_matching_constructs_but_does_not_preload(self):
        good = settings(primary=True, e5=True, chat=E5_CHAT_MODEL)
        with patch("satou.core.assistant.Ollama") as ollama, patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            ai = Assistant(good)
        self.assertTrue(ai._model_router.primary_chat_only)
        self.assertEqual(ai._model_router.registry.get("chat").name,
                         E5_CHAT_MODEL)
        ollama.return_value.preload.assert_not_called()

    def test_primary_without_e5a_uses_configured_chat_and_manual_fast(self):
        custom = settings(primary=True, e5=False, chat="qwen3.5:2b",
                          fast="qwen3.5:0.8b")
        with patch("satou.core.assistant.Ollama"), patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            ai = Assistant(custom)
        self.assertEqual(ai._model_router.registry.get("chat").name,
                         "qwen3.5:2b")
        self.assertEqual(ai.preferred_voice_warmup_model(), "qwen3.5:2b")
        self.assertEqual(ai._model_router.decide(text="pantun").backend, "chat")
        fast = ai._model_router.decide(
            text="ide", backend="fast", explicit=True
        )
        self.assertEqual(fast.model, "qwen3.5:0.8b")

    def test_legacy_no_primary_keeps_router_off_and_warmup(self):
        old = settings(primary=False, e5=False, chat="qwen3.5:2b")
        with patch("satou.core.assistant.Ollama"), patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            ai = Assistant(old)
        self.assertIsNone(ai._model_router)
        self.assertEqual(ai.preferred_voice_warmup_model(), "qwen3.5:2b")
        self.assertEqual(ai.preferred_voice_warmup_keep_alive(), "30m")


if __name__ == "__main__":
    unittest.main()
