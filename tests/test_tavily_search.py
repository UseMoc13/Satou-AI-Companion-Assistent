"""Offline regression tests for Tavily search provider (v5.6)."""
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from satou.cli import handle_command
from satou.tools.web_search import SearchError, TAVILY_ENDPOINT, search_web


class FakeResponse:
    def __init__(self, payload):
        self.raw = json.dumps(payload).encode()
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return None
    def read(self, size):
        return self.raw


class TavilySearchTests(unittest.TestCase):
    def test_post_uses_authorization_header_not_url(self):
        payload = {"results": [
            {"title": "ICEY on Steam", "url": "https://store.steampowered.com/app/553640/",
             "content": "2D action PC game", "score": 0.97},
        ]}
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(payload)) as fn:
            rows = search_web("ICEY PC game", provider="tavily", api_key="very-private",
                              count=3, tavily_depth="basic")
        self.assertEqual(rows[0].title, "ICEY on Steam")
        self.assertEqual(rows[0].snippet, "2D action PC game")
        req = fn.call_args.args[0]
        self.assertEqual(req.full_url, TAVILY_ENDPOINT)
        self.assertNotIn("very-private", req.full_url)
        self.assertEqual(req.get_header("Authorization"), "Bearer very-private")
        self.assertEqual(req.get_method(), "POST")
        body = json.loads(req.data)
        self.assertEqual(body["search_depth"], "basic")
        self.assertEqual(body["max_results"], 3)
        self.assertFalse(body["include_answer"])
        self.assertFalse(body["include_raw_content"])

    def test_reject_insecure_and_malformed_results(self):
        response = {"results": [
            {"title": "Good", "url": "https://example.org", "content": "a" * 1000},
            {"title": "Bad", "url": "http://example.org", "content": "No"},
            {"title": "Malformed", "url": "https://example.com", "content": {"x": 1}},
        ]}
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(response)):
            rows = search_web("query", provider="tavily", api_key="secret")
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0].snippet), 550)

    def test_missing_key_skips_network(self):
        with patch("satou.tools.web_search.urlopen") as fn:
            with self.assertRaises(SearchError):
                search_web("query", provider="tavily", api_key="")
        fn.assert_not_called()

    def test_invalid_depth_skips_network(self):
        with patch("satou.tools.web_search.urlopen") as fn:
            with self.assertRaises(ValueError):
                search_web("query", provider="tavily", api_key="secret", tavily_depth="ultra")
        fn.assert_not_called()

    def test_advanced_depth_is_selectable(self):
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse({"results": []})) as fn:
            search_web("query", provider="tavily", api_key="secret", tavily_depth="advanced")
        self.assertEqual(json.loads(fn.call_args.args[0].data)["search_depth"], "advanced")

    def test_http_401_does_not_leak_api_key(self):
        with patch("satou.tools.web_search.urlopen", side_effect=HTTPError(
            TAVILY_ENDPOINT, 401, "key secret rejected", {}, None
        )):
            with self.assertRaises(SearchError) as ctx:
                search_web("query", provider="tavily", api_key="secret")
        self.assertNotIn("secret", str(ctx.exception))

    def test_http_429_reports_limit_without_leaking_key(self):
        with patch("satou.tools.web_search.urlopen", side_effect=HTTPError(
            TAVILY_ENDPOINT, 429, "rate limit secret", {}, None
        )):
            with self.assertRaises(SearchError) as ctx:
                search_web("query", provider="tavily", api_key="secret")
        self.assertIn("429", str(ctx.exception))
        self.assertNotIn("secret", str(ctx.exception))

    def test_invalid_response_rejected(self):
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(
            {"results": {"title": "not a list"}}
        )):
            with self.assertRaises(SearchError):
                search_web("query", provider="tavily", api_key="secret")

    def test_api_error_payload_sanitized(self):
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(
            {"error": "private secret should never print"}
        )):
            with self.assertRaises(SearchError) as ctx:
                search_web("query", provider="tavily", api_key="secret")
        self.assertNotIn("secret", str(ctx.exception))


class TavilyCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = Mock()
        self.ai.settings = SimpleNamespace(
            name="Satou", web_search_mode="manual", search_provider="tavily",
            tavily_api_key="private-secret", tavily_depth="basic",
            web_search_results=4, web_search_timeout=10,
        )

    def test_cli_denial_no_network(self):
        with patch("builtins.input", return_value="tidak"), \\
             patch("satou.cli.search_web") as fn, redirect_stdout(io.StringIO()):
            handle_command("/search situs python", self.ai)
        fn.assert_not_called()

    def test_cli_uses_tavily_and_basic_depth(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="YA"), \\
             patch("satou.cli.search_web", return_value=[]) as fn, redirect_stdout(output):
            handle_command("/search situs python", self.ai)
        self.assertEqual(fn.call_args.kwargs["provider"], "tavily")
        self.assertEqual(fn.call_args.kwargs["tavily_depth"], "basic")
        self.assertEqual(fn.call_args.kwargs["api_key"], "private-secret")
        self.assertNotIn("private-secret", output.getvalue())

    def test_missing_tavily_key_skips_approval(self):
        self.ai.settings.tavily_api_key = ""
        with patch("builtins.input") as approve, \\
             patch("satou.cli.search_web") as fn, redirect_stdout(io.StringIO()):
            handle_command("/research situs python", self.ai)
        approve.assert_not_called()
        fn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
