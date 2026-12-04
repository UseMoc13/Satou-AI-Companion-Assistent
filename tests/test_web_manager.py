"""v5.7 regressions: relevance, evidence verification, cache, and consented fallback."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.web_budget import SearchLedger
from satou.tools.web_manager import search_with_consent, usage_report
from satou.tools.web_relevance import relevant_web_results
from satou.tools.web_search import SearchError, SearchResult
from satou.tools.web_validation import validate_web_answer


STEAM = SearchResult(
    "ICEY on Steam", "https://store.steampowered.com/app/553640/ICEY",
    "ICEY is a 2D side-scrolling action game with an omnipresent narrator."
)
COMPANY = SearchResult(
    "Icey - Swedish web agency",
    "https://tavily.com/knowledge/company/icey",
    "Icey provides managed WordPress and hosting services in Stockholm."
)


class GenericRelevanceTests(unittest.TestCase):
    def test_game_query_keeps_steam_and_rejects_unrelated_company(self):
        result = relevant_web_results("Jelaskan apa itu game ICEY", [STEAM, COMPANY])
        self.assertEqual(result, [STEAM])

    def test_general_topic_overlap_filters_unrelated_source(self):
        good = SearchResult("Python database guide", "https://example.org/guide",
                            "Python sqlite3 connect example")
        bad = SearchResult("Recipe guide", "https://example.org/recipe",
                           "Cooking pasta instructions")
        self.assertEqual(
            relevant_web_results("Python database guide", [bad, good]), [good]
        )

    def test_generic_query_without_specific_terms_preserves_results(self):
        self.assertEqual(relevant_web_results("Rekomendasi game PC", [STEAM]), [STEAM])

    def test_fanon_noise_is_removed(self):
        bad = SearchResult("Fanfiction", "https://fanon.example.org/", "ICEY fan story")
        self.assertEqual(relevant_web_results("game ICEY", [bad]), [])


class EvidenceValidationTests(unittest.TestCase):
    def test_existing_numeric_claim_and_citation_preserved(self):
        answer = "ICEY released in 2016 [1]."
        results = [SearchResult("ICEY", "https://example.org/icey",
                                "Released in 2016 on Windows")]
        self.assertEqual(validate_web_answer(answer, results), answer)

    def test_unsupported_year_replaced_with_snippets(self):
        answer = "ICEY released in 2038 [1]."
        corrected = validate_web_answer(answer, [STEAM])
        self.assertNotIn("2038", corrected)
        self.assertIn("https://store.steampowered.com", corrected)

    def test_invalid_citation_replaced(self):
        corrected = validate_web_answer("ICEY is a game [9].", [STEAM])
        self.assertIn("tidak didukung", corrected)
        self.assertIn("[1]", corrected)

    def test_plain_answer_without_numbers_preserved(self):
        answer = "ICEY adalah game action 2D [1]."
        self.assertEqual(validate_web_answer(answer, [STEAM]), answer)


class CacheAndLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = SearchLedger(Path(self.temp.name))

    def test_cache_hit_and_provider_isolation(self):
        self.ledger.put("tavily", "ICEY PC", 4, "basic", [STEAM], 3600)
        self.assertEqual(self.ledger.get("tavily", "ICEY PC", 4, "basic"), [STEAM])
        self.assertIsNone(self.ledger.get("serpapi", "ICEY PC", 4, ""))

    def test_expired_cache_never_returned(self):
        with patch("satou.tools.web_budget.time.time", return_value=1000):
            self.ledger.put("tavily", "ICEY PC", 4, "basic", [STEAM], 1)
        with patch("satou.tools.web_budget.time.time", return_value=1003):
            self.assertIsNone(self.ledger.get("tavily", "ICEY PC", 4, "basic"))

    def test_request_ledger_is_aggregate_only(self):
        self.ledger.record_attempt("tavily", "basic")
        self.ledger.record_attempt("tavily", "advanced")
        self.assertEqual(self.ledger.usage("tavily"), (2, 3))
        db_bytes = self.ledger.path.read_bytes()
        self.assertNotIn(b"ICEY PC", db_bytes)
        self.assertNotIn(b"secret", db_bytes)


class WebManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = SimpleNamespace(
            data_dir=Path(self.temp.name), search_provider="tavily",
            tavily_api_key="top-secret-tavily", tavily_depth="basic",
            serpapi_key="top-secret-serpapi", google_search_api_key="",
            brave_search_api_key="", google_search_cx="",
            web_search_results=4, web_search_timeout=10,
            web_cache_enabled=False, web_cache_ttl=3600,
            web_relevance_filter=True, web_monthly_request_limit=0,
            web_fallback_provider="serpapi",
        )

    def test_fallback_needs_second_independent_consent(self):
        calls = []
        def approve(prompt):
            calls.append(prompt)
            return "YA" if len(calls) == 1 else "tidak"
        fn = Mock(side_effect=[SearchError("Tavily unavailable"), [STEAM]])
        output = io.StringIO()
        with redirect_stdout(output):
            data = search_with_consent("game ICEY", self.settings, search_fn=fn,
                                       approve=approve)
        self.assertEqual(data, [])
        self.assertEqual(fn.call_count, 1)
        self.assertEqual(len(calls), 2)
        self.assertIn("Provider cadangan", output.getvalue())
        self.assertNotIn("top-secret", output.getvalue())

    def test_two_approvals_allow_fallback_once(self):
        fn = Mock(side_effect=[SearchError("Tavily unavailable"), [STEAM]])
        answers = iter(["YA", "YA"])
        with redirect_stdout(io.StringIO()):
            result = search_with_consent(
                "game ICEY", self.settings, search_fn=fn,
                approve=lambda _: next(answers),
            )
        self.assertEqual(result, [STEAM])
        self.assertEqual(fn.call_count, 2)
        self.assertEqual(fn.call_args_list[1].kwargs["provider"], "serpapi")

    def test_primary_success_never_calls_fallback(self):
        fn = Mock(return_value=[STEAM])
        with redirect_stdout(io.StringIO()):
            data = search_with_consent(
                "game ICEY", self.settings, search_fn=fn,
                approve=lambda _: "YA",
            )
        self.assertEqual(data, [STEAM])
        fn.assert_called_once()

    def test_cache_skips_network_and_confirmation_on_repeat(self):
        self.settings.web_cache_enabled = True
        fn = Mock(return_value=[STEAM])
        with redirect_stdout(io.StringIO()):
            first = search_with_consent(
                "game ICEY", self.settings, search_fn=fn, approve=lambda _: "YA"
            )
            second = search_with_consent(
                "game ICEY", self.settings, search_fn=fn,
                approve=lambda _: self.fail("No network prompt expected for cached data")
            )
        self.assertEqual(first, second)
        fn.assert_called_once()

    def test_local_monthly_limit_prevents_api_call(self):
        self.settings.web_monthly_request_limit = 1
        self.settings.web_fallback_provider = "off"
        ledger = SearchLedger(self.settings.data_dir)
        ledger.record_attempt("tavily", "basic")
        fn = Mock()
        with redirect_stdout(io.StringIO()):
            result = search_with_consent(
                "game ICEY", self.settings, search_fn=fn,
                approve=lambda _: self.fail("No approval after limit"),
            )
        self.assertEqual(result, [])
        fn.assert_not_called()

    def test_usage_report_does_not_include_queries_or_keys(self):
        report = "\n".join(usage_report(self.settings))
        self.assertIn("tavily", report)
        self.assertNotIn("top-secret", report)

    def test_cli_usage_command_no_approval_or_network(self):
        ai = Mock()
        ai.settings = self.settings
        buf = io.StringIO()
        with patch("builtins.input") as approve, patch("satou.cli.search_web") as fn, \
             redirect_stdout(buf):
            handle_command("/search-usage", ai)
        approve.assert_not_called()
        fn.assert_not_called()
        self.assertIn("estimasi", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
