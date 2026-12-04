"""Satou v5.9 local-only semantic/hybrid Knowledge Memory tests.

No real Ollama, internet services, API keys or production database required.
"""
import io
import math
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.knowledge import KnowledgeStore
from satou.memory.semantic import SemanticKnowledgeIndex
from satou.providers.ollama import Ollama, ProviderError
from satou.tools.knowledge_manager import knowledge_context, knowledge_search, knowledge_index
from satou.tools.web_search import SearchResult


GARDEN = SearchResult(
    "Garden Archive", "https://example.org/garden",
    "An old botanical catalog explains plant specimens and seeds."
)
SEQUEL = SearchResult(
    "Garden Archive: Sequel", "https://example.org/sequel",
    "A separate follow-up software experience with a new map."
)
STAR = SearchResult(
    "Star Lantern", "https://example.org/lantern",
    "An astronomical data visualization tool for educational use."
)


class FakeLocalEmbedder:
    def __init__(self):
        self.calls = []
        self.fail = False

    def _vector(self, text):
        text = text.casefold()
        if "garden archive: sequel" in text:
            return [0.3, 0.9539392, 0.0]
        if ("garden archive" in text or "botanical" in text
                or "flora reference" in text or "seeds" in text):
            return [1, 0, 0]
        if "star lantern" in text or "astronomy" in text:
            return [0, 1, 0]
        return [0, 0, 1]

    def embed_many(self, model, texts):
        self.calls.append(("many", model, len(texts)))
        if self.fail:
            raise ProviderError("local Ollama off")
        return [self._vector(t) for t in texts]

    def embed(self, model, text):
        self.calls.append(("single", model, text))
        if self.fail:
            raise ProviderError("local Ollama off")
        return self._vector(text)


class SemanticKnowledgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.store = KnowledgeStore(self.directory)
        self.store.add_sources([SEQUEL, GARDEN, STAR])
        self.fake = FakeLocalEmbedder()
        self.index = SemanticKnowledgeIndex(self.store)

    def test_existing_facts_and_sources_untouched_by_semantic_setup(self):
        self.assertEqual(self.store.stats()["items"], 3)
        self.assertEqual(self.index.stats("embeddinggemma").indexed, 0)
        self.assertEqual(self.index.stats("embeddinggemma").pending, 3)

    def test_index_pending_is_idempotent_and_local(self):
        self.assertEqual(self.index.index_pending(self.fake, "embeddinggemma"), 3)
        self.assertEqual(self.index.index_pending(self.fake, "embeddinggemma"), 0)
        self.assertEqual(self.fake.calls, [("many", "embeddinggemma", 3)])
        self.assertEqual(self.index.stats("embeddinggemma").indexed, 3)
        self.assertEqual(self.store.stats()["items"], 3)

    def test_indexing_is_incremental_for_new_sources(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        self.store.add_sources([SearchResult(
            "Fresh Archive", "https://example.org/new",
            "New official botanical reference for leaves and their shapes."
        )])
        self.assertEqual(self.index.stats("embeddinggemma").pending, 1)
        self.assertEqual(self.index.index_pending(self.fake, "embeddinggemma"), 1)
        self.assertEqual(self.index.stats("embeddinggemma").pending, 0)

    def test_vectors_persist_after_reopening_database(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        reopened = SemanticKnowledgeIndex(KnowledgeStore(self.directory))
        self.assertEqual(reopened.stats("embeddinggemma").indexed, 3)
        self.assertEqual(
            reopened.semantic_search("flora reference", self.fake,
                                     "embeddinggemma", limit=1)[0].title,
            GARDEN.title
        )

    def test_semantic_query_finds_paraphrase_without_literal_overlap(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        self.assertEqual(self.store.search("flora reference"), []) 
        hits = self.index.semantic_search("flora reference", self.fake,
                                          "embeddinggemma", limit=1)
        self.assertEqual(hits[0].title, GARDEN.title)

    def test_semantic_does_not_use_model_when_no_index_exists(self):
        hits = self.index.semantic_search("flora reference", self.fake,
                                          "embeddinggemma")
        self.assertEqual(hits, [])
        self.assertEqual(self.fake.calls, [])

    def test_hybrid_preserves_original_title_over_sequel(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        hits = self.index.hybrid_search("Garden Archive", self.fake,
                                       "embeddinggemma", limit=2)
        self.assertEqual(hits[0].title, GARDEN.title)

    def test_named_subject_rejects_unrelated_high_similarity_result(self):
        # The fake embeddings deliberately make the unrelated sequel almost
        # as similar as the named topic. Hybrid must not trust cosine alone.
        self.index.index_pending(self.fake, "embeddinggemma")
        broad = self.index.semantic_search(
            "Star Lantern", self.fake, "embeddinggemma", limit=3
        )
        self.assertIn(SEQUEL.title, [hit.title for hit in broad])
        narrow = self.index.hybrid_search(
            "Star Lantern", self.fake, "embeddinggemma", limit=3
        )
        self.assertEqual([hit.title for hit in narrow], [STAR.title])

    def test_natural_language_entity_question_rejects_other_topic(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        result = self.index.hybrid_search(
            "apa itu Star Lantern", self.fake, "embeddinggemma", limit=3
        )
        self.assertEqual([hit.title for hit in result], [STAR.title])

    def test_paraphrase_without_lexical_anchor_still_uses_semantic(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        self.assertEqual(self.store.search("flora reference"), [])
        hits = self.index.hybrid_search(
            "flora reference", self.fake, "embeddinggemma", limit=3
        )
        self.assertTrue(hits)
        self.assertEqual(hits[0].title, GARDEN.title)

    def test_named_related_title_is_still_searchable(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        hits = self.index.hybrid_search(
            "Garden Archive Sequel", self.fake, "embeddinggemma", limit=3
        )
        self.assertEqual(hits[0].title, SEQUEL.title)

    def test_cross_topic_results_not_passed_into_local_qwen_context(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_semantic_enabled=True,
            knowledge_retrieval_mode="hybrid", embed_model="embeddinggemma",
        )
        context = knowledge_context(settings, "Star Lantern", self.fake)
        self.assertIn("Star Lantern", context)
        self.assertNotIn("Garden Archive", context)
        self.assertNotIn("Sequel", context)
        self.assertEqual(self.store.stats()["items"], 3)

    def test_invalid_vectors_are_atomic_and_never_partially_saved(self):
        for vectors in (
            [[1, 0, 0], [1, 0], [1, 0, 0]],
            [[0, 0, 0], [1, 0, 0], [1, 0, 0]],
            [[float("nan"), 1, 0], [1, 0, 0], [1, 0, 0]],
        ):
            with self.subTest(vectors=vectors):
                bad = Mock()
                bad.embed_many.return_value = vectors
                with self.assertRaises(ValueError):
                    self.index.index_pending(bad, "embeddinggemma")
                self.assertEqual(self.index.stats("embeddinggemma").indexed, 0)

    def test_model_specific_embeddings_never_mix(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        self.assertEqual(self.index.stats("other-model").indexed, 0)
        self.assertEqual(self.index.stats("other-model").pending, 3)
        self.assertEqual(self.index.index_pending(self.fake, "other-model"), 3)
        self.assertEqual(self.index.stats("embeddinggemma").indexed, 3)

    def test_reject_invalid_batch_size_and_bad_model(self):
        with self.assertRaises(ValueError):
            self.index.index_pending(self.fake, "embeddinggemma", limit=50)
        with self.assertRaises(ValueError):
            self.index.index_pending(self.fake, "../../bad model")
        self.assertEqual(self.fake.calls, [])

    def test_stale_vectors_stay_stale_in_hybrid(self):
        with self.store._connect() as db:
            db.execute("UPDATE knowledge_items SET fresh_until=0")
        self.index.index_pending(self.fake, "embeddinggemma")
        self.assertEqual(
            self.index.semantic_search("flora reference", self.fake,
                                       "embeddinggemma", include_stale=False),
            [],
        )
        self.assertEqual(
            self.index.hybrid_search("Garden Archive", self.fake,
                                      "embeddinggemma", include_stale=False),
            [],
        )

    def test_no_chat_query_is_persisted(self):
        self.index.index_pending(self.fake, "embeddinggemma")
        self.index.semantic_search("private botanical request", self.fake,
                                   "embeddinggemma")
        with self.store._connect() as db:
            rows = db.execute(
                "SELECT vector_json FROM knowledge_embeddings"
            ).fetchall()
        self.assertTrue(rows)
        self.assertNotIn("private botanical request", str(rows))


class KnowledgeCommandsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.store = KnowledgeStore(self.directory)
        self.store.add_sources([GARDEN, STAR])
        self.embedder = FakeLocalEmbedder()
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_semantic_enabled=True,
            knowledge_retrieval_mode="hybrid",
            embed_model="embeddinggemma",
        )

    def test_manual_index_command_local_and_no_web_permission(self):
        ai = Mock()
        ai.settings = self.settings
        ai.local = self.embedder
        output = io.StringIO()
        with patch("builtins.input") as approve, \
             patch("satou.cli.search_web") as web_api, \
             redirect_stdout(output):
            handle_command("/knowledge-index", ai)
        self.assertIn("Baru diindeks: 2", output.getvalue())
        approve.assert_not_called()
        web_api.assert_not_called()

    def test_index_disabled_never_calls_model(self):
        self.settings.knowledge_semantic_enabled = False
        self.assertIn("nonaktif", " ".join(
            knowledge_index(self.settings, self.embedder)
        ))
        self.assertEqual(self.embedder.calls, [])

    def test_offline_hybrid_search_and_rag_context(self):
        knowledge_index(self.settings, self.embedder)
        self.assertIn("Garden Archive", "\n".join(
            knowledge_search(self.settings, "flora reference", self.embedder)
        ))
        context = knowledge_context(self.settings, "flora reference", self.embedder)
        self.assertIn("REFERENSI WEB LOKAL", context)
        self.assertIn("https://example.org/garden", context)
        self.assertIn("Cuplikan:", context)
        self.assertNotIn("\\n", context)

    def test_fallback_to_lexical_if_local_model_unavailable(self):
        knowledge_index(self.settings, self.embedder)
        self.embedder.fail = True
        result = "\n".join(knowledge_search(
            self.settings, "Garden Archive", self.embedder
        ))
        self.assertIn("lexical fallback", result)
        self.assertIn(GARDEN.title, result)
        self.assertEqual(self.store.stats()["items"], 2)

    def test_no_indexed_data_does_not_call_ollama(self):
        output = "\n".join(knowledge_search(
            self.settings, "Garden Archive", self.embedder
        ))
        self.assertIn("lexical", output)
        self.assertEqual(self.embedder.calls, [])

    def test_legacy_lexical_mode_does_not_load_local_embedder(self):
        self.settings.knowledge_retrieval_mode = "lexical"
        self.assertIn("Garden Archive", "\n".join(
            knowledge_search(self.settings, "Garden Archive", self.embedder)
        ))
        self.assertEqual(self.embedder.calls, [])

    def test_invalid_manual_batch_gracefully_rejected(self):
        self.assertIn("Gagal", " ".join(
            knowledge_index(self.settings, self.embedder, limit=50)
        ))
        self.assertEqual(self.store.stats()["items"], 2)


class OllamaEmbeddingBatchTests(unittest.TestCase):
    def test_batch_posts_to_local_embed_endpoint_once(self):
        client = Ollama("http://127.0.0.1:11434")
        client._post = Mock(return_value={
            "embeddings": [[1.0, 0.0], [0.0, 1.0]]
        })
        vectors = client.embed_many("embeddinggemma", ["text one", "text two"])
        self.assertEqual(vectors, [[1.0, 0.0], [0.0, 1.0]])
        client._post.assert_called_once_with("/api/embed", {
            "model": "embeddinggemma",
            "input": ["text one", "text two"],
            "keep_alive": "30s",
        })

    def test_bad_batch_never_sends_request(self):
        client = Ollama("http://127.0.0.1:11434")
        client._post = Mock()
        with self.assertRaises(ValueError):
            client.embed_many("embeddinggemma", [])
        with self.assertRaises(ValueError):
            client.embed_many("embeddinggemma", ["x"] * 13)
        client._post.assert_not_called()

    def test_mismatched_ollama_batch_raises(self):
        client = Ollama("http://127.0.0.1:11434")
        client._post = Mock(return_value={"embeddings": [[1, 0]]})
        with self.assertRaises(ProviderError):
            client.embed_many("embeddinggemma", ["one", "two"])


if __name__ == "__main__":
    unittest.main()
