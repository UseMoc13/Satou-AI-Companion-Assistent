"""Generic source-ranking regressions for Satou v5.8.1.

Synthetic names deliberately avoid rules about real game titles.
No model calls, network access, or real SQLite user data.
"""
import tempfile
import unittest
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.tools.web_search import SearchResult


BASE = SearchResult(
    "Star Orchard",
    "https://example.org/star-orchard",
    "Star Orchard is a two-dimensional exploration adventure from Cedar Works."
)
STORE = SearchResult(
    "Star Orchard on Steam",
    "https://store.example.org/star-orchard",
    "The original Star Orchard game includes exploration and puzzles."
)
GUIDE = SearchResult(
    "A guide to Star Orchard",
    "https://example.org/guide",
    "Review of the original Star Orchard release and mechanics."
)
SEQUEL = SearchResult(
    "Star Orchard: Afterlight announced",
    "https://example.org/afterlight",
    "Star Orchard: Afterlight is a separate sequel launching later."
)
DLC = SearchResult(
    "Eclipse DLC for Star Orchard",
    "https://example.org/eclipse",
    "Eclipse is extra DLC content for Star Orchard, not the original game."
)


class LocalKnowledgeRankingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.store = KnowledgeStore(self.directory)
        self.store.add_sources([SEQUEL, DLC, GUIDE, STORE, BASE])

    def test_exact_title_is_promoted_above_related_products(self):
        hits = self.store.search("Star Orchard", limit=3)
        self.assertEqual(
            [h.title for h in hits],
            [BASE.title, STORE.title, GUIDE.title],
        )

    def test_natural_question_matches_original_topic(self):
        hits = self.store.search("apa itu game Star Orchard", limit=2)
        self.assertEqual([h.title for h in hits], [BASE.title, STORE.title])

    def test_explicit_sequel_title_still_retrieved(self):
        hits = self.store.search("Star Orchard Afterlight", limit=2)
        self.assertEqual(hits[0].title, SEQUEL.title)

    def test_related_evidence_remains_stored(self):
        self.store.search("Star Orchard")
        self.assertEqual(
            self.store.stats()["items"], 5,
            "A ranking change must not delete existing web evidence",
        )
        self.assertEqual(
            self.store.search("Eclipse DLC for Star Orchard", limit=1)[0].title,
            DLC.title,
        )

    def test_model_context_prefers_original_subject_evidence(self):
        context = self.store.context("Star Orchard", limit=2)
        self.assertIn("Star Orchard on Steam", context)
        self.assertIn("Star Orchard |", context)
        self.assertNotIn("Afterlight", context)
        self.assertNotIn("Eclipse DLC", context)


if __name__ == "__main__":
    unittest.main()
