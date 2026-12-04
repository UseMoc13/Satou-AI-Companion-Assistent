"""Regression tests for entity-accurate Google search intent (v5.5.1)."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.web_intent import filter_web_results, prepare_web_query
from satou.tools.web_search import SearchResult


class WebIntentTests(unittest.TestCase):
    def test_icey_is_a_game_not_developer(self):
        query = prepare_web_query("cari game ICEY di google")
        self.assertIn('"ICEY"', query)
        self.assertIn("Steam", query)
        self.assertNotIn("ICEY Games", query)

    def test_base_game_release_query_excludes_silksong(self):
        q = prepare_web_query("kapan tanggal rilis Hollow Knight")
        self.assertIn("original PC game", q)
        self.assertIn("-Silksong", q)

    def test_silksong_explicit_request_unchanged(self):
        q = "Tanggal rilis Hollow Knight Silksong DLC terbaru"
        self.assertEqual(prepare_web_query(q), q)

    def test_unrelated_query_unchanged(self):
        q = "Jelaskan fotosintesis"
        self.assertEqual(prepare_web_query(q), q)

    def test_filter_developer_noise(self):
        bad = SearchResult("ICEY Games", "https://example.org/dev", "Case Unboxer for Android")
        good = SearchResult("ICEY on Steam", "https://example.org/game", "ICEY action game for PC")
        self.assertEqual(
            filter_web_results("cari game ICEY di google", [bad, good]), [good]
        )

    def test_filter_silksong_for_original_game_release(self):
        bad = SearchResult("Hollow Knight Silksong", "https://example.org/sequel",
                           "Silksong releases September 4, 2025")
        good = SearchResult("Hollow Knight on Steam", "https://example.org/base",
                            "Released February 24, 2017")
        self.assertEqual(
            filter_web_results("kapan tanggal rilis Hollow Knight", [bad, good]), [good]
        )

    def test_reject_fanon_release_date_sources(self):
        fanon = SearchResult(
            "Hollow Knight (2017) | Video Games Fanon Wiki | Fandom",
            "https://videogames-fanon.fandom.com/wiki/Hollow_Knight_(2017)",
            "The Nintendo Switch version released 12 June 2018.",
        )
        self.assertEqual(
            filter_web_results("kapan tanggal rilis Hollow Knight", [fanon]), []
        )

    def test_reject_console_port_as_original_release_evidence(self):
        port = SearchResult(
            "Hollow Knight Switch release",
            "https://example.org/switch",
            "Nintendo Switch version released 12 June 2018.",
        )
        self.assertEqual(
            filter_web_results("kapan tanggal rilis Hollow Knight", [port]), []
        )

    def test_keep_explicit_pc_release_source(self):
        pc = SearchResult(
            "Hollow Knight Steam release",
            "https://store.steampowered.com/app/367520/Hollow_Knight/",
            "Hollow Knight released for Windows PC on February 24, 2017.",
        )
        self.assertEqual(
            filter_web_results("kapan tanggal rilis Hollow Knight", [pc]), [pc]
        )

    def test_explicit_silksong_keeps_sequel_results(self):
        result = SearchResult("Hollow Knight Silksong", "https://example.org/", "2025")
        self.assertEqual(
            filter_web_results("kapan tanggal rilis Hollow Knight Silksong", [result]),
            [result],
        )


class WebIntentCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = Mock()
        self.ai.settings = SimpleNamespace(
            name="Satou", workspace=Path(tempfile.gettempdir()),
            web_search_mode="manual", search_provider="serpapi",
            serpapi_key="secret", web_search_results=4, web_search_timeout=10,
        )

    def test_approval_shows_exact_refined_query(self):
        good = SearchResult("ICEY on Steam", "https://example.org/game", "PC action game")
        output = io.StringIO()
        with patch("builtins.input", return_value="YA"), \
             patch("satou.cli.search_web", return_value=[good]) as search, \
             redirect_stdout(output):
            handle_command("/research cari game ICEY di google", self.ai)
        self.assertIn('"ICEY" 2016 action game PC Steam', output.getvalue())
        self.assertIn('"ICEY"', search.call_args.args[0])
        self.ai.reply_with_web.assert_called_once_with(
            "cari game ICEY di google", [good]
        )

    def test_only_wrong_titles_never_reach_model(self):
        bad = SearchResult("Silksong release", "https://example.org/silksong",
                           "Hollow Knight Silksong releases September 4, 2025")
        output = io.StringIO()
        with patch("builtins.input", return_value="YA"), \
             patch("satou.cli.search_web", return_value=[bad]), \
             redirect_stdout(output):
            handle_command("/research kapan tanggal rilis Hollow Knight", self.ai)
        self.assertIn("Tidak ditemukan sumber", output.getvalue())
        self.ai.reply_with_web.assert_not_called()

    def test_denial_no_network_for_refined_query(self):
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.search_web") as search, redirect_stdout(io.StringIO()):
            handle_command("/search cari game ICEY di google", self.ai)
        search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
