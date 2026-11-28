"""H39-NE1E.0: read-only characterization of the existing memory boundaries.

Synthetic disposable SQLite only; no user's databases, cloud, LLM, camera,
microphone, filesystem browsing or tool actions. This is an architecture AUDIT
and deliberately does not change or authorize production retrieval.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from satou.core.assistant import Assistant
from satou.memory.character_context import CharacterContext
from satou.memory.store import MemoryStore
from satou.memory.suggestions import MemorySuggestions
from satou.memory.structured_memory import StructuredMemory


class MemoryArchitectureAuditTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        self.legacy = MemoryStore(folder / "satou.db", character_id="capri")
        self.curated = StructuredMemory(folder / "satou.db")
        self.character_context = CharacterContext(folder / "character_context.db")

        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            character_id="capri",
            companion_enabled=True,
            companion_memory=True,
            memory_retrieval_mode="contextual",
            memory_fact_limit=5,
            memory_fact_budget=700,
            profile=False,
        )
        self.ai.memory = self.legacy
        self.ai._structured_store = self.curated
        self.ai.history = []

    def test_legacy_and_curated_sources_are_independently_retrieved(self):
        """Expose current absence of global reconciliation, not endorse it."""
        self.legacy.remember_fact("user", "project", "Aurora tahap awal")
        self.curated.add(
            "shared", "capri", "project", "Aurora",
            "Aurora sekarang tahap kedua."
        )
        question = "Apa informasi tentang proyek Aurora?"
        legacy = self.ai._memory_context(question)
        curated = self.ai._structured_context(question, "chat")
        self.assertTrue(any("Aurora tahap awal" in item for item in legacy))
        self.assertTrue(any("Aurora sekarang tahap kedua" in item for item in curated))
        self.assertEqual(len(legacy + curated), len(legacy) + len(curated))
        # Future NE1E.1 should reconcile/label; current behavior is independent.

    def test_curated_experiences_remain_separate_for_each_character(self):
        self.curated.add(
            "character", "satou", "experience", "Latihan Satou",
            "Mengerjakan percobaan Python bersama Satou."
        )
        self.curated.add(
            "character", "capri", "experience", "Latihan Capri",
            "Mengerjakan percobaan Python bersama Capri."
        )
        satou = " ".join(self.curated.relevant("Pengalaman percobaan Python", "satou"))
        capri = " ".join(self.curated.relevant("Pengalaman percobaan Python", "capri"))
        self.assertIn("Latihan Satou", satou)
        self.assertNotIn("Latihan Capri", satou)
        self.assertIn("Latihan Capri", capri)
        self.assertNotIn("Latihan Satou", capri)

    def test_recent_character_dialogue_does_not_cross_character(self):
        for character in ("satou", "capri"):
            self.character_context.configure(character, True)
        self.assertTrue(self.character_context.append(
            "satou", "Kata pengujian safir.", "Baik, safir."
        ))
        self.assertTrue(self.character_context.append(
            "capri", "Kata pengujian nilam.", "Baik, nilam."
        ))
        satou = str(self.character_context.history("satou"))
        capri = str(self.character_context.history("capri"))
        self.assertIn("safir", satou)
        self.assertNotIn("nilam", satou)
        self.assertIn("nilam", capri)
        self.assertNotIn("safir", capri)

    def test_explicit_cloud_context_cannot_read_local_memory(self):
        # The original Assistant !cloud route never uploads local memory.
        # The managed Capri Groq route has a separate owner-controlled gateway.
        with patch.object(
            self.ai, "_memory_context",
            side_effect=AssertionError("local facts queried for cloud")
        ), patch.object(
            self.ai, "_structured_context",
            side_effect=AssertionError("curated facts queried for cloud")
        ):
            self.assertEqual(
                self.ai._model_turn_context("Apa ingatanmu tentang proyekku?", "cloud"),
                ([], [], "", False),
            )

    def test_pending_review_is_not_a_retrievable_fact(self):
        proposals = MemorySuggestions(self.legacy.path)
        ident = proposals.enqueue("capri", "Aku suka teh melati.")
        self.assertIsInstance(ident, int)
        self.assertTrue(proposals.pending("capri"))
        self.assertEqual(self.ai._memory_context("Apa kesukaan teh melatiku?"), [])
        self.assertEqual(self.ai._structured_context("Teh melati", "chat"), [])
        # A draft only becomes user-curated memory after explicit review.
        self.assertEqual(self.curated.list_entries("shared", "capri"), [])

    def test_memory_context_is_not_automatically_a_fact_write(self):
        self.legacy.remember_fact("user", "likes", "Hollow Knight")
        before = self.legacy.list_facts("user")
        self.assertTrue(self.ai._memory_context("Aku suka game apa?"))
        self.assertEqual(before, self.legacy.list_facts("user"))


if __name__ == "__main__":
    unittest.main()
