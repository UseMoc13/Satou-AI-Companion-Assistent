"""S3 regression tests: proposals require user consent, never rewrite silently."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.contextual_corrector import propose_correction, proposal_prompt
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.vocabulary import load_vocabulary


class CorrectionProposalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocabulary = load_vocabulary()

    def test_game_alias_with_context(self):
        proposal = propose_correction("Aku main ark nights tadi.", self.vocabulary)
        self.assertIsNotNone(proposal)
        self.assertEqual(proposal.proposed, "Aku main Arknights tadi.")
        self.assertEqual(proposal.original, "Aku main ark nights tadi.")
        self.assertIn("F8", proposal_prompt(proposal))

    def test_nongame_expression_untouched(self):
        self.assertIsNone(propose_correction("It's a hollow night outside.", self.vocabulary))
        self.assertIsNone(propose_correction("weathering waves on a beach", self.vocabulary))
        self.assertIsNone(propose_correction("ark nightlife in the city", self.vocabulary))

    def test_already_correct_transcript_untouched(self):
        self.assertIsNone(propose_correction("Aku main Arknights.", self.vocabulary))

    def test_multiple_ambiguous_candidates_do_not_guess(self):
        self.assertIsNone(propose_correction(
            "Aku main ark night dan weathering waves.", self.vocabulary
        ))

    def test_repeated_aliases_not_auto_rewritten(self):
        self.assertIsNone(propose_correction(
            "Aku main ark night, ark night terus.", self.vocabulary
        ))

    def test_confirmed_alias_still_requires_confirmation(self):
        data = {"groups": {}, "suggested_aliases": [],
                "confirmed_aliases": [{"heard": "mai geim", "canonical": "My Game"}]}
        proposal = propose_correction("Please open mai geim.", data)
        self.assertEqual(proposal.proposed, "Please open My Game.")
        self.assertEqual(proposal.source, "confirmed_aliases")


class CorrectionVoiceFlowTests(unittest.TestCase):
    def make_engine(self, enabled=True):
        settings = SimpleNamespace(
            name="Satou", profile=False, voice_confirmation=True,
            stt_contextual_correction=enabled, voice_spoken_confirmation=False,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        engine = VoiceEngine(assistant)
        engine.phase = VoicePhase.PROCESSING
        return engine, assistant

    def process_alias(self, enabled=True):
        engine, assistant = self.make_engine(enabled=enabled)
        def fake_transcribe(_):
            engine._last_stt_score = -0.2
            return "Aku main ark night."
        with patch.object(engine, "_transcribe", side_effect=fake_transcribe), patch.object(engine, "_speak"):
            engine._process_turn(b"audio", engine._cancel)
        while not engine.events.empty():
            event, payload = engine.events.get_nowait()
            engine._handle(event, payload)
        return engine, assistant

    def test_proposal_blocks_llm_until_f8(self):
        engine, assistant = self.process_alias()
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Aku main Arknights.")
        assistant.reply.assert_not_called()
        with patch.object(engine, "_speak"):
            engine._handle("f8")
            engine._worker.join(timeout=2)
        assistant.reply.assert_called_once_with("Aku main Arknights.")

    def test_cancel_discards_suggestion(self):
        engine, assistant = self.process_alias()
        engine._handle("esc")
        assistant.reply.assert_not_called()
        self.assertIsNone(engine._pending_transcript)

    def test_retry_discards_suggestion(self):
        engine, assistant = self.process_alias()
        with patch.object(engine, "_start_recording") as start:
            engine._handle("f9")
        start.assert_called_once_with()
        assistant.reply.assert_not_called()

    def test_opt_out_preserves_raw_transcript(self):
        engine, assistant = self.process_alias(enabled=False)
        assistant.reply.assert_called_once_with("Aku main ark night.")


if __name__ == "__main__":
    unittest.main()
