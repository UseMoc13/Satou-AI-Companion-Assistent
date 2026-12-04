import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import validate_gui_chat, validate_gui_research
from satou.tools.web_manager import search_with_consent
from satou.tools.web_search import SearchError, SearchResult
from satou.voice.engine import VoiceEngine, VoicePhase


class DesktopResearchTests(unittest.TestCase):
    def test_research_packet_is_separate_and_binds_the_exact_query_and_provider(self):
        packet = {"version": 1, "type": "web.research", "request_id": "chat-1",
                  "payload": {"text": "game ICEY", "provider": "brave"}}
        self.assertEqual(validate_gui_research(json.dumps(packet)), ("chat-1", "game ICEY", "brave"))
        self.assertIsNone(validate_gui_chat(json.dumps(packet)))
        for text, provider in [("game  ICEY", "brave"), ("/research ICEY", "brave"), ("ICEY", "other")]:
            with self.subTest(text=text, provider=provider):
                packet["payload"] = {"text": text, "provider": provider}
                self.assertIsNone(validate_gui_research(json.dumps(packet)))

    def test_previewed_query_is_never_rewritten_or_sent_to_the_fallback(self):
        search = Mock(side_effect=SearchError("Synthetic provider error"))
        settings = SimpleNamespace(search_provider="brave", brave_search_api_key="test",
                                   web_fallback_provider="tavily", tavily_api_key="test")
        approve = Mock(return_value="")
        result = search_with_consent("game ICEY", settings, exact_query=True,
                                     search_fn=search, approve=approve, emit=Mock())
        self.assertEqual(result, [])
        search.assert_not_called()
        approve.return_value = "YA"
        result = search_with_consent("game ICEY", settings, exact_query=True,
                                     search_fn=search, approve=approve, emit=Mock())
        self.assertEqual(result, [])
        search.assert_called_once_with("game ICEY", api_key="test", count=4, timeout=10)

    def test_only_an_enabled_assistant_and_matching_bridge_provider_can_start_research(self):
        feed = Mock()
        settings = SimpleNamespace(assistant_enabled=False, web_search_mode="manual", search_provider="brave")
        assistant = Mock(settings=settings)
        engine = VoiceEngine(assistant, visual_feed=feed)
        source = SearchResult("Judul", "https://example.org/source", "Cuplikan sintetis")
        with patch("satou.tools.web_manager.search_with_consent", return_value=[source]) as search:
            unbound_feed = Mock()
            engine._handle("gui_research", ("chat-0", "game ICEY", "brave", unbound_feed))
            unbound_feed.publish_result.assert_not_called()
            engine._handle("gui_research", ("chat-1", "game ICEY", "brave", feed))
            settings.assistant_enabled = True
            engine._handle("gui_research", ("chat-2", "game ICEY", "tavily", feed))
            search.assert_not_called()
            self.assertIsNone(engine._worker)
            assistant.reply_with_web.return_value = "Jawaban dari sumber."
            engine._handle("gui_research", ("chat-3", "game ICEY", "brave", feed))
            engine._worker.join(3)
            self.assertFalse(engine._worker.is_alive())
            search.assert_called_once()
            self.assertTrue(search.call_args.kwargs["exact_query"])
            self.assertEqual(search.call_args.kwargs["approve"]("allow?"), "YA")
            self.assertEqual(feed.publish_result.call_args.args[0], "chat-3")
            self.assertIn(source.url, feed.publish_result.call_args.args[1])
            self.assertFalse(feed.publish_result.call_args.kwargs.get("error", False))
            action, payload = engine.events.get_nowait()
            engine._handle(action, payload)
            self.assertEqual(engine.phase, VoicePhase.IDLE)
