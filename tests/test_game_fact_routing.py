"""v5.7.3: natural release-question routing and hallucination-safe game intros."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import main
from satou.core.assistant import Assistant
from satou.tools.game_intro import game_intro_reply
from satou.tools.web_grounding import should_offer_web_search
from satou.tools.web_router import needs_web_search


class NaturalReleaseIntentTests(unittest.TestCase):
    def test_kapan_title_rilis_routes_to_web(self):
        for text in (
            "kapan arknights rilis?",
            "Kapan Hollow Knight Silksong rilis?",
            "kapan game Arknights dirilis?",
            "Arknights rilis tahun berapa?",
        ):
            with self.subTest(question=text):
                self.assertTrue(should_offer_web_search(text))

    def test_simple_recognition_is_not_forced_online(self):
        self.assertFalse(should_offer_web_search("apakah kamu mengetahui game Arknights"))

    def test_game_intro_skips_classifier(self):
        local = Mock()
        self.assertFalse(needs_web_search(
            local, "qwen3.5:2b", "apakah kamu mengetahui game Arknights"
        ))
        local._post.assert_not_called()

    def test_release_question_skips_llm_router(self):
        local = Mock()
        self.assertTrue(needs_web_search(local, "qwen3.5:2b", "kapan arknights rilis?"))
        local._post.assert_not_called()

    def test_denied_release_search_does_not_call_llm_or_api(self):
        settings = SimpleNamespace(
            name="Satou", workspace=Path(tempfile.gettempdir()),
            web_search_mode="manual", web_router_mode="smart",
            chat_model="qwen3.5:2b", num_ctx=4096, keep_alive="30m",
            search_provider="tavily", tavily_api_key="private-test-key",
            tavily_depth="basic", web_search_results=4, web_search_timeout=10,
            web_cache_enabled=False, web_fallback_provider="off",
        )
        ai = Mock()
        ai.settings = settings
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=settings), \
             patch("satou.cli.Assistant", return_value=ai), \
             patch("satou.cli.search_web") as search, \
             patch("builtins.input", side_effect=[
                 "kapan arknights rilis?", "tidak", "/exit"
             ]), patch("sys.argv", ["satou"]), redirect_stdout(output):
            main()
        self.assertIn("Pencarian internet via tavily", output.getvalue())
        self.assertIn("Pencarian dibatalkan", output.getvalue())
        search.assert_not_called()
        ai.reply.assert_not_called()


class SafeGameIntroductionTests(unittest.TestCase):
    def test_game_recognition_never_invents_developer_or_date(self):
        result = game_intro_reply("apakah kamu mengetahui game Arknights?")
        self.assertIn("Arknights", result)
        self.assertNotIn("Genshin", result)
        self.assertNotIn("Tencent", result)
        self.assertNotIn("2018", result)

    def test_other_fact_questions_are_not_intercepted(self):
        self.assertIsNone(game_intro_reply("kapan arknights rilis?"))
        self.assertIsNone(game_intro_reply("jelaskan gameplay game Arknights"))

    @staticmethod
    def _assistant():
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            name="Satou", enable_cloud=False,
            companion_memory=False, conversation_log=False,
        )
        ai.memory = Mock()
        ai.memory.search.return_value = []
        ai.local = Mock()
        ai.history = []
        return ai

    def test_text_game_intro_is_no_model_call(self):
        ai = self._assistant()
        answer, backend = ai.reply("apakah kamu mengetahui game Arknights")
        self.assertEqual(backend, "game-intro")
        self.assertIn("Arknights", answer)
        ai.local.chat.assert_not_called()

    def test_voice_stream_game_intro_is_no_model_call(self):
        ai = self._assistant()
        output = "".join(ai.reply_stream("apakah kamu mengetahui game Arknights"))
        self.assertIn("Arknights", output)
        self.assertEqual(ai.history[0]["role"], "user")
        ai.local.chat_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
