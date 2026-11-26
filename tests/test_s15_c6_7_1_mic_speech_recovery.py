"""S15-C6.7.1: regression for owner voice discarded at the 8-second timeout.

Real owner evidence: Whisper transcribes the same microphone when manually
stopped; the previous spectral gate produced zero accepted speech evidence.
These tests use only synthetic PCM and never access the mic or network.
"""
from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np
from types import SimpleNamespace

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.mic_silence_policy import (
    MAX_GUI_RECORD_SECONDS, NO_SPEECH_TIMEOUT_SECONDS, MicSilencePolicy,
)
from test_s15_c6_7_noise_resilient_mic import (
    ambient_hiss, constant_fan, near_voice, pcm, rumbling_traffic,
)


class SpeechRecoveryTests(unittest.TestCase):
    def test_ambiguous_speech_is_not_discarded_at_eight_seconds(self):
        # Strict confidence can be False (e.g. AGC or distant headset), but
        # rhythmic speech-like evidence should still go to existing Whisper.
        gate = MicSilencePolicy(started_at=0.0, possible_speech=True,
                                last_possible_at=7.95)
        self.assertFalse(gate.heard_speech)
        self.assertIsNone(gate.deadline(7.99))
        # C6.7.3: 8s is for an empty Mic, not an active possible
        # utterance; wait until three seconds after last possible speech.
        self.assertIsNone(gate.deadline(NO_SPEECH_TIMEOUT_SECONDS + 0.01))
        self.assertEqual(gate.deadline(10.96), "submit")
        self.assertIsNone(gate.deadline(11.0))

    def test_real_weak_speech_shape_submits_even_when_strong_gate_rejects(self):
        # Reproduce an AGC microphone in a noisy room: quiet user speech is
        # acoustically plausible but stays below the calibrated strong-RMS
        # threshold. Old C6.7 discarded these bytes at 8s; C6.7.1 must
        # preserve them for the existing Whisper/VAD pipeline.
        signals = ([(2200, .40, .56)] * 4 +
                   [(1100, .55, .48), (1300, .55, .48),
                    (1150, .55, .48), (1250, .55, .48)] * 3)
        gate = MicSilencePolicy(started_at=0.0)
        with patch("satou.voice.mic_silence_policy.pcm_speech_features",
                   side_effect=signals):
            for frame in range(len(signals)):
                self.assertIsNone(gate.observe_pcm(frame * .128, b"pcm"))
        self.assertTrue(gate.possible_speech)
        self.assertFalse(gate.heard_speech)
        self.assertEqual(gate.deadline(8.01), "submit")

    def test_without_voice_evidence_noise_still_discarded(self):
        gate = MicSilencePolicy(started_at=0.0)
        self.assertEqual(gate.deadline(8.01), "discard")
        gate = MicSilencePolicy(started_at=0.0)
        self.assertEqual(gate.deadline(MAX_GUI_RECORD_SECONDS + 0.01),
                         "discard")

    def test_voice_starts_immediately_during_noise_calibration(self):
        gate = MicSilencePolicy(started_at=0.0)
        for frame in range(16):
            gate.observe_pcm(frame * .128, near_voice(frame, background=False))
        self.assertTrue(gate.heard_speech or gate.possible_speech,
                        "First spoken frames cannot be calibrated away as ambient noise")

    def test_voice_starts_after_calibration_with_no_initial_callbacks(self):
        # This matches the old C6.7 failing test: the first synthetic frame
        # starts at .64s, so the voice MUST NOT seed a gigantic noise floor.
        gate = MicSilencePolicy(started_at=0.0)
        for frame in range(5, 18):
            gate.observe_pcm(frame * .128, near_voice(frame))
        self.assertTrue(gate.heard_speech or gate.possible_speech)
        self.assertEqual(gate.deadline(MAX_GUI_RECORD_SECONDS + .01), "submit")

    def test_soft_user_voice_over_road_noise_is_processed(self):
        # Small real microphone voice amplitude amid a much louder road
        # recording. Whisper already handles the manually submitted PCM,
        # so automatic detection must not irreversibly erase it at 8s.
        gate = MicSilencePolicy(started_at=0.0)
        actions = []
        for frame in range(65):
            noise = np.frombuffer(rumbling_traffic(frame),
                                  dtype="<i2").astype(np.float32)
            if 5 <= frame < 20:
                voice = np.frombuffer(near_voice(frame, background=False),
                                      dtype="<i2").astype(np.float32)
                signal = pcm(noise + voice * 0.25)
            else:
                signal = rumbling_traffic(frame)
            outcome = gate.observe_pcm(frame * .128, signal)
            if outcome:
                actions.append((outcome, frame * .128))
        self.assertTrue(gate.heard_speech or gate.possible_speech)
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0][0], "submit")
        self.assertLess(actions[0][1], 8.0)

    def test_noise_remains_no_speech_after_start(self):
        for noise in (rumbling_traffic, ambient_hiss):
            with self.subTest(noise=noise.__name__):
                gate = MicSilencePolicy(started_at=0.0)
                responses = []
                for frame in range(70):
                    result = gate.observe_pcm(frame * .128, noise(frame))
                    if result:
                        responses.append(result)
                self.assertEqual(responses, ["discard"])
                self.assertFalse(gate.possible_speech)

    def test_constant_fan_after_initial_noise_stays_discard(self):
        gate = MicSilencePolicy(started_at=0.0)
        actions = []
        for frame in range(70):
            sound = rumbling_traffic(frame) if frame < 5 else constant_fan(frame)
            action = gate.observe_pcm(frame * .128, sound)
            if action:
                actions.append(action)
        self.assertEqual(actions, ["discard"])

    def test_ambiguous_voice_triggers_stop_with_processing_not_discard(self):
        assistant = SimpleNamespace(
            settings=SimpleNamespace(character_id="capri", mic_device="",
                                     profile=False))
        engine = VoiceEngine(assistant)
        gate = MicSilencePolicy(started_at=0.0, possible_speech=True)
        engine._mic_silence_policy = gate
        engine.phase = VoicePhase.RECORDING
        with patch.object(engine, "_stop_recording") as stop:
            engine._handle("mic_silence_timeout", (gate, "submit"))
            stop.assert_called_once_with(discard=False)

    def test_manually_stopped_recording_never_uses_auto_discard(self):
        assistant = SimpleNamespace(
            settings=SimpleNamespace(character_id="capri", mic_device="",
                                     profile=False))
        engine = VoiceEngine(assistant)
        engine._gui_mic_capture = False
        # Same manual F9 ownership as C6.6; no spectral policy is installed.
        self.assertIsNone(engine._mic_silence_policy)


if __name__ == "__main__":
    unittest.main()
