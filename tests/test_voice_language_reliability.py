"""S6a: protect uncertain auto language without altering fixed STT."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.language_reliability import needs_language_confirmation


class LanguageReliabilityRulesTests(unittest.TestCase):
    def test_fixed_never_requires_extra_language_confirmation(self):
        self.assertFalse(needs_language_confirmation("fixed", "vi", 0.01))
        self.assertFalse(needs_language_confirmation("fixed", None, None))

    def test_auto_low_score_or_unexpected_language_requires_confirmation(self):
        self.assertTrue(needs_language_confirmation("auto", "vi", 0.21))
        self.assertTrue(needs_language_confirmation("auto", "id", 0.22))
        self.assertTrue(needs_language_confirmation("auto", "en", 0.42))
        self.assertTrue(needs_language_confirmation("auto", "id", None))
        self.assertTrue(needs_language_confirmation("auto", None, 0.99))
        self.assertTrue(needs_language_confirmation("auto", "en", float("nan")))

    def test_auto_high_score_is_not_held(self):
        self.assertFalse(needs_language_confirmation("auto", "en", 0.51))
        self.assertFalse(needs_language_confirmation("auto", "id", 0.91))
        self.assertFalse(needs_language_confirmation("auto", "id", 0.45))

    def test_opt_out_skips_extra_confirmation(self):
        self.assertFalse(needs_language_confirmation("auto", "vi", 0.1, enabled=False))


class LanguageReliabilityFlowTests(unittest.TestCase):
    def create_engine(self, *, auto=True, enabled=True):
        settings = SimpleNamespace(
            name="Satou", profile=False, voice_confirmation=enabled,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            stt_contextual_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        engine = VoiceEngine(assistant)
        engine.phase = VoicePhase.PROCESSING
        return engine, assistant

    def test_auto_low_language_score_never_reaches_llm_without_f8(self):
        engine, assistant = self.create_engine()
        def transcribe(_):
            engine._last_stt_score = -0.25
            engine._last_stt_language_uncertain = True
            return "I'm currently playing Hollow Knight."
        with patch.object(engine, "_transcribe", side_effect=transcribe):
            engine._process_turn(b"fake", engine._cancel)
        for name, payload in list(engine.events.queue):
            engine._handle(name, payload)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        assistant.reply.assert_not_called()
        self.assertIn("Hollow Knight", engine._pending_transcript)

    def test_approved_auto_transcript_is_forwarded_once(self):
        engine, assistant = self.create_engine()
        engine._pending_transcript = "I'm currently playing Hollow Knight."
        engine.phase = VoicePhase.CONFIRMING
        with patch.object(engine, "_speak"):
            engine._handle("f8")
            engine._worker.join(timeout=3)
        assistant.reply.assert_called_once_with("I'm currently playing Hollow Knight.")

    def test_cancelled_auto_transcript_never_reaches_llm(self):
        engine, assistant = self.create_engine()
        engine.phase = VoicePhase.CONFIRMING
        engine._pending_transcript = "Possibly wrong"
        engine._handle("esc")
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        assistant.reply.assert_not_called()

    def test_non_auto_default_does_not_add_confirmation(self):
        engine, assistant = self.create_engine()
        def transcribe(_):
            engine._last_stt_score = -0.25
            engine._last_stt_language_uncertain = False
            return "Buka Visual Studio Code"
        with patch.object(engine, "_transcribe", side_effect=transcribe), patch.object(engine, "_speak"):
            engine._process_turn(b"fake", engine._cancel)
        assistant.reply.assert_called_once_with("Buka Visual Studio Code")
        self.assertNotIn("confirm_required", [name for name, _ in list(engine.events.queue)])


if __name__ == "__main__":
    unittest.main()
