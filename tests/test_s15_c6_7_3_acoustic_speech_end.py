"""S15 C6.7.3: uncertain speech ends after quiet, not fixed 8/20s.

Offline deterministic policy tests, no real mic, cloud, model, or user audio.
"""
from __future__ import annotations

import unittest
from unittest.mock import patch

from satou.voice.mic_silence_policy import (
    MicSilencePolicy, SILENCE_STOP_SECONDS, NO_SPEECH_TIMEOUT_SECONDS,
    MAX_GUI_RECORD_SECONDS,
)


class AcousticSpeechEndTests(unittest.TestCase):
    def test_short_utterance_verifies_3s_after_last_activity_before_eight(self):
        p = MicSilencePolicy(0.0)
        p.acoustic_evidence = True
        p.last_acoustic_at = 2.0
        self.assertIsNone(p.deadline(4.99))
        self.assertEqual(p.deadline(5.01), "verify")
        self.assertIsNone(p.deadline(8.01))

    def test_ongoing_uncertain_speech_continues_past_eight(self):
        p = MicSilencePolicy(0.0)
        p.acoustic_evidence = True
        for now in (2.0, 7.9, 10.0, 16.0):
            p.last_acoustic_at = now
            self.assertIsNone(p.deadline(now + 0.5))
        self.assertEqual(p.deadline(19.01), "verify")

    def test_empty_recording_still_discards_after_eight(self):
        p = MicSilencePolicy(0.0)
        self.assertIsNone(p.deadline(7.99))
        self.assertEqual(p.deadline(NO_SPEECH_TIMEOUT_SECONDS + 0.01),
                         "discard")

    def test_steady_noise_without_acoustic_evidence_still_discards(self):
        p = MicSilencePolicy(0.0)
        p.max_input_rms = 1500
        p.observed_audio_frames = 65
        self.assertEqual(p.deadline(8.01), "discard")

    def test_strong_and_possible_speech_keep_original_submit(self):
        for field, timestamp in (("heard_speech", "last_voiced_at"),
                                 ("possible_speech", "last_possible_at")):
            with self.subTest(field=field):
                p = MicSilencePolicy(0.0)
                setattr(p, field, True)
                setattr(p, timestamp, 1.5)
                p.acoustic_evidence = True
                p.last_acoustic_at = 1.0
                self.assertIsNone(p.deadline(4.49))
                self.assertEqual(p.deadline(4.51), "submit")

    def test_hard_cap_unchanged_if_dynamic_audio_never_stops(self):
        p = MicSilencePolicy(0.0)
        p.acoustic_evidence = True
        p.last_acoustic_at = 19.9
        self.assertIsNone(p.deadline(19.99))
        self.assertEqual(p.deadline(MAX_GUI_RECORD_SECONDS + .01), "verify")

    def test_synthetic_fft_rejected_short_utterance(self):
        from satou.voice import mic_silence_policy as mod
        p = MicSilencePolicy(0.0)
        signal = (600, 850, 1150, 710, 980, 650, 1100, 740)
        frames = [*signal] * 3  # ~3 seconds of changing audio
        with patch.object(mod, "pcm_speech_features",
                          side_effect=lambda _: (frames.pop(0), .25, .98)):
            for i in range(24):
                self.assertIsNone(p.observe_pcm(i * .128, b"pcm"))
        self.assertTrue(p.acoustic_evidence)
        self.assertFalse(p.heard_speech or p.possible_speech)
        with patch.object(mod, "pcm_speech_features",
                          return_value=(0, 0.0, 1.0)):
            outcome = None
            for i in range(24, 70):
                outcome = p.observe_pcm(i * .128, b"pcm")
                if outcome:
                    break
        self.assertEqual(outcome, "verify")
        self.assertLess(i * .128, 8.0)


if __name__ == "__main__":
    unittest.main()
