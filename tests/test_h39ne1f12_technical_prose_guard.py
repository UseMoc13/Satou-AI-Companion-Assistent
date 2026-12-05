"""H39-NE1F12: deterministic markdown-table avoidance in Capri technical replies.

Offline, synthetic QA: no actual Groq, Qwen, Supertonic, mic, files or tools.
The formatter only changes representation, never fact-checks model content.
"""
from __future__ import annotations

import queue
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

from satou.core.capri_technical_prose_h39ne1f12 import (
    flatten_markdown_tables,
    prose_for_capri_technical_answer,
    technical_prose_required,
)
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]

TABLE = (
    "## Python dan Kegunaannya\n\n"
    "Python mendukung banyak tugas pemrograman.\n\n"
    "| Topik | Penjelasan Singkat | Contoh/Highlight |\n"
    "|-------|--------------------|------------------|\n"
    "| **1. Sejarah** | - Versi 1.0 (1994).<br>- Keterbacaan. | Guido van Rossum. |\n"
    "| **2. Sintaks** | Menekankan kesederhanaan. | print('halo') |\n"
    "| **3. Modul** | Kode dapat dipecah ke modul. | import math |\n"
    "\nKesimpulan: sesuaikan bahasa dengan tujuan program.\n"
)

LONG_TABLE = "Berikut penjelasan teknis Python.\n" + TABLE * 2


def cfg(**overrides):
    defaults = dict(
        character_id="capri",
        capri_chat_speech_mode="guided",
        llm_streaming=False,
        profile=False,
        tts_backend="supertonic",
        capri_emotional_voice_mode="off",
        capri_explanation_buttons=False,
        assistant_enabled=False,
        name="Capri",
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


class FakeFeed:
    def __init__(self):
        self.results = []
        self.backends = []
        self.guided = []

    def publish_result(self, ident, reply, **kwargs):
        self.results.append((ident, reply, kwargs))

    def publish_chat_backend(self, ident, backend):
        self.backends.append((ident, backend))

    def publish_guided_options(self, ident, stage):
        self.guided.append((ident, stage))

    def publish_voice_text(self, kind, ident, text):
        pass


def make_engine(settings):
    engine = VoiceEngine.__new__(VoiceEngine)
    engine.settings = settings
    engine.assistant = SimpleNamespace(reply_stream=lambda text, cancel=None, **kwargs: [LONG_TABLE])
    engine.events = queue.Queue()
    feed = FakeFeed()
    engine._visual_feed = feed
    engine._capri_guided_speech_pending = None
    engine._capri_guided_offer_id = None
    engine._desktop_groq_turn = None
    engine._capri_avatar_last_reply_at = -1.0
    engine._await_confirmation_audio_idle = lambda: True
    engine._speak = lambda *args, **kwargs: None
    return engine, feed


class TechnicalTableFormattingTests(TestCase):
    def test_plain_technical_explanation_converts_table_to_bullets(self):
        formatted = prose_for_capri_technical_answer(
            cfg(), "jelaskan Python secara rinci", TABLE)
        self.assertIn("## Python dan Kegunaannya", formatted)
        self.assertNotIn("|-------|", formatted)
        self.assertNotIn("<br>", formatted)
        self.assertIn("- **1. Sejarah**", formatted)
        self.assertIn("Penjelasan Singkat: - Versi 1.0 (1994).; - Keterbacaan.", formatted)
        self.assertIn("Contoh/Highlight: Guido van Rossum.", formatted)
        self.assertIn("- **2. Sintaks**", formatted)
        self.assertIn("Kesimpulan: sesuaikan bahasa dengan tujuan program.", formatted)
        self.assertEqual(formatted, flatten_markdown_tables(TABLE))
        # Idempotence: never reformat a second time or create new claims.
        self.assertEqual(flatten_markdown_tables(formatted), formatted)

    def test_user_requested_table_remains_table(self):
        for request in (
            "jelaskan Python secara rinci dalam bentuk tabel",
            "jelaskan Python secara rinci menggunakan tabel",
            "jelaskan Python secara rinci sertakan tabel",
        ):
            self.assertFalse(technical_prose_required(cfg(), request))
            self.assertEqual(
                prose_for_capri_technical_answer(cfg(), request, TABLE), TABLE)
        self.assertEqual(
            prose_for_capri_technical_answer(cfg(character_id="satou"),
                                            "jelaskan Python secara rinci", TABLE),
            TABLE)
        self.assertEqual(
            prose_for_capri_technical_answer(cfg(), "aku sedang santai", TABLE), TABLE)

    def test_code_fences_are_untouched_and_inline_pipes_are_preserved(self):
        fenced = (
            "Contoh SQL:\n"
            "\x60\x60\x60sql\n"
            "SELECT a | b FROM flags;\n"
            "| literally | inside code |\n"
            "|---|---|\n"
            "| no | conversion |\n"
            "\x60\x60\x60\n"
            "\n"
            "| Konsep | Penjelasan |\n"
            "| :--- | ---: |\n"
            "| bitwise | \x60a | b\x60 berarti OR bitwise |\n"
            "| escaped | gunakan a \\| b dalam contoh |\n"
        )
        rewritten = flatten_markdown_tables(fenced)
        self.assertIn("| literally | inside code |", rewritten)
        self.assertIn("|---|---|", rewritten)
        self.assertIn("SELECT a | b FROM flags", rewritten)
        self.assertIn("bitwise", rewritten)
        self.assertIn("\x60a | b\x60 berarti OR bitwise", rewritten)
        self.assertIn(r"a \| b", rewritten)
        self.assertNotIn("| :--- | ---: |", rewritten)

    def test_non_tables_and_malformed_markdown_untouched(self):
        snippets = (
            "a | b is just a prose expression.\n",
            "| A | B |\n| -- | --- |\n| 1 | 2 |\n",
            "No table content whatsoever.",
            "~~bercanda~~ <b>span</b>",
        )
        for source in snippets:
            self.assertEqual(flatten_markdown_tables(source), source)

    def test_prevent_overlong_or_unbounded_reprocessing(self):
        oversized = "x" * 40001 + TABLE
        self.assertEqual(flatten_markdown_tables(oversized), oversized)
        self.assertEqual(
            prose_for_capri_technical_answer(cfg(), "jelaskan Python secara rinci", ""),
            "")

    def test_cloud_active_typed_technical_answer_normalized_before_gui_and_guided(self):
        import satou.core.groq_chat_gateway_h39 as gateway
        engine, feed = make_engine(cfg())
        spoken = []
        engine._speak = lambda answer, cancel, **kw: spoken.append(answer)
        with (
            mock.patch.object(gateway, "state",
                              return_value=SimpleNamespace(active=True, local_only=False)),
            mock.patch.object(gateway, "process_typed_turn",
                              return_value=(LONG_TABLE, "qwen-local-privacy")) as call,
        ):
            engine._process_gui_chat(
                "chat-technical123", "jelaskan Python secara rinci",
                threading.Event(), feed,
            )
        self.assertEqual(call.call_count, 1)
        displayed = feed.results[-1][1]
        self.assertNotIn("|-------|", displayed)
        self.assertIn("- **1. Sejarah**", displayed)
        self.assertIsNotNone(engine._capri_guided_speech_pending)
        self.assertEqual(engine._capri_guided_speech_pending.answer, displayed)
        self.assertEqual(feed.backends[-1], ("chat-technical123", "qwen-local-privacy"))
        self.assertTrue(spoken)  # guided choice question, not the whole answer

    def test_legacy_local_typed_technical_answer_normalized_before_gui(self):
        import satou.core.groq_chat_gateway_h39 as gateway
        engine, feed = make_engine(cfg(capri_chat_speech_mode="full", llm_streaming=True,
                                       supertonic_live_stream=True))
        spoken = []
        # Still test the full-answer source route with streaming enabled,
        # without starting a real Supertonic model/audio device in CI.
        engine._speak_gui_answer = (
            lambda ident, answer, cancel, feed, **kw: spoken.append(answer)
        )
        with mock.patch.object(
            gateway, "state",
            return_value=SimpleNamespace(active=False, local_only=False),
        ):
            engine._process_gui_chat("chat-local123", "jelaskan Python secara rinci",
                                     threading.Event(), feed)
        displayed = feed.results[-1][1]
        self.assertNotIn("|-------|", displayed)
        self.assertEqual(spoken[-1], displayed)
        self.assertIn("- **3. Modul**", displayed)

    def test_confirmed_f9_technical_explanation_formats_before_speaking(self):
        import satou.voice.tts as tts
        import satou.voice.voice_profiles as profiles

        settings = cfg(llm_streaming=True, supertonic_live_stream=True)
        engine, feed = make_engine(settings)
        replies = []
        engine.assistant = SimpleNamespace(
            reply=lambda text: (LONG_TABLE, "qwen-local"),
            reply_stream=lambda *a, **kw: self.fail(
                "F9 technical response must not stream unformatted model tokens"),
        )
        engine._last_stt_language_uncertain = False
        engine._last_stt_score = 0.0
        engine._speak = lambda reply, cancel, **kw: replies.append(reply)
        with (
            mock.patch.object(tts, "tts_backend", return_value="supertonic"),
            mock.patch.object(profiles, "selected_piper_model", return_value="mock"),
        ):
            engine._process_turn(
                None, threading.Event(), confirmed_text="jelaskan Python secara rinci",
            )
        displayed = feed.results[-1][1]
        self.assertNotIn("|-------|", displayed)
        self.assertIn("- **1. Sejarah**", displayed)
        self.assertEqual(replies[-1], displayed)

    def test_no_change_to_cloud_and_privileged_permissions(self):
        code = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        self.assertIn("answer = prose_for_capri_technical_answer(", code)
        self.assertIn("not technical_prose_required(self.settings, text)", code)
        formatter = (ROOT / "satou/core/capri_technical_prose_h39ne1f12.py").read_text(
            encoding="utf-8")
        self.assertNotIn("requests.", formatter)
        self.assertNotIn("GroqClient", formatter)
        self.assertNotIn("subprocess", formatter)
        gateway = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8")
        self.assertIn("if not cloud_text_allowed(text):", gateway)
        self.assertIn('"qwen-local-privacy"', gateway)
