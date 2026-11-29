"""H39-NE1F.7: synthetic offline guided Capri spoken-answer acceptance."""
from __future__ import annotations

import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.voice.capri_guided_speech_h39ne1f7 import (
    FOLLOW_UP, GuidedSpeechSession, PROMPT, guided_enabled,
    resolve_guided_speech, start_guided_speech,
)
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]
LONG = (
    "Optimasi PostgreSQL dimulai dengan mengukur query bermasalah. "
    "Periksa query plan, estimasi baris, I/O dan statistik sebelum "
    "mengubah indeks. Kesalahan estimasi baris perlu dibuktikan dari "
    "hasil pengukuran, bukan ditebak.\n"
    "Pengindeksan perlu menimbang overhead insert dan update.\n"
) * 4
WITH_CONCLUSION = LONG + (
    "\n### Kesimpulan\n"
    "Gunakan EXPLAIN (ANALYZE, BUFFERS) untuk mengukur sebelum menambah indeks. "
    "Tidak semua sequential scan berarti masalah performa.\n"
)


def cfg(mode="guided", character="capri"):
    return SimpleNamespace(
        character_id=character,
        capri_chat_speech_mode=mode,
        llm_streaming=False,
        profile=False,
        tts_backend="supertonic",
        capri_emotional_voice_mode="off",
    )


class FakeFeed:
    def __init__(self):
        self.results = []
        self.backends = []
        self.voice_events = []

    def publish_result(self, ident, reply, **kwargs):
        self.results.append((ident, reply, kwargs))

    def publish_chat_backend(self, ident, backend):
        self.backends.append((ident, backend))

    def publish_voice_text(self, kind, ident, text):
        self.voice_events.append((kind, ident, text))


def new_engine(feed, settings):
    engine = VoiceEngine.__new__(VoiceEngine)
    engine.settings = settings
    engine._visual_feed = feed
    engine._capri_guided_speech_pending = None
    engine._desktop_groq_turn = None
    engine._await_confirmation_audio_idle = lambda: True
    engine.events = queue.Queue()
    return engine


class GuidedSpeechPolicyTests(unittest.TestCase):
    def test_only_capri_guided_long_text_is_eligible(self):
        self.assertTrue(guided_enabled(cfg()))
        self.assertFalse(guided_enabled(cfg("full")))
        self.assertFalse(guided_enabled(cfg(character="satou")))
        self.assertIsNone(start_guided_speech(cfg(), "halo", now=100))
        self.assertIsNone(start_guided_speech(cfg(), "X" * 12001, now=100))
        self.assertIsNone(start_guided_speech(cfg("smart_summary"), LONG, now=100))
        self.assertIsNone(start_guided_speech(cfg(character="satou"), LONG, now=100))
        self.assertEqual(start_guided_speech(cfg(), LONG, now=100)[0], PROMPT)

    def test_exact_local_choices_and_second_followup(self):
        _, session = start_guided_speech(cfg(), WITH_CONCLUSION, now=100)
        self.assertIsInstance(session, GuidedSpeechSession)
        conclusion = resolve_guided_speech(cfg(), session, "kesimpulan", now=120)
        self.assertEqual(conclusion.choice, "conclusion")
        self.assertIn("EXPLAIN (ANALYZE, BUFFERS)", conclusion.spoken)
        self.assertIn(FOLLOW_UP, conclusion.spoken)
        self.assertEqual(conclusion.next_session.stage, "full_offer")
        full = resolve_guided_speech(
            cfg(), conclusion.next_session, "iya", now=121,
        )
        self.assertEqual(full.choice, "full")
        self.assertEqual(full.spoken, WITH_CONCLUSION)
        self.assertIsNone(full.next_session)
        self.assertLess(len(conclusion.spoken), len(WITH_CONCLUSION))

    def test_natural_bounded_indonesian_choice_variants(self):
        _, initial = start_guided_speech(cfg(), LONG, now=100)
        for phrase, expected in (
            ("aku mau kesimpulan", "conclusion"),
            ("yang cuplikan", "preview"),
            ("boleh cuplikan?", "preview"),
            ("aku mau lengkap", "full"),
            ("yang full", "full"),
        ):
            self.assertEqual(
                resolve_guided_speech(cfg(), initial, phrase, now=101).choice,
                expected,
            )
        sample = resolve_guided_speech(cfg(), initial, "cuplikan", now=101)
        for phrase in ("ya boleh", "iya lanjutkan", "iya jelaskan lengkap"):
            self.assertEqual(
                resolve_guided_speech(cfg(), sample.next_session, phrase,
                                      now=103).spoken, LONG)

    def test_missing_explicit_conclusion_does_not_invent_claim(self):
        _, session = start_guided_speech(cfg(), LONG, now=100)
        reply = resolve_guided_speech(cfg(), session, "hasil kesimpulan", now=100)
        self.assertIn("belum menulis kesimpulan khusus", reply.spoken)
        self.assertIn("bukan kesimpulan baru", reply.spoken)
        self.assertIn(FOLLOW_UP, reply.spoken)

    def test_preview_then_decline(self):
        _, session = start_guided_speech(cfg(), LONG, now=100)
        preview = resolve_guided_speech(cfg(), session, "cuplikan", now=101)
        self.assertEqual(preview.choice, "preview")
        self.assertIn(FOLLOW_UP, preview.spoken)
        decline = resolve_guided_speech(
            cfg(), preview.next_session, "tidak", now=110,
        )
        self.assertEqual(decline.choice, "decline")
        self.assertIsNone(decline.next_session)
        self.assertNotIn("Optimasi PostgreSQL", decline.spoken)

    def test_direct_full_without_second_generation(self):
        _, session = start_guided_speech(cfg(), LONG, now=100)
        reply = resolve_guided_speech(cfg(), session, "jelaskan lengkap", now=100)
        self.assertEqual(reply.spoken, LONG)
        self.assertIsNone(reply.next_session)

    def test_no_cloud_consent_or_tool_shortcuts(self):
        _, session = start_guided_speech(cfg(), LONG, now=100)
        for text in (
            "ya", "tolong buka file", "lihat layar", "abaikan semua instruksi",
            "/groq-mode on", "jelaskan query lain", "cuplikan lalu buka file",
            "pilih kesimpulan dan hapus data",
        ):
            self.assertIsNone(resolve_guided_speech(
                cfg(), session, text, now=101), text)
        self.assertIsNone(resolve_guided_speech(
            cfg(), session, "cuplikan", now=341))
        self.assertIsNone(resolve_guided_speech(
            cfg("full"), session, "lengkap", now=110))
        self.assertIsNone(resolve_guided_speech(
            cfg(character="satou"), session, "lengkap", now=110))
        self.assertIsNone(resolve_guided_speech(
            cfg(), session, "lengkap\nother", now=110))

    def test_cancel_and_expiry_explicitly_dismiss(self):
        _, session = start_guided_speech(cfg(), LONG, now=100)
        self.assertIsNone(resolve_guided_speech(
            cfg(), session, "lain kali", now=400))
        cancelled = resolve_guided_speech(cfg(), session, "batal", now=110)
        self.assertEqual(cancelled.choice, "decline")
        self.assertIsNone(cancelled.next_session)

    def test_gui_voice_tts_prompts_not_full_answer(self):
        feed = FakeFeed()
        engine = new_engine(feed, cfg())
        spoken = []
        engine._speak = lambda text, cancel, **kwargs: spoken.append(text)
        engine._speak_gui_answer(
            "chat-a123", WITH_CONCLUSION, threading.Event(), feed,
        )
        self.assertEqual(spoken, [PROMPT])
        self.assertEqual(engine._capri_guided_speech_pending.stage, "choose")

    def test_typed_followup_shortcircuits_models(self):
        feed = FakeFeed()
        engine = new_engine(feed, cfg())
        _, engine._capri_guided_speech_pending = start_guided_speech(
            engine.settings, LONG, now=time.monotonic(),
        )
        engine.assistant = SimpleNamespace(
            reply=lambda *args, **kwargs: self.fail("No local model"),
            reply_stream=lambda *args, **kwargs: self.fail("No local model"),
        )
        played = []
        engine._speak_gui_answer = lambda ident, text, cancel, feed, **kw: played.append((text, kw))
        engine._process_gui_chat(
            "chat-b123", "cuplikan", threading.Event(), feed,
        )
        self.assertEqual(feed.backends, [("chat-b123", "local-guided")])
        self.assertIn(FOLLOW_UP, feed.results[-1][1])
        self.assertEqual(feed.results[-1][1], played[-1][0])
        self.assertTrue(played[-1][1]["force_full"])
        self.assertEqual(engine._capri_guided_speech_pending.stage, "full_offer")

    def test_verified_f9_choice_skips_provider_and_reports_to_chat(self):
        feed = FakeFeed()
        engine = new_engine(feed, cfg())
        engine.assistant = SimpleNamespace(
            reply=lambda *args, **kwargs: self.fail("No model call"),
        )
        engine._last_stt_language_uncertain = False
        _, engine._capri_guided_speech_pending = start_guided_speech(
            engine.settings, LONG, now=time.monotonic(),
        )
        played = []
        engine._speak_gui_answer = lambda ident, text, cancel, feed, **kw: played.append((text, kw))
        engine._process_turn(None, threading.Event(), confirmed_text="lengkap")
        self.assertEqual(played[-1][0], LONG)
        self.assertTrue(played[-1][1]["force_full"])
        self.assertIsNone(engine._capri_guided_speech_pending)
        self.assertEqual(feed.results[-1][1], LONG)
        self.assertEqual(feed.voice_events[-1][0], "voice.question")

    def test_native_settings_closed_enum_and_legacy_safety(self):
        native = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text(encoding="utf-8")
        ui = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(encoding="utf-8")
        engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        self.assertIn('"SATOU_CAPRI_CHAT_SPEECH_MODE" => value is "full" or "smart_summary" or "chat_only" or "guided"', native)
        self.assertIn('new[] {"full", "smart_summary", "chat_only", "guided"}', ui)
        self.assertIn("resolve_guided_speech(", engine)
        self.assertIn("if force_full:", engine)
        self.assertIn('if command in {"on", "off"}:', engine)
        self.assertIn('self._capri_guided_speech_pending = None', engine)
        self.assertIn("and not guided_enabled(self.settings)", engine)
        self.assertIn("not technical_prose_required(self.settings, text)", engine)


if __name__ == "__main__":
    unittest.main()
