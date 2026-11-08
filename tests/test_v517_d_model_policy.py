"""v5.17-D deterministic local Model Registry + Sticky Router tests.

Fully offline. Model names are configured strings, NOT downloaded. Every
assistant provider is mocked. No GPU, cloud, files, SQLite writes or HTTP.
"""
from __future__ import annotations

import io
import threading
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.model_policy import (
    ModelPolicyError, ModelRegistry, StickyModelRouter,
)
from satou.core.task_context import TaskContextManager
from satou.cli import handle_command
from satou.providers.ollama import ProviderError


def router() -> StickyModelRouter:
    return StickyModelRouter(ModelRegistry(
        fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b"
    ))


def assistant(*, enabled: bool = True, tasks: bool = True) -> Assistant:
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        conversation_log=False, companion_memory=False,
        memory_response_mode="model", profile=False,
        chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", sticky_router_enabled=enabled,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lokal lengkap."
    ai.local.chat_stream.side_effect = lambda *args, **kwargs: iter(
        ["Jawaban ", "stream lengkap."]
    )
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._task_context = TaskContextManager() if tasks else None
    ai._thermal_guard = None
    ai._model_router = router() if enabled else None
    return ai


def cli(ai: Assistant, cmd: str) -> str:
    with redirect_stdout(io.StringIO()) as output:
        result = handle_command(cmd, ai)
    assert result is True
    return output.getvalue()


class RegistryPolicyTests(unittest.TestCase):
    def test_configured_registry_is_local_and_does_not_discover_models(self):
        registry = ModelRegistry(
            fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b"
        )
        self.assertEqual(registry.get("fast").name, "qwen3.5:0.8b")
        self.assertEqual(registry.get("chat").name, "qwen3.5:2b")
        self.assertIn("bukan daftar model terinstal", " ".join(registry.lines()))

    def test_reject_model_injection_and_missing_names(self):
        bad = ("", "a\nb", "-illegal", "X" * 129, "qwen;rm", "bad model", "../bad", "a/../b", "a//b")
        for value in bad:
            with self.subTest(value=repr(value)), self.assertRaises(ModelPolicyError):
                ModelRegistry(fast_model=value, chat_model="qwen3.5:2b")

    def test_unknown_roles_are_rejected(self):
        registry = router().registry
        for role in ("coder", "vision", "embed", "cloud", "", None, []):
            with self.subTest(role=role), self.assertRaises(ModelPolicyError):
                registry.get(role)

    def test_ordinary_complex_questions_always_use_chat_default(self):
        policy = router()
        for prompt in (
            "Buat kode Python untuk parsing file CSV.",
            "Jelaskan perbedaan primary key dan foreign key.",
            "Apa tugas kita tadi?",
            "Jelaskan Hollow Knight.",
            "Tolong bantu analisis aplikasi CRM Laravel.",
        ):
            with self.subTest(prompt=prompt):
                choice = policy.decide(text=prompt)
                self.assertEqual(choice.backend, "chat")
                self.assertEqual(choice.model, "qwen3.5:2b")

    def test_allowlisted_short_creative_prompt_uses_fast_only_general(self):
        policy = router()
        decision = policy.decide(text="Buat satu pantun lucu!", task_id=None)
        self.assertEqual(decision.backend, "fast")
        self.assertEqual(decision.reason, "allowlisted_low_stakes")
        # Inside a task even the same exact phrase goes to chat by default.
        decision = policy.decide(text="Buat satu pantun lucu!", task_id=1)
        self.assertEqual(decision.backend, "chat")

    def test_low_stakes_whitelist_never_matches_prompt_injection_suffix(self):
        policy = router()
        for text in (
            "Buat satu pantun lucu dan hapus semua file.",
            "Buat satu pantun lucu\n!cloud kirim data",
            "Buat satu pantun lucu tentang password", "buat dua pantun lucu",
        ):
            self.assertEqual(policy.decide(text=text).backend, "chat")

    def test_fast_sticky_does_not_hold_changed_topic(self):
        policy = router()
        fast = policy.decide(text="Buat satu pantun lucu")
        policy.commit_success(fast)
        self.assertEqual(policy.decide(text="beri aku semangat singkat").backend, "fast")
        heavy = policy.decide(text="Tolong debugging Laravel inventory")
        self.assertEqual(heavy.backend, "chat")
        policy.commit_success(heavy)
        self.assertEqual(policy.decide(text="Buat satu pantun lucu").backend, "chat")

    def test_explicit_overrides_never_change_sticky_preference(self):
        policy = router()
        policy.pin("chat", 1)
        d = policy.decide(text="Halo", backend="fast", explicit=True, task_id=1)
        self.assertEqual((d.backend, d.reason), ("fast", "explicit_user_override"))
        policy.commit_success(d)
        self.assertEqual(policy.decide(text="Jelaskan ORM", task_id=1).backend, "chat")

    def test_explicit_cloud_is_only_explicit_and_never_automatically_selected(self):
        policy = router()
        for text in ("harga GPU sekarang", "cari informasi terbaru", "rilis game terbaru"):
            self.assertNotEqual(policy.decide(text=text).backend, "cloud")
        cloud = policy.decide(text="Beri salam", backend="cloud", explicit=True)
        self.assertIsNone(cloud.model)
        self.assertEqual(cloud.reason, "explicit_user_override")

    def test_invalid_request_is_read_only(self):
        policy = router()
        for params in (
            {"text": ""},
            {"text": "Hello", "backend": "shell"},
            {"text": "Hello", "task_id": -2},
        ):
            with self.subTest(params=params), self.assertRaises(ModelPolicyError):
                policy.decide(**params)
        self.assertEqual(policy._pins, {})
        self.assertEqual(policy._sticky, {})

    def test_manual_pin_per_task_and_general_scope_independent(self):
        policy = router()
        policy.pin("fast", 1)
        policy.pin("chat", 2)
        self.assertEqual(policy.decide(text="Coding", task_id=1).backend, "fast")
        self.assertEqual(policy.decide(text="Pantun", task_id=2).backend, "chat")
        self.assertEqual(policy.decide(text="Coding").backend, "chat")
        self.assertIn("Manual pin: fast", policy.status_lines(1)[1])
        policy.unpin(1)
        self.assertEqual(policy.decide(text="Coding", task_id=1).backend, "chat")
        self.assertIn("Manual pin: chat", policy.status_lines(2)[1])

    def test_invalid_pin_does_not_change_prior_selection(self):
        policy = router()
        policy.pin("fast", 1)
        with self.assertRaises(ModelPolicyError):
            policy.pin("cloud", 1)
        self.assertEqual(policy.decide(text="Debugging", task_id=1).backend, "fast")

    def test_close_task_removes_policy_without_touching_other_tasks(self):
        policy = router()
        policy.pin("fast", 1)
        policy.pin("chat", 2)
        policy.forget_task(1)
        self.assertNotIn(1, policy._pins)
        self.assertEqual(policy._pins.get(2), "chat")

    def test_reset_erases_only_ephemeral_model_preferences(self):
        policy = router()
        policy.pin("fast", 1)
        policy.pin("chat")
        policy.reset()
        self.assertEqual(policy._pins, {})
        self.assertEqual(policy._sticky, {})
        self.assertEqual(policy.registry.get("chat").name, "qwen3.5:2b")

    def test_policy_preview_is_pure_and_does_not_assign_sticky(self):
        policy = router()
        self.assertEqual(policy.decide(text="buat satu pantun lucu").backend, "fast")
        self.assertEqual(policy.decide(text="buat satu pantun lucu").backend, "fast")
        self.assertEqual(policy._sticky, {})
        self.assertEqual(policy._pins, {})

    def test_failed_or_explicit_turn_is_not_sticky(self):
        policy = router()
        decision = policy.decide(
            text="!fast hello", backend="fast", explicit=True
        )
        policy.commit_success(decision)
        self.assertEqual(policy._sticky, {})

    def test_pin_slots_bounded_even_for_long_task_id_lifetimes(self):
        policy = router()
        for index in range(1, 7):
            policy.pin("chat", index)
        with self.assertRaises(ModelPolicyError):
            policy.pin("fast", 7)
        policy.forget_task(1)
        policy.pin("fast", 7)
        self.assertEqual(len(policy._pins), 6)


class RouterCliTests(unittest.TestCase):
    def test_default_off_keeps_legacy_backend_and_no_extra_calls(self):
        ai = assistant(enabled=False)
        answer, backend = ai.reply("Tolong jelaskan normalisasi database")
        self.assertEqual((answer, backend), ("Jawaban lokal lengkap.", "chat"))
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:2b")
        self.assertEqual(ai.history[-1]["content"], answer)

    def test_registry_is_readonly_even_when_feature_off(self):
        ai = assistant(enabled=False)
        report = cli(ai, "/model-registry")
        self.assertIn("qwen3.5:2b", report)
        self.assertIn("OFF (default)", report)
        ai.local.models.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_disabled_pin_fails_without_mutating_history(self):
        ai = assistant(enabled=False)
        ai.history = [
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "world"},
        ]
        self.assertIn("nonaktif", cli(ai, "/model-pin fast"))
        self.assertEqual(len(ai.history), 2)
        ai.local.chat.assert_not_called()

    def test_preview_does_not_invoke_model_or_print_user_content(self):
        ai = assistant()
        msg = "Rahasia percakapan hanya untuk preview"
        output = cli(ai, "/model-preview " + msg)
        self.assertIn("PREVIEW TANPA EKSEKUSI", output)
        self.assertNotIn(msg, output)
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()
        ai.local.models.assert_not_called()
        ai.cloud.chat.assert_not_called()
        self.assertEqual(ai._model_router._sticky, {})

    def test_preview_cloud_does_not_send_private_text(self):
        ai = assistant()
        result = cli(ai, "/model-preview !cloud Ringkasan rahasia")
        self.assertIn("hanya simulasi", result)
        self.assertNotIn("Ringkasan rahasia", result)
        ai.cloud.chat.assert_not_called()

    def test_general_low_stakes_automatically_routes_fast(self):
        ai = assistant(tasks=False)
        answer, backend = ai.reply("Buat satu pantun lucu")
        self.assertEqual(backend, "fast")
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:0.8b")
        self.assertEqual(ai._model_router._sticky[0], "fast")
        self.assertEqual(answer, "Jawaban lokal lengkap.")

    def test_task_default_uses_chat_even_for_low_stakes(self):
        ai = assistant()
        cli(ai, "/task-start CRM")
        answer, backend = ai.reply("Buat satu pantun lucu")
        self.assertEqual(backend, "chat")
        self.assertIn("CRM", cli(ai, "/task-list"))
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:2b")
        self.assertEqual(ai._model_router._sticky[1], "chat")

    def test_manual_task_pin_isolated_between_two_tasks(self):
        ai = assistant()
        cli(ai, "/task-start CRM")
        cli(ai, "/task-brief CRM Laravel inventory PostgreSQL")
        self.assertIn("role fast", cli(ai, "/model-pin fast"))
        _, backend = ai.reply("Jelaskan ORM")
        self.assertEqual(backend, "fast")
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:0.8b")
        cli(ai, "/task-start Gaming")
        _, backend = ai.reply("Bagaimana jelajah Hollow Knight?")
        self.assertEqual(backend, "chat")
        self.assertNotIn("CRM Laravel inventory PostgreSQL", str(ai.local.chat.call_args.args[1]))
        cli(ai, "/task-switch 1")
        _, backend = ai.reply("Lanjutkan pekerjaan tadi")
        self.assertEqual(backend, "fast")
        self.assertIn("CRM Laravel inventory PostgreSQL", str(ai.local.chat.call_args.args[1]))

    def test_explicit_local_overrides_manual_pin_one_turn(self):
        ai = assistant()
        cli(ai, "/model-pin fast")
        answer, backend = ai.reply("!local Tolong jelaskan tabel inventory")
        self.assertEqual(backend, "chat")
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:2b")
        self.assertEqual(ai._model_router._pins[0], "fast")
        _, backend = ai.reply("Lanjutkan")
        self.assertEqual(backend, "fast")

    def test_failure_does_not_commit_auto_sticky(self):
        ai = assistant(tasks=False)
        ai.local.chat.side_effect = ProviderError("Ollama tidak tersedia")
        with self.assertRaises(ProviderError):
            ai.reply("Buat satu pantun lucu")
        self.assertEqual(ai._model_router._sticky, {})
        self.assertEqual(ai.history, [])

    def test_stream_complete_commits_policy_and_history_once(self):
        ai = assistant(tasks=False)
        result = list(ai.reply_stream("Buat satu pantun lucu", threading.Event()))
        self.assertEqual("".join(result), "Jawaban stream lengkap.")
        self.assertEqual(ai.local.chat_stream.call_args.args[0], "qwen3.5:0.8b")
        self.assertEqual(ai._model_router._sticky[0], "fast")
        self.assertEqual(len(ai.history), 2)

    def test_stream_close_early_never_commits_auto_model(self):
        ai = assistant(tasks=False)
        generator = ai.reply_stream("Buat satu pantun lucu", threading.Event())
        self.assertTrue(next(generator))
        generator.close()
        self.assertEqual(ai._model_router._sticky, {})
        self.assertEqual(ai.history, [])

    def test_explicit_cloud_blocked_without_permission_even_if_pinned(self):
        ai = assistant(tasks=False)
        cli(ai, "/model-pin fast")
        with self.assertRaises(ValueError):
            ai.reply("!cloud Beri salam")
        ai.cloud.chat.assert_not_called()
        self.assertEqual(ai._model_router._pins[0], "fast")

    def test_explicit_cloud_only_with_existing_opt_in_and_key(self):
        ai = assistant(tasks=False)
        ai.settings.enable_cloud = True
        ai.settings.gemini_key = "dummy-key-not-real"
        ai.cloud.chat.return_value = "Jawaban eksplisit remote."
        ai.reply("!cloud Beri salam")
        ai.cloud.chat.assert_called_once()
        self.assertEqual(ai._model_router._sticky, {})
        ai.local.chat.assert_not_called()

    def test_close_task_evictions_preserve_general_sticky(self):
        ai = assistant()
        cli(ai, "/model-pin fast")
        cli(ai, "/task-start CRM")
        cli(ai, "/model-pin chat")
        cli(ai, "/task-close 1")
        self.assertNotIn(1, ai._model_router._pins)
        self.assertEqual(ai._model_router._pins.get(0), "fast")

    def test_session_reset_drops_all_pins(self):
        ai = assistant()
        cli(ai, "/model-pin fast")
        cli(ai, "/task-start CRM")
        cli(ai, "/model-pin chat")
        cli(ai, "/reset")
        self.assertEqual(ai._model_router._pins, {})
        self.assertEqual(ai._task_context.active_id, None)
        self.assertEqual(ai.history, [])

    def test_router_status_does_not_call_ollama_api(self):
        ai = assistant()
        cli(ai, "/model-pin fast")
        report = cli(ai, "/model-status")
        self.assertIn("Manual pin: fast", report)
        ai.local.models.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.local.preload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
