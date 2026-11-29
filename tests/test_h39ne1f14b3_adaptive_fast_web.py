"""H39-NE1F14B.3 — fast, adaptive web use and short-lived follow-ups.

Everything here runs in ordinary Windows PowerShell using Python unittest.
No live Tavily, Groq, Ollama, TTS, SQLite, memory, or external networking.
"""
from queue import Queue
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.tools.web_search import SearchResult
from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat, WebReply
from satou.tools.capri_web_policy_h39ne1f14a import plan_capri_web_search


class AdaptiveFastWebTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            character_id="capri", capri_web_search_mode="ask_first",
            search_provider="tavily", tavily_api_key="test-api-key",
            web_search_results=4, web_search_timeout=10,
            assistant_enabled=True,
        )
        self.chat = CapriWebChat()
        self.cancel = Event()
        self.search = Mock(return_value=[
            SearchResult("Python.org", "https://www.python.org/",
                         "Latest: Python 3.15.2"),
            SearchResult("Python download", "https://www.python.org/downloads/",
                         "Python language downloads"),
        ])

    def turn(self, text, ident="chat-fast0001"):
        return self.chat.reply(
            self.settings, ident, text, self.cancel, search=self.search)

    def test_general_knowledge_reaches_normal_model_without_web_or_consent(self):
        for q in ("Apa itu Python?", "Jelaskan konsep dasar Python",
                  "Menurutmu Python sulit dipelajari?", "halo",
                  "Bagaimana cara kerja PostgreSQL?"):
            with self.subTest(q=q):
                self.assertIsNone(self.turn(q))
        self.search.assert_not_called()
        self.assertIsNone(self.chat.pending)

    def test_ask_first_uses_one_short_offer_and_no_http_until_approved(self):
        offer = self.turn("Versi Python terbaru sekarang apa?")
        self.assertIsInstance(offer, WebReply)
        self.assertIsNotNone(self.chat.pending)
        self.assertLessEqual(len(offer.spoken), 120)
        self.search.assert_not_called()
        answer = self.turn("Ya, cari", "chat-fast0002")
        self.assertIn("Python 3.15.2", answer.spoken)
        self.assertNotIn("https://", answer.spoken)
        self.assertLessEqual(str(answer).count("https://"), 2)
        self.search.assert_called_once()
        self.assertIsNone(self.chat.pending)

    def test_followup_hasilnya_reuses_public_answer_without_new_search(self):
        self.settings.capri_web_search_mode = "automatic"
        first = self.turn("Versi Python terbaru sekarang apa?")
        follow = self.turn("hasilnya?", "chat-fast0002")
        self.assertIn("3.15.2", follow.spoken)
        self.assertEqual(follow.spoken, first.spoken)
        self.assertNotIn("Sumber resmi:", str(follow))
        self.assertEqual(self.search.call_count, 1)
        sources = self.turn("sumbernya?", "chat-fast0003")
        self.assertIn("python.org", str(sources))
        self.assertNotIn("https://", sources.spoken)
        self.assertEqual(self.search.call_count, 1)

    def test_repeat_same_query_reuses_answer_but_explicit_refreshes(self):
        self.settings.capri_web_search_mode = "automatic"
        self.turn("Versi Python terbaru sekarang apa?")
        repeat = self.turn("Versi Python terbaru sekarang apa?")
        self.assertIn("3.15.2", repeat.spoken)
        self.assertEqual(self.search.call_count, 1)
        refreshed = self.turn("Cari di internet versi Python terbaru")
        self.assertIn("3.15.2", refreshed.spoken)
        self.assertEqual(self.search.call_count, 2)

    def test_automatic_explicit_public_search_needs_no_second_confirmation(self):
        self.settings.capri_web_search_mode = "automatic"
        decision = plan_capri_web_search(
            self.settings, "Cari di internet versi Python terbaru",
            capability_ready=True)
        self.assertEqual(decision.action, "execute_when_ready")
        result = self.turn("Cari di internet versi Python terbaru")
        self.assertIn("3.15.2", result.spoken)
        self.assertIsNone(self.chat.pending)
        self.search.assert_called_once()

    def test_manual_and_off_never_auto_search(self):
        self.settings.capri_web_search_mode = "manual"
        self.assertIsNone(self.turn("Versi Python terbaru sekarang apa?"))
        self.search.assert_not_called()
        requested = self.turn("Cari di internet versi Python terbaru")
        self.assertIn("3.15.2", requested.spoken)
        self.assertIsNone(self.chat.pending)
        self.search.assert_called_once()
        self.chat.clear_context()
        self.settings.capri_web_search_mode = "off"
        off_reply = self.turn("Cari di internet versi Python terbaru")
        self.assertIn("dimatikan", off_reply.spoken)
        self.assertIsNone(self.chat.pending)
        self.search.assert_called_once()

    def test_declined_search_does_not_nag_same_topic(self):
        with patch("satou.tools.capri_web_chat_h39ne1f14b.time.monotonic",
                   return_value=100.0):
            self.turn("Versi Python terbaru sekarang apa?")
            declined = self.turn("Tidak dulu")
            self.assertIn("dibatalkan", declined)
            second = self.turn("Versi Python terbaru sekarang apa?")
            self.assertIn("tanpa pencarian", second.spoken)
            self.assertIsNone(self.chat.pending)
            self.search.assert_not_called()
            new_explicit_request = self.turn("Cari di internet versi Python terbaru")
            self.assertIn("3.15.2", new_explicit_request.spoken)
            self.assertIsNone(self.chat.pending)
            self.search.assert_called_once()

    def test_decline_cooldown_expires_then_new_offer_is_allowed(self):
        question = "Versi Python terbaru sekarang apa?"
        with patch("satou.tools.capri_web_chat_h39ne1f14b.time.monotonic",
                   return_value=100.0):
            self.assertIsNotNone(self.turn(question))
            self.assertIn("dibatalkan", self.turn("Tidak dulu"))
            suppressed = self.turn(question)
            self.assertIn("tanpa pencarian", suppressed.spoken)
            self.assertIsNone(self.chat.pending)
        with patch("satou.tools.capri_web_chat_h39ne1f14b.time.monotonic",
                   return_value=401.0):
            offer = self.turn(question)
            self.assertIsNotNone(offer)
            self.assertTrue(offer.spoken.endswith("?"))
            self.assertIsNotNone(self.chat.pending)
        self.search.assert_not_called()

    def test_new_unrelated_turn_clears_web_context(self):
        self.settings.capri_web_search_mode = "automatic"
        self.turn("Versi Python terbaru sekarang apa?")
        self.assertIsNotNone(self.chat.recent)
        self.assertIsNone(self.turn("Apa itu Python?"))
        self.assertIsNone(self.chat.recent)
        self.assertIsNone(self.turn("hasilnya?"))
        self.search.assert_called_once()

    def test_stale_followup_local_clarification_not_model_hallucination(self):
        self.settings.capri_web_search_mode = "automatic"
        with patch("satou.tools.capri_web_chat_h39ne1f14b.time.monotonic",
                   return_value=100.0):
            self.turn("Versi Python terbaru sekarang apa?")
        with patch("satou.tools.capri_web_chat_h39ne1f14b.time.monotonic",
                   return_value=401.0):
            reply = self.turn("hasilnya?")
        self.assertIn("kedaluwarsa", reply.spoken)
        self.assertNotIn("3.15.2", reply.spoken)
        self.search.assert_called_once()

    def test_private_scope_and_switch_revoke_transient_state(self):
        self.settings.capri_web_search_mode = "automatic"
        denied = self.turn("Cek internet versi Python di laptopku")
        self.assertIn("pribadi atau perangkat", denied.spoken)
        self.search.assert_not_called()
        self.turn("Versi Python terbaru sekarang apa?")
        self.assertIsNotNone(self.chat.recent)
        self.chat.clear_context()
        self.assertIsNone(self.chat.recent)
        self.assertIsNone(self.chat.pending)
        self.assertIsNone(self.chat.declined)

    def test_local_persona_discourages_invented_projects_and_fake_web(self):
        from satou.core.persona import system_prompt
        prompt = system_prompt(
            "Capri", character_id="", use_saved_style=False)
        self.assertIn("jangan menyelipkan cerita fiktif", prompt)
        self.assertIn("Bila fakta terbaru belum terverifikasi", prompt)
        self.assertIn("berpura-pura mencari web", prompt)

    def test_web_engine_does_not_start_qwen_rephrase_or_groq(self):
        from satou.voice.engine import VoiceEngine
        self.settings.capri_web_search_mode = "automatic"
        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine.events = Queue()
        engine._visual_feed = Mock()
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        engine.assistant = Mock()
        engine.assistant.local.chat.side_effect = AssertionError(
            "Web answer must not call local Qwen")
        engine._capri_web_chat = self.chat

        def reply_with_stub(settings, ident, text, cancel, **kwargs):
            return CapriWebChat.reply(
                self.chat, settings, ident, text, cancel,
                search=self.search, **kwargs)

        with patch.object(self.chat, "reply", side_effect=reply_with_stub):
            engine._process_gui_chat(
                "chat-fast0001", "Versi Python terbaru sekarang apa?",
                self.cancel, engine._visual_feed)
        engine.assistant.local.chat.assert_not_called()
        engine._speak_gui_answer.assert_called_once()
        self.assertTrue(engine._speak_gui_answer.call_args.kwargs["force_full"])
        self.assertNotIn(
            "https://", engine._speak_gui_answer.call_args.args[1])
        self.assertEqual(self.search.call_count, 1)
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))


if __name__ == "__main__":
    unittest.main()
