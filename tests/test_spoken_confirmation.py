"""Offline regression tests for spoken confirmation (v4.3)."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.confirmation import spoken_confirmation_prompt


class SpokenConfirmationTests(unittest.TestCase):
    def engine(self):
        settings = SimpleNamespace(
            voice_spoken_confirmation=True,
            voice_confirmation=True,
            voice_confirm_logprob=-0.85,
            stt_phrase_correction=False,
            tts_backend="windows",
            piper_model="",
            llm_streaming=False,
            profile=False,
            name="Satou",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        engine = VoiceEngine(assistant)
        engine.phase = VoicePhase.PROCESSING
        return engine, assistant

    def test_prompt_is_bounded_and_contains_controls(self):
        phrase = spoken_confirmation_prompt("abc " * 100)
        self.assertLess(len(phrase), 310)
        self.assertIn("F delapan", phrase)
        self.assertIn("F sembilan", phrase)
        self.assertIn("Escape", phrase)

    def test_confirmation_uses_tts_not_llm(self):
        engine, assistant = self.engine()
        called = []
        def fake_speak(text, settings, cancel):
            called.append((text, cancel))
            return "piper"
        with patch("satou.voice.tts.speak", side_effect=fake_speak):
            engine._handle("confirm_required", "Kalimat sulit.")
            engine._confirmation_worker.join(timeout=2)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(len(called), 1)
        self.assertIn("Kalimat sulit", called[0][0])
        assistant.reply.assert_not_called()

    def test_f9_cancels_prompt_before_rerecord(self):
        engine, assistant = self.engine()
        blocked = threading.Event()
        started = threading.Event()
        def fake_speak(text, settings, cancel):
            started.set()
            blocked.wait(2)
            return "piper"
        with patch("satou.voice.tts.speak", side_effect=fake_speak), \
             patch.object(engine, "_start_recording", side_effect=lambda: setattr(engine, "phase", VoicePhase.RECORDING)):
            engine._handle("confirm_required", "Ucapan meragukan.")
            self.assertTrue(started.wait(1))
            prompt_cancel = engine._confirmation_cancel
            engine._handle("f9")
            self.assertTrue(prompt_cancel.is_set())
            blocked.set()
            engine._confirmation_worker.join(2)
        self.assertEqual(engine.phase, VoicePhase.RECORDING)
        assistant.reply.assert_not_called()

    def test_esc_cancels_prompt_and_transcript(self):
        engine, assistant = self.engine()
        with patch("satou.voice.tts.speak", return_value="piper"):
            engine._handle("confirm_required", "Ucapan sulit.")
            engine._handle("esc")
            engine._confirmation_worker.join(2)
        self.assertTrue(engine._confirmation_cancel.is_set())
        self.assertIsNone(engine._pending_transcript)
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        assistant.reply.assert_not_called()

    def test_f8_cancels_prompt_then_accepts_once(self):
        engine, assistant = self.engine()
        with patch("satou.voice.tts.speak", return_value="piper"), \
             patch.object(engine, "_speak"):
            engine._handle("confirm_required", "Ucapan sulit.")
            engine._handle("f8")
            engine._worker.join(2)
            engine._confirmation_worker.join(2)
        self.assertTrue(engine._confirmation_cancel.is_set())
        assistant.reply.assert_called_once_with("Ucapan sulit.")

    def test_spoken_prompt_can_be_disabled(self):
        engine, assistant = self.engine()
        engine.settings.voice_spoken_confirmation = False
        with patch("satou.voice.tts.speak") as speak:
            engine._handle("confirm_required", "Ucapan sulit.")
        speak.assert_not_called()
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)


if __name__ == "__main__":
    unittest.main()
