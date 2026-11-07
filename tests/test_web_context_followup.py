"""Regression tests for contextual search and conservative DLC release answers."""
import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.web_context import resolve_search_context
from satou.tools.web_grounding import guard_research_answer, should_offer_web_search
from satou.tools.web_intent import filter_web_results
from satou.tools.web_validation import validate_web_answer
from satou.tools.web_manager import search_with_consent
from satou.tools.web_search import SearchResult


GENSHIN = SearchResult(
    "Genshin Banner Schedule November 2026",
    "https://example.org/genshin",
    "Genshin Impact operator banner November 2026")
ARKNIGHTS = SearchResult(
    "Arknights operator banner November 2026",
    "https://example.org/arknights",
    "Arknights next operator banner in November 2026")


class ContextSearchTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"role": "user", "content": "jelaskan game Arknights"},
            {"role": "assistant", "content": "Armored Core is a game."},
            {"role": "user", "content": "Arknight rilis di tahun berapa?"},
            {"role": "assistant", "content": "Genshin banners in 2026."},
        ]

    def test_banner_query_receives_previous_user_topic(self):
        query, subject = resolve_search_context(
            "Apa Banner operator selanjutnya di bulan november 2026?",
            self.history
        )
        self.assertEqual(subject, "Arknights")
        self.assertIn("Arknights", query)
        self.assertIn("november 2026", query)

    def test_release_year_question_is_offered_web_search(self):
        self.assertTrue(should_offer_web_search("Arknight rilis di tahun berapa?"))

    def test_no_history_does_not_guess_topic(self):
        self.assertEqual(
            resolve_search_context("Apa Banner operator selanjutnya?", []),
            ("Apa Banner operator selanjutnya?", "")
        )

    def test_mock_history_is_ignored_for_legacy_cli_tests(self):
        question = "kapan tanggal rilis Hollow Knight"
        self.assertEqual(resolve_search_context(question, Mock()), (question, ""))

    def test_previous_assistant_hallucination_not_imported(self):
        query, subject = resolve_search_context(
            "Apa Banner operator selanjutnya?", self.history
        )
        self.assertNotIn("Armored Core", query)
        self.assertNotIn("Genshin", query)
        self.assertEqual(subject, "Arknights")

    def test_explicit_current_game_not_overridden(self):
        self.assertEqual(
            resolve_search_context("Kapan game Honkai Star Rail rilis?", self.history),
            ("Kapan game Honkai Star Rail rilis?", "")
        )

    def test_explicit_dlc_title_not_contaminated_by_previous_game(self):
        question = "kapan dlc hollow knight silksong rilis?"
        self.assertEqual(
            resolve_search_context(question, self.history),
            (question, ""),
        )

    def test_explicit_new_game_title_does_not_inherit_previous_game(self):
        for question in (
            "apa itu Hollow Knight",
            "tanggal rilis Hollow Knight",
            "kapan Hollow Knight rilis?",
            "apa itu hollow knight",
            "apa itu game Hollow Knight",
            "Arknights: Endfield rilis tahun berapa?",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    resolve_search_context(question, self.history),
                    (question, ""),
                )

    def test_generic_new_topic_does_not_inherit_game_history(self):
        for question in (
            "apa itu PostgreSQL",
            "jelaskan bahasa Python",
            "kapan rilis Genshin?",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    resolve_search_context(question, self.history),
                    (question, ""),
                )

    def test_anaphoric_followup_still_receives_previous_game(self):
        question, subject = resolve_search_context(
            "kapan tanggal rilisnya?", self.history
        )
        self.assertEqual(subject, "Arknights")
        self.assertIn("Arknights", question)

    def test_cli_new_topic_does_not_leak_into_approved_query(self):
        ai = Mock()
        ai.history = self.history
        ai.settings = SimpleNamespace(
            web_search_mode="manual", search_provider="tavily",
            tavily_api_key="secret", tavily_depth="basic",
            web_fallback_provider="off", web_cache_enabled=False,
            web_relevance_filter=True, web_monthly_request_limit=0,
            web_search_results=4, web_search_timeout=10, web_cache_ttl=3600,
        )
        output = io.StringIO()
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.search_web") as fetch, redirect_stdout(output):
            handle_command("/research apa itu Hollow Knight", ai)
        self.assertIn("kueri: apa itu Hollow Knight", output.getvalue())
        self.assertNotIn("Arknights", output.getvalue())
        fetch.assert_not_called()

    def test_previous_game_title_extraction_stops_before_prose(self):
        q, subject = resolve_search_context(
            "Apa banner berikutnya?",
            [{"role": "user", "content": "Game Arknights adalah strategi"}]
        )
        self.assertEqual(subject, "Arknights")
        self.assertEqual(q, "Apa banner berikutnya? Arknights")

    def test_wrong_topic_sources_never_reach_qwen(self):
        settings = SimpleNamespace(
            search_provider="tavily", tavily_api_key="secret", tavily_depth="basic",
            web_fallback_provider="off", web_cache_enabled=False,
            web_relevance_filter=True, web_monthly_request_limit=0,
            web_search_results=4, web_search_timeout=10, web_cache_ttl=3600,
        )
        fn = Mock(return_value=[GENSHIN])
        with redirect_stdout(io.StringIO()):
            result = search_with_consent(
                "Apa Banner operator selanjutnya di bulan november 2026? Arknights",
                settings, search_fn=fn, approve=lambda _: "YA",
                required_entity="Arknights",
            )
        self.assertEqual(result, [])
        fn.assert_called_once()

    def test_right_topic_source_survives(self):
        settings = SimpleNamespace(
            search_provider="tavily", tavily_api_key="secret", tavily_depth="basic",
            web_fallback_provider="off", web_cache_enabled=False,
            web_relevance_filter=True, web_monthly_request_limit=0,
            web_search_results=4, web_search_timeout=10, web_cache_ttl=3600,
        )
        with redirect_stdout(io.StringIO()):
            result = search_with_consent(
                "Apa Banner operator selanjutnya november 2026? Arknights",
                settings, search_fn=Mock(return_value=[GENSHIN, ARKNIGHTS]),
                approve=lambda _: "YA", required_entity="Arknights",
            )
        self.assertEqual(result, [ARKNIGHTS])

    def test_cli_prints_expanded_query_before_consent(self):
        ai = Mock()
        ai.history = self.history
        ai.settings = SimpleNamespace(
            web_search_mode="manual", search_provider="tavily",
            tavily_api_key="secret", tavily_depth="basic",
            web_fallback_provider="off", web_cache_enabled=False,
            web_relevance_filter=True, web_monthly_request_limit=0,
            web_search_results=4, web_search_timeout=10, web_cache_ttl=3600,
        )
        out = io.StringIO()
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.search_web") as fn, redirect_stdout(out):
            handle_command("/research Apa Banner operator selanjutnya November 2026?", ai)
        self.assertIn("Arknights", out.getvalue())
        fn.assert_not_called()


class MixedGameSearchTests(unittest.TestCase):
    def test_original_arknights_release_ignores_endfield(self):
        endfield = SearchResult(
            "Arknights: Endfield Sets Jan. 22, 2026 Global Launch",
            "https://example.org/endfield",
            "Arknights Endfield releases on January 22, 2026 for PC and PS5",
        )
        original = SearchResult(
            "Arknights - Wikipedia",
            "https://example.org/arknights",
            "Arknights released on 1 May 2019 in China and 16 January 2020 globally.",
        )
        self.assertEqual(
            filter_web_results("Kapan tanggal rilis arknights?", [endfield, original]),
            [original],
        )

    def test_explicit_endfield_request_keeps_endfield(self):
        endfield = SearchResult(
            "Arknights: Endfield",
            "https://example.org/endfield",
            "Endfield launch date January 2026",
        )
        self.assertEqual(
            filter_web_results("kapan Arknights Endfield rilis?", [endfield]),
            [endfield],
        )

    def test_banner_query_drops_endfield_results(self):
        endfield = SearchResult(
            "Arknights Endfield banner schedule",
            "https://example.org/endfield",
            "Next Endfield weapon banner November 2026",
        )
        original = SearchResult(
            "Arknights upcoming headhunting banners",
            "https://example.org/arknights",
            "Arknights Joint Operation banner November 2026",
        )
        self.assertEqual(
            filter_web_results("Arknights banner operator november 2026", [endfield, original]),
            [original],
        )

    def test_release_followup_suffix_excludes_unrequested_sequel(self):
        from satou.tools.web_intent import prepare_web_query
        source = SearchResult(
            "Hollow Knight - original",
            "https://example.org/hollow",
            "Hollow Knight released February 24, 2017 for Windows."
        )
        sequel = SearchResult(
            "Hollow Knight: Silksong",
            "https://example.org/silksong",
            "Silksong was released in 2025."
        )
        followup = "kapan tanggal rilisnya? Hollow Knight"
        self.assertIn("-Silksong", prepare_web_query(followup))
        self.assertEqual(filter_web_results(followup, [sequel, source]), [source])

    def test_banner_dates_in_different_notation_are_not_flagged(self):
        results = [SearchResult(
            "Arknights headhunting",
            "https://example.org/arknights",
            "Joint Operation #24 CN date: 2026/11/15 - 2026/11/29",
        )]
        answer = "Joint Operation #24 berlangsung 15-29 November 2026 [1]."
        self.assertEqual(validate_web_answer(answer, results), answer)


class DlcResearchGuardTests(unittest.TestCase):
    def test_tbc_dlc_date_blocks_game_and_soundtrack_hallucinations(self):
        source = SearchResult(
            "Sea of Sorrow Expansion - Silksong",
            "https://example.org/sea-of-sorrow",
            "Silksong launched in 2025. Sea of Sorrow DLC is set to release in 2026. "
            "Confirmed Release Year: 2026 Release Date: TBC"
        )
        soundtrack = SearchResult(
            "Silksong soundtrack DLC on Steam",
            "https://example.org/soundtrack",
            "Release date: 4 Sep, 2025, 53 orchestral tracks."
        )
        fixed = guard_research_answer(
            "kapan dlc hollow knight silksong rilis?",
            [source, soundtrack],
            "The DLC launches September 4, 2025.",
        )
        self.assertIn("TBC", fixed)
        self.assertIn("2026", fixed)
        self.assertNotIn("September 4, 2025", fixed)
        self.assertIn("https://example.org/sea-of-sorrow", fixed)


if __name__ == "__main__":
    unittest.main()
