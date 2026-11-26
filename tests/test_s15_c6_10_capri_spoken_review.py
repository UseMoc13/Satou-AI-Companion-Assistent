"""S15 C6.10: Capri asks natural review in its bubble *and* local TTS.

No cloud, microphone, actual speaker, or model is required for these tests.
"""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.voice.confirmation_style import review_spoken_text
from satou.voice.engine import VoiceEngine, VoicePhase


class SpokenCapriReviewTests(unittest.TestCase):
    def make_engine(self, spoken=True):
        settings = SimpleNamespace(
            character_id="capri", voice_spoken_confirmation=spoken,
            voice_compact_confirmation=False, profile=False,
            voice_intent_clarity_guard_enabled=False,
        )
        engine = VoiceEngine(SimpleNamespace(settings=settings))
        engine._visual_feed = MagicMock()
        engine.phase = VoicePhase.PROCESSING
        return engine

    def test_bounded_spoken_text_uses_natural_words_not_keyboard_instructions(self):
        sentence = review_spoken_text("Hmm, aku kurang yakin. Ini benar?", "Halo Laravel")
        self.assertIn("Halo Laravel", sentence)
        self.assertNotIn("F8", sentence)
        self.assertNotIn("F7", sentence)
        self.assertNotIn("Escape", sentence)
        long_text = "kata " * 50
        self.assertNotIn(long_text, review_spoken_text("Aku salah dengar?", long_text))
        self.assertIn("bubble", review_spoken_text("Aku salah dengar?", long_text))

    def test_confirm_required_speaks_same_natural_dialogue_as_bubble(self):
        engine = self.make_engine()
        captured = []
        def fake_speak(text, settings, cancel, **kwargs):
            captured.append((text, kwargs))
            return "mock"
        with patch("satou.voice.tts.speak", side_effect=fake_speak):
            engine._handle("confirm_required", "Halo Laravel")
            worker = engine._confirmation_worker
            self.assertIsNotNone(worker)
            worker.join(timeout=1)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(len(captured), 2)
        self.assertTrue(captured[0][1].get("review_template"))
        self.assertFalse(captured[1][1].get("review_template", False))
        self.assertIn("Halo Laravel", captured[1][0])
        self.assertNotIn("F delapan", " ".join(item[0] for item in captured))
        self.assertNotIn("Tekan F", " ".join(item[0] for item in captured))
        args = engine._visual_feed.publish_voice_confirmation.call_args.args
        self.assertIn("Halo Laravel", args[2])
        self.assertIn(captured[0][0], args[2])

    def test_empty_whisper_has_natural_spoken_retry_invitation(self):
        engine = self.make_engine()
        heard = []
        with patch("satou.voice.tts.speak", side_effect=lambda txt, *_, **kw: heard.append(txt)):
            engine._handle("confirm_required", "")
            engine._confirmation_worker.join(timeout=1)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertTrue(heard)
        self.assertNotIn("F9", heard[0])
        self.assertNotIn("Tekan", heard[0])

    def test_spoken_confirmation_off_keeps_review_silent(self):
        engine = self.make_engine(False)
        with patch("satou.voice.tts.speak") as speak:
            engine._handle("confirm_required", "Halo")
            self.assertIsNone(engine._confirmation_worker)
            speak.assert_not_called()
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)

    def test_edit_start_pauses_audio_but_keeps_transcript_pending(self):
        engine = self.make_engine()
        heard = threading.Event()
        cancelled = threading.Event()
        def fake_speak(text, settings, cancel, **kwargs):
            heard.set()
            if cancel.wait(timeout=1):
                cancelled.set()
            return "mock"
        with patch("satou.voice.tts.speak", side_effect=fake_speak):
            engine._handle("confirm_required", "Halo Laravel")
            self.assertTrue(heard.wait(1))
            ident = engine._gui_confirmation_id
            engine._handle("gui_voice_confirmation", (
                ident, "pause", "", engine._visual_feed))
            engine._confirmation_worker.join(timeout=1)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Halo Laravel")
        self.assertEqual(engine._gui_confirmation_id, ident)

    def test_batal_cancels_review_audio_without_sending_ai_turn(self):
        engine = self.make_engine()
        begun = threading.Event()
        cancel_seen = threading.Event()
        def fake_speak(text, settings, cancel, **kwargs):
            begun.set()
            if cancel.wait(timeout=1):
                cancel_seen.set()
            return "mock"
        with patch("satou.voice.tts.speak", side_effect=fake_speak):
            engine._handle("confirm_required", "kata")
            self.assertTrue(begun.wait(1))
            engine._handle("esc")
            engine._confirmation_worker.join(timeout=1)
        self.assertTrue(cancel_seen.is_set())
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertIsNone(engine._pending_transcript)


if __name__ == "__main__":
    unittest.main()
