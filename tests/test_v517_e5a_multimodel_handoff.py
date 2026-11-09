"""E5a benchmark pair and scoped model handoff; offline-only regression.

No real Ollama/GPU/network, cloud, application tools or personal database.
"""
from __future__ import annotations

import io
import threading
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.model_policy import ModelPolicyError, StickyModelRouter
from satou.core.multimodel_handoff import (
    E5_FAST_MODEL, E5_CHAT_MODEL, ModelHandoffTracker, benchmark_registry,
)
from satou.core.task_context import TaskContextManager
from satou.cli import handle_command
from satou.providers.ollama import ProviderError


def completed_history():
    return [
        {"role": "user", "content": "Kita bahas Hollow Knight."},
        {"role": "assistant", "content": "Kita membahas Hollow Knight."},
    ]


def fake_assistant(*, e5: bool = True):
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        conversation_log=False, companion_memory=False,
        memory_response_mode="model", profile=False,
        fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
        num_ctx=4096, max_tokens=384, voice_max_tokens=384,
        keep_alive="30m", sticky_router_enabled=False,
        e5_multimodel_enabled=e5,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban berhasil."
    ai.local.chat_stream.side_effect = lambda *a, **k: iter(
        ["Jawaban ", "stream selesai."]
    )
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._task_context = TaskContextManager()
    ai._model_router = StickyModelRouter(benchmark_registry()) if e5 else None
    ai._e5_handoff = ModelHandoffTracker() if e5 else None
    ai._thermal_guard = None
    return ai


def run_cli(ai, text):
    with redirect_stdout(io.StringIO()) as output:
        result = handle_command(text, ai)
    assert result is True
    return output.getvalue()


class E5ConstructionTests(unittest.TestCase):
    def test_constructor_opt_in_only_changes_direct_router_roles(self):
        from pathlib import Path
        settings = SimpleNamespace(
            data_dir=Path("unused"), ollama_url="http://127.0.0.1:11434",
            timeout=120, gemini_key="", gemini_model="unused",
            resource_profile="off", model_lifetime_enabled=False,
            model_keep_alive_fast="0", model_keep_alive_chat="30s",
            fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
            sticky_router_enabled=False, task_context_enabled=False,
            thermal_guard_enabled=False, e5_multimodel_enabled=True,
        )
        with patch("satou.core.assistant.Ollama"), patch(
            "satou.core.assistant.Gemini"
        ), patch("satou.core.assistant.MemoryStore"):
            ai = Assistant(settings)
            self.assertEqual(ai._model_router.registry.get("chat").name, E5_CHAT_MODEL)
            self.assertEqual(ai._model_router.registry.get("fast").name, E5_FAST_MODEL)
            self.assertIsNotNone(ai._e5_handoff)
            settings.e5_multimodel_enabled = False
            ai = Assistant(settings)
            self.assertIsNone(ai._model_router)
            self.assertIsNone(ai._e5_handoff)
            settings.sticky_router_enabled = True
            ai = Assistant(settings)
            self.assertEqual(
                ai._model_router.registry.get("chat").name, "qwen3.5:2b"
            )


class E5HandoffPolicyTests(unittest.TestCase):
    def test_pinned_benchmark_candidates_do_not_discover_or_pull_models(self):
        registry = benchmark_registry()
        self.assertEqual(registry.get("fast").name, "llama3.2:3b")
        self.assertEqual(registry.get("chat").name, "qwen3.5:4b-q4_K_M")

    def test_first_response_and_same_model_have_no_extra_handoff(self):
        tracker = ModelHandoffTracker()
        self.assertEqual(
            tracker.handoff_note(model=E5_CHAT_MODEL, task_id=None, history=[]),
            [],
        )
        tracker.commit_success(model=E5_CHAT_MODEL, task_id=None)
        self.assertEqual(
            tracker.handoff_note(
                model=E5_CHAT_MODEL, task_id=None, history=completed_history()
            ), [],
        )

    def test_switch_adds_one_static_boundary_without_mutating_history(self):
        tracker = ModelHandoffTracker()
        original = completed_history()
        tracker.commit_success(model=E5_CHAT_MODEL, task_id=1)
        notes = tracker.handoff_note(
            model=E5_FAST_MODEL, task_id=1, history=original,
        )
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["role"], "system")
        self.assertIn("bukan bukti fakta", notes[0]["content"])
        self.assertIn("bukan", notes[0]["content"])
        self.assertNotIn("Hollow Knight", notes[0]["content"])
        self.assertEqual(original, completed_history())
        self.assertEqual(
            tracker.handoff_note(
                model=E5_FAST_MODEL, task_id=None, history=original,
            ), [],
        )

    def test_reject_bad_history_and_invalid_role_without_state_changes(self):
        tracker = ModelHandoffTracker()
        for invalid in (
            [{"role": "user", "content": "unpaired"}],
            [{"role": "system", "content": "bad"}, {"role": "assistant", "content": "x"}],
            [{"role": "user", "content": ""}, {"role": "assistant", "content": "ok"}],
            [{"role": "user", "content": "ok", "tool": "permission"}, {"role": "assistant", "content": "ok"}],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ModelPolicyError):
                tracker.handoff_note(
                    model=E5_FAST_MODEL, task_id=1, history=invalid,
                )
        with self.assertRaises(ModelPolicyError):
            tracker.commit_success(model="random", task_id=1)
        with self.assertRaises(ModelPolicyError):
            tracker.handoff_note(model=E5_FAST_MODEL, task_id=True, history=[])
        self.assertEqual(tracker._last_model, {})

    def test_separate_task_scopes_and_cleanup(self):
        tracker = ModelHandoffTracker()
        tracker.commit_success(model=E5_CHAT_MODEL, task_id=1)
        tracker.commit_success(model=E5_FAST_MODEL, task_id=2)
        self.assertEqual(len(tracker.handoff_note(
            model=E5_FAST_MODEL, task_id=1, history=completed_history()
        )), 1)
        self.assertEqual(tracker.handoff_note(
            model=E5_FAST_MODEL, task_id=2, history=completed_history()
        ), [])
        tracker.forget_task(1)
        self.assertEqual(tracker.handoff_note(
            model=E5_FAST_MODEL, task_id=1, history=completed_history()
        ), [])
        self.assertIn(2, tracker._last_model)
        tracker.reset()
        self.assertEqual(tracker._last_model, {})

    def test_scopes_are_bounded_and_no_prompt_is_stored(self):
        tracker = ModelHandoffTracker()
        for ident in range(1, 20):
            tracker.commit_success(model=E5_CHAT_MODEL, task_id=ident)
        self.assertLessEqual(len(tracker._last_model), 6)
        self.assertNotIn("Hollow Knight", repr(tracker._last_model))


class E5AssistantIntegrationTests(unittest.TestCase):
    def test_real_local_roles_share_completed_history_after_switch(self):
        ai = fake_assistant()
        ai.reply("!local Aku mau bicara soal Hollow Knight.")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_CHAT_MODEL)
        self.assertEqual(len(ai.history), 2)
        ai.reply("!fast Game apa yang kita bicarakan?")
        self.assertEqual(ai.local.chat.call_args.args[0], E5_FAST_MODEL)
        messages = ai.local.chat.call_args.args[1]
        self.assertTrue(any("Hollow Knight" in m["content"] for m in messages))
        self.assertEqual(
            sum("Satou tetap satu asisten" in m["content"] for m in messages), 1
        )
        self.assertEqual(len(ai.history), 4)
        ai.cloud.chat.assert_not_called()

    def test_failed_chat_does_not_commit_model_switch(self):
        ai = fake_assistant()
        ai.reply("!local Bahas tabel CRM.")
        self.assertEqual(ai._e5_handoff._last_model[0], E5_CHAT_MODEL)
        ai.local.chat.side_effect = ProviderError("model unavailable")
        with self.assertRaises(ProviderError):
            ai.reply("!fast Tolong buat pantun.")
        self.assertEqual(ai._e5_handoff._last_model[0], E5_CHAT_MODEL)
        self.assertEqual(len(ai.history), 2)

    def test_stream_cancel_does_not_commit_or_save_partial_text(self):
        ai = fake_assistant()
        ai.reply("!local Bahas game.")
        cancellation = threading.Event()
        def interrupted(*args, **kwargs):
            yield "Sebagian"
            cancellation.set()
            yield " tidak boleh tersimpan"
        ai.local.chat_stream.side_effect = interrupted
        output = list(ai.reply_stream("!fast Jelaskan game tadi.", cancellation))
        self.assertEqual(output, ["Sebagian"])
        self.assertEqual(ai._e5_handoff._last_model[0], E5_CHAT_MODEL)
        self.assertEqual(len(ai.history), 2)

    def test_successful_stream_commits_fast_model(self):
        ai = fake_assistant()
        ai.reply("!local Bahas game.")
        self.assertTrue(list(ai.reply_stream("!fast Buat satu pantun.")))
        self.assertEqual(ai._e5_handoff._last_model[0], E5_FAST_MODEL)
        self.assertEqual(len(ai.history), 4)

    def test_explicit_cloud_has_no_implicit_grant_or_handoff(self):
        ai = fake_assistant()
        with self.assertRaises(ValueError):
            ai.reply("!cloud Tolong baca dokumen pribadi.")
        ai.cloud.chat.assert_not_called()
        ai.local.chat.assert_not_called()
        self.assertEqual(ai._e5_handoff._last_model, {})

    def test_cli_status_prints_only_model_metadata(self):
        ai = fake_assistant()
        ai.history = completed_history()
        result = run_cli(ai, "/e5-status")
        self.assertIn("E5a multi-model lokal: aktif", result)
        self.assertNotIn("Hollow Knight", result)
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        self.assertIn("OFF", run_cli(fake_assistant(e5=False), "/e5-status"))

    def test_closing_task_forgets_its_model_without_tainting_others(self):
        ai = fake_assistant()
        run_cli(ai, "/task-start CRM")
        ai.reply("!local Bahas Laravel.")
        self.assertIn(1, ai._e5_handoff._last_model)
        run_cli(ai, "/task-pause")
        run_cli(ai, "/task-close 1")
        self.assertNotIn(1, ai._e5_handoff._last_model)
        self.assertEqual(ai.history, [])

    def test_reset_discards_handoff_state_and_history(self):
        ai = fake_assistant()
        ai.reply("!local Halo Satou.")
        self.assertTrue(ai._e5_handoff._last_model)
        run_cli(ai, "/reset")
        self.assertEqual(ai.history, [])
        self.assertEqual(ai._e5_handoff._last_model, {})


if __name__ == "__main__":
    unittest.main()
