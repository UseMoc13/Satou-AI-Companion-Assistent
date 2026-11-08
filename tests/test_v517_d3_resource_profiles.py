"""v5.17-D3 offline tests: user-owned lifetime profiles and scoped embeddings.

No Ollama server, GPU sensor, network traffic, model pulls, force-stops,
external cloud, SQLite writes or model inference. Provider mocked throughout.
"""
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
from satou.core.model_residency import ModelLifetimePolicy
from satou.core.resource_profiles import (
    KnowledgeEmbeddingLifetimeAdapter,
    ResourceProfileError, ResourceProfileManager,
)
from satou.core.task_context import TaskContextManager
from satou.providers.ollama import Ollama


def assistant(*, profile="off", d2=False, tasks=False, knowledge=False) -> Assistant:
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        profile=False, conversation_log=False,
        companion_memory=False, memory_response_mode="model",
        ollama_url="http://127.0.0.1:11434",
        fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", data_dir=Path("fake-do-not-access"),
        knowledge_enabled=knowledge,
        knowledge_context_enabled=knowledge,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lokal selesai."
    ai.local.chat_stream.side_effect = lambda *a, **kw: iter(["Halo ", "semuanya."])
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._model_lifetime = ModelLifetimePolicy() if d2 else None
    ai._resource_profile = ResourceProfileManager(profile)
    ai._model_router = None
    ai._task_context = TaskContextManager() if tasks else None
    ai._thermal_guard = None
    return ai


def cli(ai, cmd):
    with redirect_stdout(io.StringIO()) as captured:
        result = handle_command(cmd, ai)
    assert result is True
    return captured.getvalue()


class ProfileManagerTests(unittest.TestCase):
    def test_profiles_are_explicit_and_off_by_default(self):
        p = ResourceProfileManager()
        self.assertFalse(p.active)
        self.assertEqual(p.name, "off")
        self.assertIsNone(p.direct_keep_alive("chat"))
        self.assertIsNone(p.automatic_knowledge_embed_keep_alive())

    def test_interactive_preset_is_120s_chat_30s_embed(self):
        p = ResourceProfileManager("interactive")
        self.assertEqual(p.direct_keep_alive("fast"), "0")
        self.assertEqual(p.direct_keep_alive("chat"), "120s")
        self.assertEqual(p.automatic_knowledge_embed_keep_alive(), "30s")

    def test_low_memory_preset_reduces_both_chat_and_embedding(self):
        p = ResourceProfileManager("low-memory")
        self.assertEqual(p.direct_keep_alive("fast"), "0")
        self.assertEqual(p.direct_keep_alive("chat"), "30s")
        self.assertEqual(p.automatic_knowledge_embed_keep_alive(), "0")

    def test_off_returns_no_override_and_does_not_touch_runtime(self):
        p = ResourceProfileManager("interactive")
        p.select("off")
        self.assertIsNone(p.preset)
        self.assertIsNone(p.direct_keep_alive("fast"))
        self.assertIn("OFF", p.status_lines(fallback="legacy")[0])

    def test_invalid_profile_is_rejected_without_modifying_current(self):
        p = ResourceProfileManager("interactive")
        for value in ("INTERACTIVE", "low_memory", "", "cloud",
                      None, 12, [], "interactive;ollama stop"):
            with self.subTest(value=repr(value)), self.assertRaises(ResourceProfileError):
                p.select(value)
            self.assertEqual(p.name, "interactive")

    def test_invalid_initial_environment_value_fails_closed(self):
        with self.assertRaises(ResourceProfileError):
            ResourceProfileManager("unknown")

    def test_profile_is_global_not_per_task(self):
        p = ResourceProfileManager("interactive")
        self.assertEqual(p.name, "interactive")
        p.select("low-memory")
        self.assertEqual(p.direct_keep_alive("chat"), "30s")

    def test_model_backend_must_be_fast_or_chat(self):
        p = ResourceProfileManager("interactive")
        for backend in ("cloud", "vision", "", None):
            with self.subTest(backend=backend), self.assertRaises(ResourceProfileError):
                p.direct_keep_alive(backend)

    def test_status_and_list_never_expose_prompts_or_api_keys(self):
        p = ResourceProfileManager("interactive")
        output = " ".join(p.status_lines(fallback="legacy") + p.list_lines())
        self.assertIn("interactive", output)
        self.assertIn("low-memory", output)
        self.assertNotIn("password", output)
        self.assertNotIn("http://", output)


class ProviderEmbeddingTests(unittest.TestCase):
    def test_legacy_embed_keeps_existing_30s_payload(self):
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.1, 0.2]]})
        self.assertEqual(local.embed("embeddinggemma", "Hello"), [0.1, 0.2])
        self.assertEqual(local._post.call_args.args[0], "/api/embed")
        self.assertEqual(local._post.call_args.args[1]["keep_alive"], "30s")

    def test_legacy_embed_many_keeps_existing_30s_payload(self):
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.1], [0.2]]})
        self.assertEqual(
            local.embed_many("embeddinggemma", ["Hi", "Hello"]),
            [[0.1], [0.2]]
        )
        self.assertEqual(local._post.call_args.args[1]["keep_alive"], "30s")

    def test_explicit_embedding_zero_reaches_existing_api_no_extra_call(self):
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.2]]})
        local.embed("embeddinggemma", "Hello", keep_alive="0")
        self.assertEqual(local._post.call_count, 1)
        self.assertEqual(local._post.call_args.args[1]["keep_alive"], "0")

    def test_embed_many_zero_reaches_api_once(self):
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.2], [0.3]]})
        local.embed_many("embeddinggemma", ["Hello", "World"], keep_alive="0")
        self.assertEqual(local._post.call_count, 1)
        self.assertEqual(local._post.call_args.args[1]["keep_alive"], "0")

    def test_bad_ttl_rejected_before_any_api_call(self):
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock()
        for ttl in ("30m", "120minutes", "-1", "", "0;stop", None, 0):
            with self.subTest(ttl=repr(ttl)):
                with self.assertRaises(ValueError):
                    local.embed("embeddinggemma", "x", keep_alive=ttl)
                with self.assertRaises(ValueError):
                    local.embed_many("embeddinggemma", ["x"], keep_alive=ttl)
        local._post.assert_not_called()

    def test_adapter_scopes_embedding_keep_alive_without_global_mutation(self):
        local = Mock()
        local.embed.return_value = [0.1, 0.2]
        local.embed_many.return_value = [[0.3]]
        scoped = KnowledgeEmbeddingLifetimeAdapter(local, "0")
        self.assertEqual(scoped.embed("embeddinggemma", "x"), [0.1, 0.2])
        self.assertEqual(scoped.embed_many("embeddinggemma", ["x"]), [[0.3]])
        local.embed.assert_called_once_with("embeddinggemma", "x", keep_alive="0")
        local.embed_many.assert_called_once_with("embeddinggemma", ["x"], keep_alive="0")
        self.assertNotIn("keep_alive", local.__dict__)

    def test_adapter_invalid_ttl_does_not_call_provider(self):
        local = Mock()
        for ttl in ("30m", "120s", "bad", None, 0):
            with self.assertRaises(ResourceProfileError):
                KnowledgeEmbeddingLifetimeAdapter(local, ttl)
        local.embed.assert_not_called()
        local.embed_many.assert_not_called()


class AssistantProfilesTests(unittest.TestCase):
    def test_default_off_keeps_exact_legacy_lifetime_and_no_embedding_override(self):
        ai = assistant()
        ai.reply("!local Jelaskan primary key singkat.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30m")

    def test_off_delegates_to_preexisting_d2_when_enabled(self):
        ai = assistant(d2=True)
        ai.reply("!local Jelaskan primary key.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30s")

    def test_interactive_direct_chat_120s_no_d2_required(self):
        ai = assistant(profile="interactive")
        ai.reply("!local Jelaskan foreign key.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        self.assertEqual(ai.local.chat.call_args.args[0], "qwen3.5:2b")

    def test_low_memory_explicit_fast_and_chat(self):
        ai = assistant(profile="low-memory")
        ai.reply("!fast Beri salam satu kata.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "0")
        ai.reply("!local Jelaskan primary key.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30s")

    def test_d3_takes_priority_over_d2_then_off_restores_d2(self):
        ai = assistant(profile="interactive", d2=True)
        ai.reply("!local Jelaskan fungsi data.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        ai._resource_profile.select("off")
        ai.reply("!local Jelaskan tabel.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30s")

    def test_streaming_uses_same_interactive_ttl(self):
        ai = assistant(profile="interactive")
        tokens = list(ai.reply_stream("!local Jelaskan primary key.", threading.Event()))
        self.assertEqual("".join(tokens), "Halo semuanya.")
        self.assertEqual(ai.local.chat_stream.call_args.kwargs["keep_alive"], "120s")

    def test_streaming_low_memory_ttl(self):
        ai = assistant(profile="low-memory")
        list(ai.reply_stream("!fast Beri salam.", threading.Event()))
        self.assertEqual(ai.local.chat_stream.call_args.kwargs["keep_alive"], "0")

    def test_scoped_hybrid_knowledge_embed_uses_profile_zero(self):
        ai = assistant(profile="low-memory", knowledge=True)
        ai.local.embed.return_value = [0.1]
        def knowledge_search(settings, query, embedder):
            self.assertEqual(query, "testing")
            embedder.embed("embeddinggemma", "testing")
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=knowledge_search):
            self.assertEqual(ai._knowledge_context("testing"), "")
        ai.local.embed.assert_called_once_with(
            "embeddinggemma", "testing", keep_alive="0"
        )

    def test_scoped_hybrid_knowledge_interactive_keeps_30s(self):
        ai = assistant(profile="interactive", knowledge=True)
        def knowledge_search(settings, query, embedder):
            embedder.embed("embeddinggemma", query)
            return "Safe local result"
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=knowledge_search):
            self.assertEqual(ai._knowledge_context("search"), "Safe local result")
        self.assertEqual(ai.local.embed.call_args.kwargs["keep_alive"], "30s")

    def test_off_profile_keeps_original_embedder_without_new_kwargs(self):
        ai = assistant(profile="off", knowledge=True)
        def knowledge_search(settings, query, embedder):
            embedder.embed("embeddinggemma", query)
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=knowledge_search):
            ai._knowledge_context("query")
        ai.local.embed.assert_called_once_with("embeddinggemma", "query")

    def test_no_knowledge_flags_cannot_load_embedder(self):
        ai = assistant(profile="low-memory", knowledge=False)
        self.assertEqual(ai._knowledge_context("query"), "")
        ai.local.embed.assert_not_called()

    def test_cloud_permission_not_granted_by_profile(self):
        ai = assistant(profile="interactive")
        with self.assertRaises(ValueError):
            ai.reply("!cloud Kirim data")
        ai.cloud.chat.assert_not_called()
        ai.local.chat.assert_not_called()


class ProfileCommandTests(unittest.TestCase):
    def test_list_and_status_are_read_only(self):
        ai = assistant()
        output = cli(ai, "/resource-profiles") + cli(ai, "/resource-profile status")
        self.assertIn("interactive", output)
        self.assertIn("low-memory", output)
        self.assertIn("OFF", output)
        ai.local.chat.assert_not_called()
        ai.local.models.assert_not_called()
        ai.local.preload.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_cli_select_and_restore_default_in_ram(self):
        ai = assistant()
        self.assertIn("interactive", cli(ai, "/resource-profile interactive"))
        self.assertEqual(ai._resource_profile.name, "interactive")
        ai.reply("!local Primary key?")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        self.assertIn("low-memory", cli(ai, "/resource-profile low-memory"))
        ai.reply("!local Foreign key?")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30s")
        self.assertIn("off", cli(ai, "/resource-profile off"))
        ai.reply("!local Database?")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30m")

    def test_bad_cli_value_is_rejected_without_keeping_partial_state(self):
        ai = assistant()
        cli(ai, "/resource-profile interactive")
        response = cli(ai, "/resource-profile interactive --force-stop")
        self.assertIn("ditolak", response)
        self.assertEqual(ai._resource_profile.name, "interactive")

    def test_status_precedence_shows_active_profile_over_d2(self):
        ai = assistant(profile="interactive", d2=True)
        output = cli(ai, "/residency-policy")
        self.assertIn("chat: 120s", output)
        self.assertIn("prioritas", output)
        ai._resource_profile.select("off")
        output = cli(ai, "/residency-policy")
        self.assertIn("chat: 30s", output)

    def test_selection_does_not_clear_task_history_or_router(self):
        ai = assistant(tasks=True)
        cli(ai, "/task-start CRM")
        cli(ai, "/task-brief Laravel inventory.")
        ai.reply("!local Jelaskan tabel.")
        count = len(ai.history)
        cli(ai, "/resource-profile low-memory")
        self.assertEqual(len(ai.history), count)
        self.assertEqual(ai._task_context.active_id, 1)
        self.assertEqual(ai._resource_profile.direct_keep_alive("chat"), "30s")
        ai.local.preload.assert_not_called()

    def test_session_profile_global_after_task_switches(self):
        ai = assistant(tasks=True)
        cli(ai, "/resource-profile interactive")
        cli(ai, "/task-start CRM")
        ai.reply("!local Jelaskan tabel.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        cli(ai, "/task-start Gaming")
        ai.reply("!local Jelaskan game.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "120s")
        cli(ai, "/task-switch 1")
        self.assertEqual(ai._resource_profile.name, "interactive")

    def test_profile_does_not_open_ollama_or_gpu_sensor_by_itself(self):
        ai = assistant()
        cli(ai, "/resource-profile low-memory")
        cli(ai, "/resource-profile status")
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.local.preload.assert_not_called()
        ai.local.models.assert_not_called()
        ai.cloud.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
