"""v5.7.5 regressions: generic-title spin-off noise and safe cache status."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.web_budget import SearchLedger
from satou.tools.web_intent import filter_web_results
from satou.tools.web_manager import cache_report
from satou.tools.web_search import SearchResult


ORIGINAL = SearchResult(
    "Arknights - Wikipedia",
    "https://example.org/arknights",
    "Arknights released on May 1, 2019 in China. Its spin-off Arknights: Endfield launched later."
)
INSTAGRAM = SearchResult(
    "Instagram",
    "https://www.instagram.com/p/example",
    "Setelah lama dinanti, Gryphline mengumumkan Arknights: Endfield akan "
    "dirilis Januari 2026 pada PC, Android, iOS dan PlayStation."
)
GENERIC_REEL = SearchResult(
    "Instagram",
    "https://www.instagram.com/reel/example",
    "Arknights Endfield akan rilis tanggal 22 Januari 2026. "
    "Pengguna dapat melakukan pre-download game PC."
)


class SpinOffResultsTests(unittest.TestCase):
    def test_generic_instagram_endfield_sources_rejected_for_original(self):
        rows = filter_web_results(
            "kapan tanggal rilis arknights",
            [ORIGINAL, INSTAGRAM, GENERIC_REEL],
        )
        self.assertEqual(rows, [ORIGINAL])

    def test_original_game_source_can_mention_spinoff_in_passing(self):
        self.assertEqual(
            filter_web_results("tanggal rilis arknights", [ORIGINAL]),
            [ORIGINAL],
        )

    def test_explicit_endfield_question_keeps_generic_title_source(self):
        self.assertEqual(
            filter_web_results("kapan Arknights Endfield rilis?", [INSTAGRAM]),
            [INSTAGRAM],
        )

    def test_unrelated_question_keeps_existing_provider_results(self):
        self.assertEqual(
            filter_web_results("apa itu media sosial", [INSTAGRAM]),
            [INSTAGRAM],
        )


class CacheStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data_dir = Path(self.temp.name)
        self.settings = SimpleNamespace(
            data_dir=self.data_dir,
            web_cache_enabled=True,
            web_cache_ttl=3600,
            search_provider="tavily",
            tavily_api_key="should-not-be-shown",
        )

    def test_cache_stats_count_active_and_expired_without_file_lock(self):
        ledger = SearchLedger(self.data_dir)
        with patch("satou.tools.web_budget.time.time", return_value=1000):
            ledger.put("tavily", "private query 1", 4, "basic", [ORIGINAL], 40)
            ledger.put("tavily", "private query 2", 4, "basic", [ORIGINAL], 1)
        with patch("satou.tools.web_budget.time.time", return_value=1003):
            self.assertEqual(ledger.cache_stats(), (1, 1))
        # TemporaryDirectory cleanup in tearDown detects leaked SQLite locks.

    def test_disabled_cache_status_does_not_create_database(self):
        self.settings.web_cache_enabled = False
        self.assertFalse((self.data_dir / "satou_search.db").exists())
        report = "\n".join(cache_report(self.settings))
        self.assertIn("nonaktif", report)
        self.assertFalse((self.data_dir / "satou_search.db").exists())

    def test_enabled_cache_report_hides_stored_query_and_snippets(self):
        ledger = SearchLedger(self.data_dir)
        ledger.put("tavily", "private query", 4, "basic", [ORIGINAL], 3600)
        report = "\n".join(cache_report(self.settings))
        self.assertIn("Entri aktif: 1", report)
        self.assertIn("TTL konfigurasi: 3600", report)
        self.assertNotIn("private query", report)
        self.assertNotIn("Wikipedia", report)
        self.assertNotIn("should-not-be-shown", report)

    def test_cli_search_cache_is_read_only_and_needs_no_approval(self):
        ai = Mock()
        ai.settings = self.settings
        output = io.StringIO()
        with patch("builtins.input") as approve, \
             patch("satou.cli.search_web") as search, \
             redirect_stdout(output):
            self.assertTrue(handle_command("/search-cache", ai))
        self.assertIn("Cache pencarian lokal", output.getvalue())
        approve.assert_not_called()
        search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
