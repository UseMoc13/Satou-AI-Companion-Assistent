"""Offline checks for Satou's personal vocabulary; no model download required."""
import json
import tempfile
import unittest
from pathlib import Path

from satou.voice.vocabulary import (
    DEFAULT_PATH, alias_candidates, load_vocabulary,
    vocabulary_stats, whisper_hotwords,
)


class PersonalVocabularyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_vocabulary(DEFAULT_PATH)

    def test_broad_catalog(self):
        stats = vocabulary_stats(self.data)
        self.assertGreaterEqual(stats["entries"], 500)
        self.assertGreaterEqual(stats["categories"], 8)
        self.assertIn("Hollow Knight", self.data["groups"]["games_and_platforms"])
        self.assertIn("PostgreSQL", self.data["groups"]["database_and_infrastructure"])
        self.assertIn("Universitas Multimedia Nusantara", self.data["groups"]["research_and_university"])

    def test_hotwords_limited_and_pinned(self):
        words = whisper_hotwords(self.data)
        self.assertIn("Satou", words)
        self.assertIn("Arknights", words)
        self.assertLessEqual(len(words), 320)
        self.assertLessEqual(len(words.split(", ")), 16)
        self.assertNotIn("Counter Strike 2", words)

    def test_hotwords_reject_unlisted_and_duplicates(self):
        data = {"groups": {"x": ["Satou", "Python"]},
                "pinned_hotwords": ["Satou", "satou", "Unknown", "Python"]}
        self.assertEqual(whisper_hotwords(data), "Satou, Python")

    def test_context_is_required_for_seeded_alias(self):
        self.assertEqual(alias_candidates("It's a hollow night outside", self.data), [])
        found = alias_candidates("aku main hollow night tadi", self.data)
        self.assertTrue(any(c["canonical"] == "Hollow Knight" for c in found))

    def test_no_substring_or_auto_replacement(self):
        raw = "the ark nightlife is cool"
        self.assertEqual(alias_candidates(raw, self.data), [])
        self.assertEqual(raw, "the ark nightlife is cool")

    def test_missing_catalog_falls_back_safely(self):
        data = load_vocabulary(Path(tempfile.gettempdir()) / "satou_missing_vocabulary_file_82719.json")
        self.assertEqual(whisper_hotwords(data), "")

    def test_invalid_json_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.json"
            path.write_text("{bad", encoding="utf-8")
            self.assertEqual(whisper_hotwords(load_vocabulary(path)), "")


if __name__ == "__main__":
    unittest.main()
