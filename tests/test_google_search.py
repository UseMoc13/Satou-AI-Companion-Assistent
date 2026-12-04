"""Offline verification of Google results via SerpApi and legacy Google Custom Search."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.web_search import (
    GOOGLE_LEGACY_ENDPOINT, SERPAPI_ENDPOINT, SearchError, search_web,
)


class FakeResponse:
    def __init__(self, payload):
        self.data = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, maximum):
        return self.data


class GoogleProvidersTests(unittest.TestCase):
    def test_serpapi_google_search_returns_organic_sources(self):
        response = {"organic_results": [
            {"title": "Hollow Knight", "link": "https://example.org/game",
             "snippet": "A metroidvania game"},
            {"title": "HTTP excluded", "link": "http://example.org/bad",
             "snippet": "Not HTTPS"},
        ]}
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(response)) as fetch:
            results = search_web("metroidvania PC", provider="serpapi",
                                 api_key="secret-key", count=2)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.org/game")
        url = fetch.call_args.args[0].full_url
        self.assertTrue(url.startswith(SERPAPI_ENDPOINT + "?"))
        self.assertIn("engine=google", url)
        self.assertIn("q=metroidvania+PC", url)

    def test_serpapi_error_message_does_not_expose_key(self):
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(
                {"error": "Invalid API key for secret123"})):
            with self.assertRaises(SearchError) as caught:
                search_web("Hollow Knight", provider="serpapi", api_key="secret123")
        self.assertNotIn("secret123", str(caught.exception))

    def test_google_legacy_needs_cx_and_key(self):
        with patch("satou.tools.web_search.urlopen") as fetch:
            with self.assertRaises(SearchError):
                search_web("Hollow Knight", provider="google_legacy", api_key="key")
        fetch.assert_not_called()

    def test_google_legacy_normalizes_items(self):
        with patch("satou.tools.web_search.urlopen", return_value=FakeResponse(
                {"items": [{"title": "Source", "link": "https://example.org/",
                            "snippet": "Information"}]})) as fetch:
            rows = search_web("search term", provider="google_legacy",
                              api_key="key", google_cx="engine-id")
        self.assertEqual(rows[0].snippet, "Information")
        self.assertTrue(fetch.call_args.args[0].full_url.startswith(GOOGLE_LEGACY_ENDPOINT))
        self.assertIn("cx=engine-id", fetch.call_args.args[0].full_url)

    def test_unknown_provider_fails_without_network(self):
        with patch("satou.tools.web_search.urlopen") as fetch:
            with self.assertRaises(ValueError):
                search_web("Hollow Knight", provider="none", api_key="key")
        fetch.assert_not_called()


class GoogleCommandsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(
                name="Satou", workspace=Path(self.temp.name),
                web_search_mode="manual", search_provider="serpapi",
                serpapi_key="private-key", brave_search_api_key="",
                google_search_api_key="", google_search_cx="",
                web_search_results=3, web_search_timeout=10,
            ),
            local=Mock(), memory=Mock(),
        )

    def test_serpapi_command_needs_approval(self):
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.search_web") as search, redirect_stdout(io.StringIO()):
            handle_command("/search Hollow Knight", self.ai)
        search.assert_not_called()

    def test_serpapi_uses_google_provider(self):
        with patch("builtins.input", return_value="YA"), \
             patch("satou.cli.search_web", return_value=[]) as search, \
             redirect_stdout(io.StringIO()):
            handle_command("/search Hollow Knight", self.ai)
        self.assertEqual(search.call_args.kwargs["provider"], "serpapi")
        self.assertEqual(search.call_args.kwargs["api_key"], "private-key")

    def test_google_legacy_requires_cx_before_approval(self):
        self.ai.settings.search_provider = "google_legacy"
        self.ai.settings.google_search_api_key = "google-key"
        with patch("builtins.input") as approve, \
             patch("satou.cli.search_web") as search, redirect_stdout(io.StringIO()):
            handle_command("/search Hollow Knight", self.ai)
        approve.assert_not_called()
        search.assert_not_called()

    def test_api_key_not_printed_in_console(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="YA"), \
             patch("satou.cli.search_web", return_value=[]), redirect_stdout(output):
            handle_command("/search Hollow Knight", self.ai)
        self.assertNotIn("private-key", output.getvalue())


if __name__ == "__main__":
    unittest.main()
