"""Satou v5.5 smart web routing: local decisions, explicit consent, no quota on denial."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import main
from satou.tools.web_router import needs_web_search
from satou.tools.web_search import SearchResult


class LocalRouterTests(unittest.TestCase):
    def setUp(self):
        self.local = Mock()

    def test_explicit_fresh_question_is_deterministic_no_model_request(self):
        self.assertTrue(needs_web_search(self.local, "qwen3.5:2b", "Tanggal rilis game terbaru"))
        self.local._post.assert_not_called()

    def test_chat_greeting_does_not_call_model(self):
        self.assertFalse(needs_web_search(self.local, "qwen3.5:2b", "Halo"))
        self.local._post.assert_not_called()

    def test_true_response_is_a_suggestion_only(self):
        self.local._post.return_value = {"message": {"content": '{"needs_web":true}'}}
        self.assertTrue(needs_web_search(self.local, "qwen3.5:2b",
                                         "Rekomendasikan game PC sejenis Ori"))
        endpoint, options = self.local._post.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertFalse(options["stream"])
        self.assertFalse(options["think"])
        self.assertEqual(options["format"]["required"], ["needs_web"])
        self.assertNotIn("tools", options)

    def test_false_response_goes_to_normal_chat(self):
        self.local._post.return_value = {"message": {"content": '{"needs_web":false}'}}
        self.assertFalse(needs_web_search(self.local, "qwen3.5:2b", "Apa fungsi class Python?"))

    def test_model_cannot_add_approval_or_commands(self):
        for payload in (
            '{"needs_web":true,"approved":true}',
            '{"tool":"search","needs_web":true}',
            'not json',
            '{"needs_web":"true"}',
        ):
            self.local._post.return_value = {"message": {"content": payload}}
            self.assertFalse(needs_web_search(self.local, "qwen3.5:2b",
                                              "Jelaskan perusahaan ini?"))

    def test_model_error_fails_closed(self):
        self.local._post.side_effect = RuntimeError("offline")
        self.assertFalse(needs_web_search(self.local, "qwen3.5:2b",
                                          "Rekomendasi monitor gaming"))

    def test_invalid_input_never_calls_model(self):
        self.assertFalse(needs_web_search(self.local, "qwen3.5:2b", "x"))
        self.assertFalse(needs_web_search(self.local, "qwen3.5:2b", "x" * 221))
        self.local._post.assert_not_called()


class SmartCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = SimpleNamespace(
            name="Satou", workspace=Path(self.tmp.name),
            web_search_mode="manual", web_router_mode="smart",
            search_provider="serpapi", serpapi_key="secret",
            web_search_results=4, web_search_timeout=10,
            chat_model="qwen3.5:2b", num_ctx=4096, keep_alive="30m",
        )
        self.ai = Mock()
        self.ai.settings = self.settings

    def _run(self, inputs):
        out = io.StringIO()
        with patch("sys.argv", ["satou"]), \
             patch("satou.cli.Settings", return_value=self.settings), \
             patch("satou.cli.Assistant", return_value=self.ai), \
             patch("builtins.input", side_effect=inputs), \
             redirect_stdout(out):
            main()
        return out.getvalue()

    def test_smart_research_denial_spends_no_quota(self):
        with patch("satou.cli.needs_web_search", return_value=True), \
             patch("satou.cli.search_web") as search:
            output = self._run(["Rekomendasi game PC mirip Hollow Knight", "tidak", "/exit"])
        search.assert_not_called()
        self.ai.reply.assert_not_called()
        self.assertIn("Pencarian dibatalkan", output)

    def test_smart_research_approval_runs_once(self):
        self.ai.reply_with_web.return_value = "Ori and the Blind Forest [1]"
        result = SearchResult("Ori", "https://example.org/ori", "Game PC")
        with patch("satou.cli.needs_web_search", return_value=True), \
             patch("satou.cli.search_web", return_value=[result]) as search:
            output = self._run(["Rekomendasikan game PC", "YA", "/exit"])
        search.assert_called_once()
        self.ai.reply_with_web.assert_called_once_with("Rekomendasikan game PC", [result])
        self.assertIn("[web+chat]", output)

    def test_no_suggestion_passes_through_to_local_chat(self):
        self.ai.reply.return_value = ("Halo!", "chat")
        with patch("satou.cli.needs_web_search", return_value=False), \
             patch("satou.cli.search_web") as search:
            output = self._run(["Jelaskan fotosintesis", "/exit"])
        search.assert_not_called()
        self.ai.reply.assert_called_once_with("Jelaskan fotosintesis")
        self.assertIn("Halo!", output)

    def test_search_disabled_skips_router(self):
        self.settings.web_search_mode = "off"
        self.ai.reply.return_value = ("Jawaban offline", "chat")
        with patch("satou.cli.needs_web_search") as router, \
             patch("satou.cli.search_web") as search:
            self._run(["Berita terbaru", "/exit"])
        router.assert_not_called()
        search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
