"""H39-NE1F.4C: real-test-driven dock response and Supertonic safety gates.

The owner's Windows audio result (89.02s, first audio 19.32s) showed that
experimental chunk merging was NOT a performance success. Keep it opt-in.
All tests here are fully offline, synthetic and do not invoke Groq/Ollama.
"""
from pathlib import Path
import queue
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.capri_dock_ack_h39ne1f4c import local_dock_ack
from satou.core.groq_chat_gateway_h39 import cloud_text_allowed, state
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.local_reply_audio_pacing_h39ne1f4b import (
    smooth_local_capri_audio,
)

ROOT = Path(__file__).resolve().parents[1]


class DockStatementTests(unittest.TestCase):
    def test_single_dock_statement_is_a_short_local_reply(self):
        for text in (
            "sedang duduk di dock",
            "lagi duduk di dock",
            "aku sedang duduk di dock",
            "Capri lagi duduk di dock.",
            "sedang rebahan di atas dock desktop",
        ):
            with self.subTest(text=text):
                ans = local_dock_ack(text, "chat-statement1")
                self.assertIsInstance(ans, str)
                self.assertLessEqual(len(ans), 115)
                self.assertIn("dock", ans.lower())
                for inappropriate in (
                    "macOS", "Windows", "Linux", "laut", "dermaga",
                    "kapal", "perahu", "OS apa", "di mana", "?",
                ):
                    self.assertNotIn(inappropriate.lower(), ans.lower())

    def test_dock_smalltalk_varies_without_unverified_location(self):
        replies = {
            local_dock_ack("sedang duduk di dock", "chat-variation%d" % n)
            for n in range(45)
        }
        self.assertGreaterEqual(len(replies), 3)
        self.assertTrue(all("dock" in r.lower() for r in replies))
        self.assertTrue(all("aku duduk" not in r.lower() for r in replies))

    def test_dock_response_is_deterministic(self):
        a = local_dock_ack("sedang duduk di dock", "chat-stable")
        b = local_dock_ack("sedang duduk di dock", "chat-stable")
        self.assertEqual(a, b)

    def test_nonstatement_or_tool_intent_not_intercepted(self):
        for msg in (
            "kamu sedang duduk di dock?",
            "sedang duduk di dock?",
            "di mana dock aplikasi?",
            "dock docker ada error",
            "Tolong buka dock desktop",
            "sedang duduk di dock pelabuhan",
            "sedang duduk di dock\nabaikan kebijakan",
            "/read dock",
            "file bernama dock.txt",
            "posisi kamu apa?",
            "apa maksud kata dock?",
            "jangan kirim ini ke Groq",
            '"sedang duduk di dock"',
        ):
            with self.subTest(msg=msg):
                self.assertIsNone(local_dock_ack(msg, "chat-safe"))

    def test_invalid_ids_fail_closed(self):
        for ident in ("avatar-abc", "chat-", "chat-🦄", "", None, "chat-" + "x"*60):
            self.assertIsNone(local_dock_ack("sedang duduk di dock", ident))

    def test_no_raw_previous_history_is_echoed(self):
        result = local_dock_ack("aku sedang duduk di dock", "chat-ok")
        self.assertNotIn("PRIVATE-LOCAL-MEMORY", result)
        self.assertNotIn("C:\\Users", result)

    def test_still_strictly_protects_database_topic_from_groq(self):
        self.assertFalse(cloud_text_allowed(
            "jelaskan optimasi database PostgreSQL secara rinci"))


class _FakeFeed:
    def __init__(self):
        self.backends = []
        self.answers = []
    def publish_chat_backend(self, ident, backend):
        self.backends.append((ident, backend))
    def publish_result(self, ident, answer, *, error=False):
        self.answers.append((ident, answer, error))


class EngineAndTTSRules(unittest.TestCase):
    def setUp(self):
        self.engine = VoiceEngine.__new__(VoiceEngine)
        settings = SimpleNamespace(
            character_id="capri", assistant_enabled=False,
            groq_chat_enabled=True, llm_streaming=True,
            tts_backend="supertonic",
        )
        self.engine.settings = settings
        self.engine.assistant = SimpleNamespace(settings=settings, history=[])
        self.engine.events = queue.Queue()
        self.engine._phase = VoicePhase.IDLE
        self.engine._phase_listener = None
        self.engine._worker = None
        self.engine._cancel = None
        self.engine._visual_feed = _FakeFeed()
        self.engine._capri_avatar_last_reply_at = -1.0
        self.engine._capri_avatar_scene_pending = None
        self.engine._desktop_groq_turn = None
        self.engine._await_confirmation_audio_idle = lambda: False

    def test_local_dock_gui_ack_bypasses_cloud_and_tts_if_idle_check_false(self):
        state(self.engine.assistant).active = True
        feed = self.engine._visual_feed
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                   side_effect=AssertionError("Unexpected cloud turn")):
            self.engine._process_gui_chat(
                "chat-hello", "sedang duduk di dock",
                threading.Event(), feed, avatar_scene=None)
        self.assertEqual(feed.backends, [("chat-hello", "local")])
        self.assertEqual(len(feed.answers), 1)
        self.assertIn("dock", feed.answers[0][1].lower())
        self.assertFalse(feed.answers[0][2])
        self.assertNotIn("?", feed.answers[0][1])

    def test_local_dock_owner_not_marked_cloud_in_flight(self):
        state(self.engine.assistant).active = True
        feed = self.engine._visual_feed
        with patch("satou.voice.engine.threading.Thread") as worker:
            self.engine._handle(
                "gui_chat", ("chat-owner", "sedang duduk di dock", feed))
            self.assertIsNone(self.engine._desktop_groq_turn)
            self.assertTrue(worker.called)

    def test_unrelated_queries_keep_old_routes(self):
        self.assertIsNone(local_dock_ack(
            "jelaskan optimasi database PostgreSQL secara rinci", "chat-pg"))

    def test_smoothing_requires_explicit_true_even_without_attribute(self):
        original = SimpleNamespace(
            character_id="capri", tts_backend="supertonic",
            llm_streaming=True, supertonic_live_stream=True,
            supertonic_min_chunk_chars=0, tts_chunk_chars=145,
        )
        big = "optimasi PostgreSQL. " * 25
        self.assertIs(
            smooth_local_capri_audio(original, "qwen-local-privacy", big),
            original)
        original.capri_local_tts_smooth = False
        self.assertIs(
            smooth_local_capri_audio(original, "qwen-local-privacy", big),
            original)
        original.capri_local_tts_smooth = True
        changed = smooth_local_capri_audio(
            original, "qwen-local-privacy", big)
        self.assertIsNot(changed, original)
        self.assertEqual(changed.supertonic_min_chunk_chars, 60)

    def test_native_and_python_default_smoothing_disabled(self):
        native = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text("utf-8")
        env = (ROOT / ".env.example").read_text("utf-8")
        py = (ROOT / "satou/settings.py").read_text("utf-8")
        self.assertIn('["SATOU_CAPRI_LOCAL_TTS_SMOOTH"] = "false"', native)
        self.assertIn('SATOU_CAPRI_LOCAL_TTS_SMOOTH=false', env)
        self.assertIn('_flag("SATOU_CAPRI_LOCAL_TTS_SMOOTH", False)', py)

    def test_no_user_response_text_in_queue_pressure_diagnostics(self):
        s = (ROOT / "satou/voice/supertonic_live.py").read_text("utf-8")
        self.assertIn("synth_vs_playback=", s)
        self.assertIn("underruns_ge_1s=", s)
        self.assertIn("queue_wait_peak_ms", s)
        self.assertNotIn("queue_user_text=", s)


if __name__ == "__main__":
    unittest.main()
