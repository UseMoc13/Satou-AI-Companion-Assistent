"""B.4: direct explanations, concise conclusions and explicit public web intent.

All tests are pure offline: mock search, no Tavily, Groq, Ollama, TTS or DB.
"""
import time
import unittest
from queue import Queue
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.capri_web_policy_h39ne1f14a import plan_capri_web_search
from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat
from satou.tools.web_search import SearchResult
from satou.voice.capri_guided_speech_h39ne1f7 import (
    extract_companion_conclusion, resolve_guided_speech, start_guided_speech,
)


class DirectAnswerWebTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            character_id="capri",
            capri_chat_speech_mode="guided",
            capri_web_search_mode="ask_first",
            assistant_enabled=True,
            search_provider="tavily",
            tavily_api_key="test-api-key",
            web_search_results=3,
            web_search_timeout=10,
        )
        self.chat = CapriWebChat()
        self.cancel = Event()
        self.search = Mock(return_value=[
            SearchResult(
                "Welcome to Python.org", "https://www.python.org/",
                "Latest: Python 3.15.2"),
            SearchResult(
                "Python Releases for Windows",
                "https://www.python.org/downloads/windows/",
                "Python releases for Windows"),
        ])

    def turn(self, text, *, source="chat", confirmed=False):
        return self.chat.reply(
            self.settings, "chat-direct001", text, self.cancel,
            source=source, transcript_confirmed=confirmed, search=self.search,
        )

    def test_short_explanations_do_not_open_guided_offer(self):
        answer = "Python adalah bahasa pemrograman. " * 24
        self.assertIsNone(start_guided_speech(
            self.settings, answer, now=10,
            user_text="Apa itu Python?"))
        self.assertIsNone(start_guided_speech(
            self.settings, answer, now=10))

    def test_explicit_long_explanation_is_spoken_directly(self):
        long_answer = "PostgreSQL punya banyak fitur. " * 100
        self.assertIsNone(start_guided_speech(
            self.settings, long_answer, now=10,
            user_text="Jelaskan PostgreSQL dengan detail"))

    def test_guided_still_available_for_truly_long_other_answers(self):
        answer = "Perbandingan opsi desain ini lengkap dan teknis. " * 60
        offered = start_guided_speech(
            self.settings, answer, now=10,
            user_text="Bagaimana menurutmu rencana ini?")
        self.assertIsNotNone(offered)
        spoken, session = offered
        self.assertIn("kesimpulannya", spoken)
        resolved = resolve_guided_speech(
            self.settings, session, "kesimpulannya", now=11)
        self.assertNotIn("Aku belum menulis", resolved.spoken)
        self.assertNotIn("Mau aku", resolved.spoken)
        self.assertIsNone(resolved.next_session)

    def test_guided_long_single_paragraph_does_not_read_raw_urls_or_code(self):
        paragraph = "Perbandingan opsi desain ini lengkap dan teknis. " * 60
        offered = start_guided_speech(
            self.settings, paragraph, now=10,
            user_text="Bagaimana menurutmu rencana ini?")
        self.assertIsNotNone(offered)
        choice = resolve_guided_speech(
            self.settings, offered[1], "opsi 3", now=11)
        self.assertTrue(choice.spoken.startswith("Perbandingan"))
        self.assertLessEqual(len(choice.spoken), 320)
        self.assertIsNone(choice.next_session)

        unsafe_html = ("https://example.com/privat?token=abc " * 70)
        self.assertIsNone(start_guided_speech(
            self.settings, unsafe_html, now=10,
            user_text="Bagaimana menurutmu rencana ini?"))
        code_block = ("`SELECT * FROM users WHERE id = 1` " * 70)
        self.assertIsNone(start_guided_speech(
            self.settings, code_block, now=10,
            user_text="Bagaimana menurutmu rencana ini?"))

    def test_conclusion_extracts_real_closing_sentence_no_meta(self):
        answer = ("Python adalah bahasa pemrograman.\n"
                  "- Bisa untuk web dan data.\n"
                  "Jadi, Python cocok untuk belajar pemrograman.")
        summarized = extract_companion_conclusion(answer)
        self.assertEqual(
            summarized, "Jadi, Python cocok untuk belajar pemrograman.")
        self.assertNotIn("poin pembukanya", summarized)

    def test_current_version_without_latest_word_requires_web_in_ask_first(self):
        decision = plan_capri_web_search(
            self.settings, "apa versi python sekarang?",
            capability_ready=True)
        self.assertEqual(decision.action, "ask")
        self.assertEqual(
            decision.public_query,
            "Python latest stable release official python.org")
        knowledge = plan_capri_web_search(
            self.settings, "Apa itu Python?",
            capability_ready=True)
        self.assertEqual(knowledge.action, "local")

    def test_explicit_typed_search_direct_without_second_offer(self):
        for mode in ("ask_first", "manual", "automatic"):
            with self.subTest(mode=mode):
                self.settings.capri_web_search_mode = mode
                self.chat.clear_context()
                self.search.reset_mock()
                out = self.turn("cari di internet versi python terbaru")
                self.assertIn("3.15.2", out.spoken)
                self.assertNotIn("Mau aku", out.spoken)
                self.assertIsNone(self.chat.pending)
                self.search.assert_called_once()
                self.assertEqual(
                    self.search.call_args.args[0],
                    "Python latest stable release official python.org")

    def test_implicit_weather_still_asks_and_does_not_dispatch(self):
        offered = self.turn("Cuaca hari ini di Tangerang?")
        self.assertTrue(offered.spoken.endswith("?"))
        self.assertIsNotNone(self.chat.pending)
        self.search.assert_not_called()

    def test_explicit_voice_only_after_transcript_confirmation(self):
        question = "cari di internet versi python terbaru"
        self.assertIsNone(self.turn(question, source="f9", confirmed=False))
        self.search.assert_not_called()
        result = self.turn(question, source="f9", confirmed=True)
        self.assertIn("3.15.2", result.spoken)
        self.search.assert_called_once()

    def test_voice_engine_requires_f8_before_direct_web_dispatch(self):
        from satou.voice.engine import VoiceEngine

        question = "cari di internet versi python terbaru"
        engine = object.__new__(VoiceEngine)
        self.settings.profile = False
        self.settings.voice_confirmation = True
        self.settings.stt_phrase_correction = False
        engine.settings = self.settings
        engine.events = Queue()
        engine._visual_feed = Mock()
        engine._transcribe = Mock(return_value=question)
        engine._capri_web_chat = self.chat
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()

        original_reply = self.chat.reply
        with patch.object(
            self.chat, "reply",
            side_effect=lambda *args, **kwargs: original_reply(
                *args, **kwargs, search=self.search),
        ):
            engine._process_turn(b"synthetic-mic", self.cancel)
            self.search.assert_not_called()
            self.assertEqual(
                engine.events.get_nowait(),
                ("confirm_required", question))
            self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))

            engine._process_turn(None, self.cancel, confirmed_text=question)

        self.search.assert_called_once()
        engine._speak_gui_answer.assert_called_once()
        self.assertNotIn(
            "https://", engine._speak_gui_answer.call_args.args[1])

    def test_unconfirmed_voice_never_consumes_prior_offer(self):
        self.turn("Versi Python terbaru sekarang apa?")
        self.assertIsNotNone(self.chat.pending)
        self.assertIsNone(self.turn("Ya, cari", source="f9", confirmed=False))
        self.search.assert_not_called()
        self.assertIsNotNone(self.chat.pending)

    def test_private_unsupported_and_off_never_send(self):
        for question in (
            "cari di internet versi Python di laptopku",
            "cari di internet jadwal konser Atlantis",
        ):
            with self.subTest(question=question):
                out = self.turn(question)
                self.assertIn("akan", out.spoken)
        self.search.assert_not_called()
        self.settings.capri_web_search_mode = "off"
        off = self.turn("cari di internet versi Python terbaru")
        self.assertIn("dimatikan", off.spoken)
        self.search.assert_not_called()

    def test_followup_explains_verified_python_version_not_false_denial(self):
        self.settings.capri_web_search_mode = "automatic"
        self.turn("Versi Python terbaru sekarang apa?")
        detail = self.turn("coba jelaskan lebih detail tentang Python 3.15.2")
        self.assertIn("Python 3.15.2", detail.spoken)
        self.assertIn("versi minor", detail.spoken)
        self.assertIn("belum memuat rincian fitur", detail.spoken)
        self.assertNotIn("belum pernah dirilis", detail.spoken)
        self.assertEqual(self.search.call_count, 1)

    def test_hasilnya_and_tidak_dulu_after_search_are_natural(self):
        self.settings.capri_web_search_mode = "automatic"
        initial = self.turn("Versi Python terbaru sekarang apa?")
        result = self.turn("hasilnya?")
        self.assertEqual(result.spoken, initial.spoken)
        self.assertNotIn("Sumber resmi:", result)
        no = self.turn("Tidak dulu")
        self.assertIn("nggak perlu cari lagi", no.spoken)
        self.assertEqual(self.search.call_count, 1)

    def test_recent_model_conclusion_can_skip_llm_in_engine(self):
        from satou.voice.engine import VoiceEngine

        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine.events = Queue()
        engine._visual_feed = Mock()
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        engine._capri_web_chat = self.chat
        engine._capri_recent_model_answer = (
            "Python bisa dipakai untuk web dan data. "
            "Jadi, Python adalah pilihan bagus untuk mulai belajar.",
            time.monotonic(),
        )
        engine._process_gui_chat(
            "chat-summary001", "kesimpulannya",
            self.cancel, engine._visual_feed,
        )
        published = engine._visual_feed.publish_result.call_args.args[1]
        self.assertIn("Jadi, Python", published)
        self.assertNotIn("Aku belum menulis", published)
        self.assertTrue(engine._speak_gui_answer.called)
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))


if __name__ == "__main__":
    unittest.main()
