"""H39-NE1F11: grounded Guided full replay / no stale-topic hallucination QA.

Synthetic-only tests; never call Groq/Ollama, TTS, Mic, files or tools.
"""
from __future__ import annotations

import json
import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.desktop_bridge.voice_feed import VisualVoiceFeed, MAX_GUI_RESULT_CHARS
from satou.voice.capri_guided_speech_h39ne1f7 import (
    contextless_guided_followup, resolve_guided_speech, start_guided_speech,
)
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]
# A reply over the old 4,000-character threshold must still be an
# authoritative Guided session, rather than an orphan Groq prompt.
LONG = (
    "## Python\n"
    "Python mendukung fungsi, modul, exception dan pustaka standar.\n"
    "| Komponen | Fungsi |\n"
    "|-----------|--------|\n"
    "| list | koleksi data |\n"
    "Setiap contoh perlu disesuaikan dengan kode yang dijalankan.\n"
) * 48
assert 4000 < len(LONG) < 12000


def settings():
    return SimpleNamespace(
        character_id="capri", capri_chat_speech_mode="guided",
        llm_streaming=False, profile=False, tts_backend="supertonic",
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


def engine(feed):
    worker = VoiceEngine.__new__(VoiceEngine)
    worker.settings = settings()
    worker._visual_feed = feed
    worker._capri_guided_speech_pending = None
    worker._capri_guided_offer_id = None
    worker._desktop_groq_turn = None
    worker._await_confirmation_audio_idle = lambda: True
    worker._last_stt_language_uncertain = False
    worker.events = queue.Queue()
    worker.assistant = SimpleNamespace(
        reply=lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("No model call allowed")),
        reply_stream=lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("No model call allowed")),
    )
    return worker


class GuidedContextReplayTests(unittest.TestCase):
    def test_full_natural_phrases_replay_original_not_new_topic(self):
        _, pending = start_guided_speech(settings(), LONG, now=100)
        self.assertIsNotNone(pending)
        for phrase in (
            "Jelaskan secara lengkap.", "Jelaskan dengan lengkap.",
            "Tolong jelaskan secara lengkap", "Penjelasan Lengkap",
            "jelaskan lebih lengkap", "jelaskan selengkapnya",
            "bacakan penjelasan lengkapnya", "opsi 2",
        ):
            replay = resolve_guided_speech(
                settings(), pending, phrase, now=102,
            )
            self.assertIsNotNone(replay, phrase)
            self.assertEqual(replay.choice, "full", phrase)
            self.assertEqual(replay.displayed, LONG, phrase)
            self.assertEqual(replay.spoken, LONG, phrase)
            self.assertIsNone(replay.next_session)
            self.assertNotIn("Oke, aku bacakan", replay.displayed)

    def test_typed_full_choice_uses_cached_answer_without_provider_recall(self):
        feed = FakeFeed()
        worker = engine(feed)
        _, worker._capri_guided_speech_pending = start_guided_speech(
            worker.settings, LONG, now=time.monotonic(),
        )
        spoken = []
        worker._speak_gui_answer = lambda ident, answer, cancel, feed, **kw: spoken.append((answer, kw))
        worker._process_gui_chat(
            "chat-full-01", "Jelaskan dengan lengkap.",
            threading.Event(), feed,
        )
        self.assertEqual(feed.backends, [("chat-full-01", "local-guided")])
        self.assertEqual(feed.results[-1][1], LONG)
        self.assertTrue(feed.results[-1][2]["guided_replay"])
        self.assertEqual(spoken[0][0], LONG)
        self.assertTrue(spoken[0][1]["force_full"])
        self.assertIsNone(worker._capri_guided_speech_pending)

    def test_f9_confirmed_full_choice_displays_full_original(self):
        feed = FakeFeed()
        worker = engine(feed)
        _, worker._capri_guided_speech_pending = start_guided_speech(
            worker.settings, LONG, now=time.monotonic(),
        )
        spoken = []
        worker._speak_gui_answer = lambda ident, answer, cancel, feed, **kw: spoken.append((answer, kw))
        worker._process_turn(
            None, threading.Event(), confirmed_text="Penjelasan Lengkap.",
        )
        self.assertEqual(feed.results[-1][1], LONG)
        self.assertTrue(feed.results[-1][2]["guided_replay"])
        self.assertEqual(spoken[0][0], LONG)
        self.assertTrue(spoken[0][1]["force_full"])
        self.assertIsNone(worker._capri_guided_speech_pending)

    def test_orphan_full_fails_closed_instead_of_ungrounded_model_response(self):
        for phrase in (
            "Jelaskan secara lengkap.", "Penjelasan Lengkap.",
            "jelaskan dengan lengkap", "versi lengkap",
        ):
            self.assertIn("topik", contextless_guided_followup(settings(), phrase))
        for input_text in (
            "jelaskan PostgreSQL secara lengkap",
            "jelaskan proyek pribadiku secara lengkap",
            "apa kabar", "opsi 3", "open my files",
        ):
            self.assertEqual(contextless_guided_followup(
                settings(), input_text), "")
        foreign = SimpleNamespace(character_id="satou", capri_chat_speech_mode="guided")
        self.assertEqual(contextless_guided_followup(foreign, "penjelasan lengkap"), "")

        feed = FakeFeed()
        worker = engine(feed)
        spoken = []
        worker._speak_gui_answer = lambda ident, answer, cancel, feed, **kw: spoken.append((answer, kw))
        worker._process_gui_chat(
            "chat-orphan-01", "Jelaskan secara lengkap.",
            threading.Event(), feed,
        )
        self.assertEqual(feed.backends, [("chat-orphan-01", "local-guided")])
        self.assertIn("topik", feed.results[-1][1])
        self.assertTrue(spoken[-1][1]["force_full"])

    def test_f9_orphan_uses_local_clarification_after_confirmation(self):
        feed = FakeFeed()
        worker = engine(feed)
        worker._speak_gui_answer = lambda *args, **kw: None
        worker._process_turn(
            None, threading.Event(), confirmed_text="Penjelasan Lengkap.",
        )
        self.assertEqual(feed.voice_events[-1][0], "voice.question")
        self.assertIn("topik", feed.results[-1][1])

    def test_display_wire_supports_12k_and_remains_bounded(self):
        self.assertEqual(MAX_GUI_RESULT_CHARS, 12000)
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = queue.Queue()
        for route, label in (("local-guided", "local"), ("local-avatar", "local"),
                             ("local-capri-memory", "local"), ("local-runtime-status", "local"),
                             ("groq", "groq"), ("qwen-local-privacy", "qwen"),
                             ("qwen-local-cooldown", "qwen")):
            with self.subTest(route=route):
                feed.publish_chat_backend("chat-label-01", route)
                backend = json.loads(feed._messages.get_nowait())
                self.assertEqual(backend["type"], "chat.backend")
                self.assertEqual(backend["payload"]["provider"], label)
        feed.publish_result("chat-wire-01", LONG)
        output = json.loads(feed._messages.get_nowait())
        self.assertEqual(output["type"], "chat.result")
        self.assertEqual(output["payload"]["text"], LONG)
        feed.publish_result("chat-wire-02", "p" * 18000)
        output = json.loads(feed._messages.get_nowait())
        self.assertEqual(len(output["payload"]["text"]), 12000)
        feed.publish_result("chat-wire-03", LONG, guided_replay=True)
        replay_packet = json.loads(feed._messages.get_nowait())
        self.assertEqual(replay_packet["payload"]["text"], LONG)
        self.assertIs(replay_packet["payload"]["guided_replay"], True)
        feed.publish_voice_text("voice.partial", "chat-wire-04", LONG)
        partial = json.loads(feed._messages.get_nowait())
        self.assertEqual(partial["payload"]["text"], LONG)
        avatar = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        self.assertIn("response.Length > 24000", avatar)
        self.assertIn('payload.TryGetProperty("guided_replay"', avatar)
        self.assertIn("packetType == \"chat.error\", guidedReplay", avatar)
        chat = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8")
        self.assertIn("PreserveFinalDuringSpeech && turn.Final", chat)
        self.assertIn("turn.PreserveFinalDuringSpeech = !isError &&", chat)
        self.assertIn("ChatMarkdownRenderer.HasRichMarkup(answer)", chat)
        policy = (ROOT / "satou/voice/capri_guided_speech_h39ne1f7.py").read_text(
            encoding="utf-8")
        self.assertIn("_MAX_ANSWER_CHARS = 12000", policy)
        self.assertIsNone(start_guided_speech(settings(), "z" * 12001, now=10))

    def test_no_change_to_provider_privacy(self):
        src = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8")
        self.assertIn("if not cloud_text_allowed(text):", src)
        self.assertIn('"qwen-local-privacy"', src)


if __name__ == "__main__":
    unittest.main()
