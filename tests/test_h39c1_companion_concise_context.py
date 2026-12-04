"""C1 offline QA: Capri concision and public short-term context continuity.

No live LLM/Tavily, TTS, avatar, personal memory, file reads or network.
"""
import time
import unittest
from queue import Queue
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.core.capri_companion_compact_c1 import compact_companion_reply
from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat
from satou.tools.web_search import SearchResult


class CompanionConcisionTests(unittest.TestCase):
    def test_reported_review_removes_repeated_intro_and_keeps_judgment(self):
        user = "Kalau aplikasi berhasil dibuka sekali, berarti semua fiturnya siap rilis. Setuju nggak?"
        answer = "Tidak setuju. Uji itu hanya menunjukkan bahwa aplikasi bisa dibuka."
        intro = "Aku Capri, AI companion Indonesia.\n"
        self.assertEqual(compact_companion_reply(user, intro + answer), answer)
        self.assertEqual(compact_companion_reply(user, intro + answer, character_id="satou"),
                         intro + answer)
        self.assertEqual(compact_companion_reply(
            "Kenalkan dirimu, boleh nggak?", intro + answer), intro + answer)

    def setUp(self):
        self.settings = SimpleNamespace(
            character_id="capri", capri_web_search_mode="automatic",
            search_provider="tavily", tavily_api_key="example",
            web_search_results=3, web_search_timeout=10,
            assistant_enabled=True, capri_chat_speech_mode="guided",
        )
        self.chat = CapriWebChat()
        self.cancel = Event()
        self.search = Mock(return_value=[
            SearchResult(
                "Official Python homepage", "https://www.python.org/",
                "Latest: Python 3.15.2"),
        ])

    def test_default_technical_answer_concise_without_creating_claims(self):
        answer = (
            "PostgreSQL adalah sistem manajemen basis data relasional "
            "open source. Data disimpan dalam tabel dan dikelola dengan SQL. "
            "PostgreSQL mendukung transaksi dan indeks untuk menjaga "
            "konsistensi dan mempercepat kueri. "
            + "Kamu bisa memasang berbagai ekstensi dan mengerjakan banyak "
              "jenis tugas dengan PostgreSQL. " * 9
        )
        short = compact_companion_reply(
            "Apa itu PostgreSQL?", answer)
        self.assertIn("basis data relasional", short)
        self.assertIn("SQL", short)
        self.assertNotIn("memasang berbagai ekstensi", short)
        self.assertLess(len(short), 390)
        self.assertTrue(answer.startswith(short))

    def test_explicit_detail_code_and_other_character_stay_intact(self):
        answer = ("Untuk mengoptimalkan query, cek EXPLAIN ANALYZE. " * 45)
        self.assertEqual(compact_companion_reply(
            "Jelaskan PostgreSQL secara detail", answer), answer)
        self.assertEqual(compact_companion_reply(
            "Tuliskan contoh kode Python lengkap", answer), answer)
        self.assertEqual(compact_companion_reply(
            "Apa itu PostgreSQL?", answer, character_id="satou"), answer)

    def test_unrequested_code_does_not_make_basic_answer_long(self):
        answer = (
            "Python adalah bahasa pemrograman yang mudah dibaca. "
            "Python berguna untuk skrip, web, dan analisis data. "
            "\n\x60\x60\x60python\n"
            "print('hello')\n"
            "\x60\x60\x60\n"
            + "Tambahan yang tidak diminta. " * 30
        )
        compact = compact_companion_reply("Apa itu Python?", answer)
        self.assertIn("bahasa pemrograman", compact)
        self.assertNotIn("print('hello')", compact)
        self.assertLess(len(compact), 390)
        self.assertEqual(compact_companion_reply(
            "Buat tabel lengkap tentang Python", answer), answer)

    def test_sensitive_support_is_not_shortened(self):
        answer = "Penting untuk memastikan keselamatan kamu. " * 35
        self.assertEqual(compact_companion_reply(
            "Aku sedang krisis dan tidak aman", answer), answer)

    def test_emotional_social_turns_keep_full_generated_reply(self):
        answer = (
            "Aku ikut senang mendengarnya. "
            "Momen ini layak kamu nikmati. "
            + "Tidak semua hal perlu diburu-buru. " * 30
        )
        self.assertGreater(len(answer), 550)
        for phrase in ("hore akhirnya berhasil!", "Aku sedang sedih", "Aku capek banget"):
            with self.subTest(phrase=phrase):
                self.assertEqual(compact_companion_reply(phrase, answer), answer)
        # The exception is limited to recognized emotional social turns:
        # ordinary definitions retain C1's existing concise presentation.
        self.assertLess(len(compact_companion_reply("Apa itu Python?", answer)), 390)

    def test_no_complete_sentence_does_not_produce_misleading_fragment(self):
        answer = "Sebuah kondisi tanpa tanda akhir yang belum selesai " * 16
        self.assertEqual(compact_companion_reply(
            "Apa itu PostgreSQL?", answer), answer)

    def test_cloud_gui_publishes_same_short_reply_as_tts(self):
        from satou.voice.engine import VoiceEngine
        question = "Apa itu PostgreSQL?"
        long_answer = (
            "PostgreSQL adalah database relasional open source. "
            "Ia menggunakan SQL untuk mengelola tabel dan transaksi. "
            "PostgreSQL mendukung indeks dan ekstensi. "
            + "Penjelasan tambahan yang tidak diminta. " * 25
        )
        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine._visual_feed = Mock()
        engine.events = Queue()
        engine.assistant = Mock()
        engine._capri_web_chat = self.chat
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        fake_state = SimpleNamespace(active=True, local_only=False)

        with (patch("satou.core.groq_chat_gateway_h39.state",
                    return_value=fake_state),
              patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                    return_value=(long_answer, "groq"))):
            engine._process_gui_chat(
                "chat-c1qa01", question, self.cancel, engine._visual_feed)

        displayed = engine._visual_feed.publish_result.call_args.args[1]
        spoken = engine._speak_gui_answer.call_args.args[1]
        self.assertEqual(displayed, spoken)
        self.assertIn("database relasional", displayed)
        self.assertLess(len(displayed), 390)
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))

    def test_public_capri_persona_reinforces_short_on_topic_replies(self):
        from satou.core.groq_dialogue_grounding_h39 import public_chat_persona
        prompt = public_chat_persona("capri", latest_text="Apa itu Python?")
        self.assertIn("jawab fokus 1-3 kalimat", prompt)
        self.assertLessEqual(len(prompt), 550)
        self.assertNotIn("Python.org", prompt)

    def test_groq_consent_history_uses_same_visible_compact_reply(self):
        from satou.core.groq_chat_gateway_h39 import (
            process_typed_turn, state,
        )
        ai = SimpleNamespace(settings=self.settings)
        current = state(ai)
        current.active = True
        full = (
            "PostgreSQL adalah sistem database relasional. "
            "SQL digunakan untuk membaca dan menulis data. "
            "Transaksi menjaga konsistensi. "
            + "Penjelasan tambahan yang tidak diminta. " * 26
        )
        with patch(
            "satou.core.capri_approved_context_h39ne1e7k.approved_capri_context",
            return_value="",
        ):
            shown, backend = process_typed_turn(
                ai, "Apa itu PostgreSQL?",
                cloud=lambda messages: {"answer": full, "total_tokens": 100},
            )
        self.assertEqual(backend, "groq")
        self.assertLess(len(shown), 390)
        self.assertEqual(current.history[-1]["content"], shown)
        self.assertEqual(current.history[-2]["content"], "Apa itu PostgreSQL?")

    def test_web_version_referential_followup_is_not_sent_to_groq(self):
        first = self.chat.reply(
            self.settings, "chat-c1qa01", "Versi Python terbaru sekarang apa?",
            self.cancel, search=self.search)
        self.assertIn("Python 3.15.2", first.spoken)

        detail = self.chat.reply(
            self.settings, "chat-c1qa02",
            "Coba jelaskan lebih detail tentang versi yang ditemukan",
            self.cancel, search=self.search)
        self.assertIn("Python 3.15.2", detail.spoken)
        self.assertIn("versi minor", detail.spoken)
        self.assertNotIn("PostgreSQL", detail.spoken)
        self.search.assert_called_once()

        conclusion = self.chat.reply(
            self.settings, "chat-c1qa03", "Kesimpulannya?",
            self.cancel, search=self.search)
        self.assertIn("Python 3.15.2", conclusion.spoken)
        self.assertNotIn("PostgreSQL", conclusion.spoken)
        self.search.assert_called_once()

    def test_web_context_cleared_on_unrelated_turn(self):
        self.chat.reply(
            self.settings, "chat-c1qa01", "Versi Python terbaru sekarang apa?",
            self.cancel, search=self.search)
        unrelated = self.chat.reply(
            self.settings, "chat-c1qa02", "Halo",
            self.cancel, search=self.search)
        self.assertIsNone(unrelated)
        self.assertIsNone(self.chat.recent)
        self.assertIsNone(self.chat.reply(
            self.settings, "chat-c1qa03",
            "Coba jelaskan lebih detail tentang versi yang ditemukan",
            self.cancel, search=self.search))
        self.search.assert_called_once()


if __name__ == "__main__":
    unittest.main()
