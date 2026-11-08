"""v5.17-D3a: offline privacy-safe embedding diagnostics acceptance.

No real Ollama, network, GPU sensors, SQLite, source excerpts or audio.
We mock the existing provider and the knowledge retrieval entrypoint.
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
from satou.core.embedding_diagnostics import (
    EmbeddingDiagnostics, EmbeddingDiagnosticSnapshot, _MAX_COUNT,
)
from satou.core.resource_profiles import (
    ResourceProfileManager, KnowledgeEmbeddingLifetimeAdapter,
)
from satou.providers.ollama import Ollama, ProviderError


def mock_ai(*, profile="low-memory", knowledge=True):
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        profile=False, conversation_log=False,
        companion_memory=False, memory_response_mode="model",
        ollama_url="http://127.0.0.1:11434",
        fast_model="qwen3.5:0.8b", chat_model="qwen3.5:2b",
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", data_dir=Path("do-not-access"),
        knowledge_enabled=knowledge, knowledge_context_enabled=knowledge,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lengkap."
    ai.local.chat_stream.side_effect = lambda *_a, **_k: iter(["Satu ", "dua."])
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._thermal_guard = None
    ai._model_lifetime = None
    ai._model_router = None
    ai._task_context = None
    ai._resource_profile = ResourceProfileManager(profile)
    ai._embedding_diagnostics = EmbeddingDiagnostics()
    return ai


def cli(ai, command):
    with redirect_stdout(io.StringIO()) as out:
        result = handle_command(command, ai)
    assert result is True
    return out.getvalue()


class RamCounterTests(unittest.TestCase):
    def test_disabled_by_default_has_no_footprint(self):
        d = EmbeddingDiagnostics()
        d.started("0")
        d.finished(success=True, keep_alive="0", ticket=None)
        s = d.snapshot()
        self.assertFalse(s.enabled)
        self.assertEqual((s.attempts, s.successes, s.failures, s.pending),
                         (0, 0, 0, 0))
        self.assertIsNone(s.last_keep_alive)

    def test_live_success_records_only_allowed_ttl_and_outcome(self):
        d = EmbeddingDiagnostics()
        d.enable()
        ticket = d.started("0")
        d.finished(success=True, keep_alive="0", ticket=ticket)
        s = d.snapshot()
        self.assertTrue(s.enabled)
        self.assertEqual((s.attempts, s.successes, s.failures, s.pending),
                         (1, 1, 0, 0))
        self.assertEqual((s.last_keep_alive, s.last_result), ("0", "success"))

    def test_failed_call_does_not_count_as_success(self):
        d = EmbeddingDiagnostics()
        d.enable()
        ticket = d.started("30s")
        d.finished(success=False, keep_alive="30s", ticket=ticket)
        s = d.snapshot()
        self.assertEqual((s.attempts, s.successes, s.failures),
                         (1, 0, 1))
        self.assertEqual(s.last_result, "failed")

    def test_reset_stays_on_and_erases_all_values(self):
        d = EmbeddingDiagnostics()
        d.enable()
        t = d.started("0")
        d.finished(success=True, keep_alive="0", ticket=t)
        d.reset()
        s = d.snapshot()
        self.assertTrue(s.enabled)
        self.assertEqual(s.attempts, 0)
        self.assertIsNone(s.last_keep_alive)

    def test_disable_wipes_counters_and_last_ttl(self):
        d = EmbeddingDiagnostics()
        d.enable()
        t = d.started("30s")
        d.finished(success=True, keep_alive="30s", ticket=t)
        d.disable()
        self.assertEqual(d.snapshot(), EmbeddingDiagnosticSnapshot(
            False, 0, 0, 0, 0, None, "none",
        ))

    def test_stale_inflight_result_cannot_repopulate_after_reset(self):
        d = EmbeddingDiagnostics()
        d.enable()
        t1 = d.started("0")
        d.reset()
        t2 = d.started("30s")
        d.finished(success=False, keep_alive="0", ticket=t1)
        d.finished(success=True, keep_alive="30s", ticket=t2)
        s = d.snapshot()
        self.assertEqual((s.attempts, s.successes, s.failures, s.pending),
                         (1, 1, 0, 0))
        self.assertEqual(s.last_keep_alive, "30s")

    def test_stale_inflight_result_cannot_repopulate_after_off_on(self):
        d = EmbeddingDiagnostics()
        d.enable()
        t1 = d.started("0")
        d.disable()
        d.enable()
        d.finished(success=True, keep_alive="0", ticket=t1)
        self.assertEqual(d.snapshot().attempts, 0)
        self.assertEqual(d.snapshot().successes, 0)

    def test_counter_saturation_does_not_crash_or_store_unbounded_records(self):
        d = EmbeddingDiagnostics()
        d.enable()
        d._attempts = _MAX_COUNT
        d._successes = _MAX_COUNT
        t = d.started("0")
        d.finished(success=True, keep_alive="0", ticket=t)
        self.assertEqual(d.snapshot().attempts, _MAX_COUNT)
        self.assertEqual(d.snapshot().successes, _MAX_COUNT)

    def test_invalid_ttl_never_enters_records(self):
        d = EmbeddingDiagnostics()
        d.enable()
        for ttl in ("300s", "60s", "0;stop", None, False, 0, {}, ""):
            self.assertIsNone(d.started(ttl))
        self.assertEqual(d.snapshot().attempts, 0)

    def test_snapshot_immutable_and_private_fields_absent(self):
        d = EmbeddingDiagnostics()
        d.enable()
        s = d.snapshot()
        self.assertEqual(
            set(s.__dataclass_fields__),
            {"enabled", "attempts", "successes", "failures",
             "pending", "last_keep_alive", "last_result"},
        )
        self.assertFalse(hasattr(s, "model"))
        self.assertFalse(hasattr(s, "question"))
        self.assertFalse(hasattr(s, "source"))
        with self.assertRaises(Exception):
            s.attempts = 100

    def test_status_contains_no_user_text_or_urls(self):
        d = EmbeddingDiagnostics()
        d.enable()
        t = d.started("0")
        d.finished(success=True, keep_alive="0", ticket=t)
        report = "\n".join(d.status_lines())
        self.assertIn("TTL terakhir: 0", report)
        self.assertNotIn("Hollow Knight", report)
        self.assertNotIn("http://", report)
        self.assertNotIn("embeddinggemma", report)

    def test_success_and_failure_status_from_multiple_attempts(self):
        d = EmbeddingDiagnostics()
        d.enable()
        for success in (True, False, True):
            t = d.started("0")
            d.finished(success=success, keep_alive="0", ticket=t)
        s = d.snapshot()
        self.assertEqual((s.attempts, s.successes, s.failures, s.pending),
                         (3, 2, 1, 0))


class AutomaticProviderBoundaryTests(unittest.TestCase):
    def test_adapter_records_successful_local_provider_with_zero_ttl(self):
        d = EmbeddingDiagnostics()
        d.enable()
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.1, 0.2]]})
        scoped = KnowledgeEmbeddingLifetimeAdapter(local, "0", diagnostics=d)
        self.assertEqual(scoped.embed("embeddinggemma", "PRIVATE QUESTION"),
                         [0.1, 0.2])
        local._post.assert_called_once()
        self.assertEqual(local._post.call_args.args[1]["keep_alive"], "0")
        self.assertEqual(d.snapshot().successes, 1)
        self.assertEqual(d.snapshot().last_keep_alive, "0")
        self.assertNotIn("PRIVATE QUESTION", " ".join(d.status_lines()))

    def test_adapter_observes_embedding_provider_failure_without_leak(self):
        d = EmbeddingDiagnostics()
        d.enable()
        local = Mock()
        local.embed.side_effect = ProviderError(
            "SECRET key password source:https://private.invalid"
        )
        scoped = KnowledgeEmbeddingLifetimeAdapter(local, "0", diagnostics=d)
        with self.assertRaises(ProviderError):
            scoped.embed("embeddinggemma", "PRIVATE PROMPT")
        s = d.snapshot()
        self.assertEqual((s.attempts, s.successes, s.failures),
                         (1, 0, 1))
        result = "\n".join(d.status_lines())
        for secret in ("SECRET", "private.invalid", "PRIVATE PROMPT"):
            self.assertNotIn(secret, result)

    def test_embedding_batch_is_counted_once_not_per_vector(self):
        d = EmbeddingDiagnostics()
        d.enable()
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.1], [0.2]]})
        scoped = KnowledgeEmbeddingLifetimeAdapter(
            local, "30s", diagnostics=d,
        )
        self.assertEqual(
            scoped.embed_many("embeddinggemma", ["query a", "query b"]),
            [[0.1], [0.2]],
        )
        self.assertEqual(d.snapshot().attempts, 1)
        self.assertEqual(d.snapshot().last_keep_alive, "30s")

    def test_diagnostics_off_never_records_but_provider_still_works(self):
        d = EmbeddingDiagnostics()
        local = Mock()
        local.embed.return_value = [0.2]
        scoped = KnowledgeEmbeddingLifetimeAdapter(local, "0", diagnostics=d)
        self.assertEqual(scoped.embed("embeddinggemma", "secret"), [0.2])
        local.embed.assert_called_once_with(
            "embeddinggemma", "secret", keep_alive="0",
        )
        self.assertEqual(d.snapshot().attempts, 0)

    def test_manual_provider_embed_does_not_touch_auto_diagnostics(self):
        d = EmbeddingDiagnostics()
        d.enable()
        local = Ollama("http://127.0.0.1:11434")
        local._post = Mock(return_value={"embeddings": [[0.1]]})
        self.assertEqual(local.embed("embeddinggemma", "manual"), [0.1])
        self.assertEqual(d.snapshot().attempts, 0)

    def test_knowledge_query_records_success_only_if_embedding_requested(self):
        ai = mock_ai()
        ai._embedding_diagnostics.enable()
        ai.local.embed.return_value = [0.2]
        def fake_retrieval(settings, question, embedder):
            embedder.embed("embeddinggemma", question)
            return "local snippet"
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=fake_retrieval):
            self.assertEqual(ai._knowledge_context("secret question"),
                             "local snippet")
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 1)
        self.assertEqual(ai._embedding_diagnostics.snapshot().successes, 1)
        ai.local.embed.assert_called_once_with(
            "embeddinggemma", "secret question", keep_alive="0",
        )

    def test_no_semantic_embed_request_looks_like_zero_attempts(self):
        ai = mock_ai()
        ai._embedding_diagnostics.enable()
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   return_value="lexical context"):
            self.assertEqual(ai._knowledge_context("query"), "lexical context")
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 0)

    def test_embedding_failure_is_counted_even_if_assistant_falls_back(self):
        ai = mock_ai()
        ai._embedding_diagnostics.enable()
        ai.local.embed.side_effect = ProviderError("PRIVATE provider text")
        def fake_retrieval(settings, question, embedder):
            embedder.embed("embeddinggemma", question)
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=fake_retrieval):
            self.assertEqual(ai._knowledge_context("secret"), "")
        s = ai._embedding_diagnostics.snapshot()
        self.assertEqual((s.attempts, s.successes, s.failures), (1, 0, 1))
        self.assertNotIn("PRIVATE", "\n".join(ai._embedding_diagnostics.status_lines()))

    def test_interactive_profile_reports_30s_not_zero(self):
        ai = mock_ai(profile="interactive")
        ai._embedding_diagnostics.enable()
        def fake_retrieval(settings, question, embedder):
            embedder.embed("embeddinggemma", question)
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=fake_retrieval):
            ai._knowledge_context("question")
        self.assertEqual(ai.local.embed.call_args.kwargs["keep_alive"], "30s")
        self.assertEqual(ai._embedding_diagnostics.snapshot().last_keep_alive,
                         "30s")

    def test_profile_off_does_not_count_legacy_provider_embed(self):
        ai = mock_ai(profile="off")
        ai._embedding_diagnostics.enable()
        def fake_retrieval(settings, question, embedder):
            embedder.embed("embeddinggemma", question)
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=fake_retrieval):
            ai._knowledge_context("query")
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 0)
        ai.local.embed.assert_called_once_with("embeddinggemma", "query")

    def test_knowledge_disabled_never_loads_or_counts_embedding(self):
        ai = mock_ai(knowledge=False)
        ai._embedding_diagnostics.enable()
        self.assertEqual(ai._knowledge_context("question"), "")
        ai.local.embed.assert_not_called()
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 0)


class EmbeddingCommandsTests(unittest.TestCase):
    def test_readonly_status_has_no_provider_or_sensor_calls(self):
        ai = mock_ai()
        response = cli(ai, "/embedding-diagnostics status")
        self.assertIn("OFF", response)
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.local.models.assert_not_called()
        ai.local.preload.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_on_status_off_erases_counters(self):
        ai = mock_ai()
        self.assertIn("ON", cli(ai, "/embedding-diagnostics on"))
        self.assertIn("0", cli(ai, "/embedding-diagnostics status"))
        t = ai._embedding_diagnostics.started("0")
        ai._embedding_diagnostics.finished(
            success=True, keep_alive="0", ticket=t
        )
        self.assertIn("sukses: 1", cli(ai, "/embedding-diagnostics status"))
        self.assertIn("OFF", cli(ai, "/embedding-diagnostics off"))
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 0)

    def test_reset_keeps_diagnostics_on_but_clears_all_counts(self):
        ai = mock_ai()
        cli(ai, "/embedding-diagnostics on")
        ai._embedding_diagnostics.started("0")
        cli(ai, "/embedding-diagnostics reset")
        s = ai._embedding_diagnostics.snapshot()
        self.assertTrue(s.enabled)
        self.assertEqual(s.attempts, 0)

    def test_invalid_cli_cannot_enable_or_mutate(self):
        ai = mock_ai()
        for command in ("/embedding-diagnostics on force",
                        "/embedding-diagnostics reset now",
                        "/embedding-diagnostics --debug",
                        "/embedding-diagnostics ON"):
            self.assertIn("Gunakan", cli(ai, command))
        self.assertFalse(ai._embedding_diagnostics.snapshot().enabled)

    def test_diags_on_alone_does_not_query_model(self):
        ai = mock_ai()
        cli(ai, "/embedding-diagnostics on")
        cli(ai, "/embedding-diagnostics status")
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.local.preload.assert_not_called()

    def test_disable_then_run_auto_lookup_does_not_record(self):
        ai = mock_ai()
        cli(ai, "/embedding-diagnostics on")
        cli(ai, "/embedding-diagnostics off")
        def fake_retrieval(settings, question, embedder):
            embedder.embed("embeddinggemma", question)
            return ""
        with patch("satou.tools.knowledge_manager.knowledge_context",
                   side_effect=fake_retrieval):
            ai._knowledge_context("not stored")
        self.assertEqual(ai._embedding_diagnostics.snapshot().attempts, 0)

    def test_profile_switch_does_not_disable_diagnostics(self):
        ai = mock_ai()
        cli(ai, "/embedding-diagnostics on")
        cli(ai, "/resource-profile interactive")
        self.assertTrue(ai._embedding_diagnostics.snapshot().enabled)
        cli(ai, "/resource-profile low-memory")
        self.assertTrue(ai._embedding_diagnostics.snapshot().enabled)
        cli(ai, "/resource-profile off")
        self.assertTrue(ai._embedding_diagnostics.snapshot().enabled)

    def test_no_cloud_permission_or_tools_created(self):
        ai = mock_ai()
        cli(ai, "/embedding-diagnostics on")
        cli(ai, "/embedding-diagnostics status")
        cli(ai, "/embedding-diagnostics off")
        self.assertFalse(ai.settings.enable_cloud)
        ai.cloud.chat.assert_not_called()
        ai.local.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
