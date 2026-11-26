"""S15-C6.7: deterministic noise resistance, voice and deadline tests.

No microphone, keyboard hook, model, network or user audio is required.
Synthetic PCM16 at the existing 16 kHz mono/2048-frame recording format.
"""
from __future__ import annotations

import unittest

import numpy as np

from satou.voice.mic_silence_policy import (
    MAX_GUI_RECORD_SECONDS, NO_SPEECH_TIMEOUT_SECONDS,
    SILENCE_STOP_SECONDS, MicSilencePolicy, pcm_speech_features,
)

RATE = 16000
SIZE = 2048
T = np.arange(SIZE, dtype=np.float32) / RATE


def pcm(samples) -> bytes:
    return np.clip(np.asarray(samples), -32000, 32000).astype("<i2").tobytes()


def rumbling_traffic(frame: int) -> bytes:
    rng = np.random.default_rng(frame)
    # Heavy low-end road/engine rumble plus broadband ambient hiss.
    return pcm(2400 * np.sin(2 * np.pi * 70 * T + frame * .4) +
               rng.normal(0, 650, SIZE))


def constant_fan(frame: int) -> bytes:
    # Constant tonal noise IN the speech band, starting after calibration:
    # amplitude alone must not be accepted as a spoken syllable.
    return pcm(2800 * np.sin(2 * np.pi * 900 * T + frame * .7))


def ambient_hiss(frame: int) -> bytes:
    rng = np.random.default_rng(1000 + frame)
    return pcm(rng.normal(0, 1600, SIZE))


def near_voice(frame: int, *, background=True) -> bytes:
    # A reproducible *speech-like* signal: multiple harmonics and a
    # syllabic envelope that changes every 128 ms, unlike a steady motor.
    envelope = (1.0, .83, 1.24, .91, 1.32, .86, 1.16, .82)
    gain = 6800 * envelope[frame % len(envelope)]
    base = (np.sin(2 * np.pi * 220 * T + frame * .17) +
            .55 * np.sin(2 * np.pi * 440 * T + frame * .31) +
            .26 * np.sin(2 * np.pi * 880 * T + frame * .39) +
            .18 * np.sin(2 * np.pi * 1320 * T + frame * .15))
    if background:
        rng = np.random.default_rng(300 + frame)
        base = gain * base + 1700 * np.sin(2 * np.pi * 70 * T) + rng.normal(0, 440, SIZE)
    else:
        base = gain * base
    return pcm(base)


class NoiseAwareMicTests(unittest.TestCase):
    def test_spectral_signal_separates_traffic_hiss_and_voice(self):
        _, band_traffic, _ = pcm_speech_features(rumbling_traffic(0))
        _, band_hiss, _ = pcm_speech_features(ambient_hiss(0))
        voice_rms, voice_band, _ = pcm_speech_features(near_voice(1))
        self.assertLess(band_traffic, .60)
        self.assertLess(band_hiss, .60)
        self.assertGreater(voice_rms, 1000)
        self.assertGreater(voice_band, .60)

    def test_continuous_loud_traffic_discarded_after_eight_seconds(self):
        gate = MicSilencePolicy(started_at=0.0)
        actions = []
        for frame in range(85):
            outcome = gate.observe_pcm(frame * .128, rumbling_traffic(frame))
            if outcome is not None:
                actions.append(outcome)
        self.assertEqual(actions, ["discard"])
        self.assertFalse(gate.heard_speech)
        self.assertAlmostEqual(NO_SPEECH_TIMEOUT_SECONDS, 8.0)

    def test_constant_in_band_fan_not_classified_as_speech(self):
        gate = MicSilencePolicy(started_at=0.0)
        actions = []
        for frame in range(85):
            sound = rumbling_traffic(frame) if frame < 5 else constant_fan(frame)
            outcome = gate.observe_pcm(frame * .128, sound)
            if outcome is not None:
                actions.append(outcome)
        self.assertEqual(actions, ["discard"])
        self.assertFalse(gate.heard_speech)

    def test_realistic_near_voice_over_traffic_then_noise_auto_submits(self):
        gate = MicSilencePolicy(started_at=0.0)
        actions = []
        for frame in range(52):
            when = frame * .128
            sound = (near_voice(frame) if 5 <= frame < 16 else
                     rumbling_traffic(frame))
            outcome = gate.observe_pcm(when, sound)
            if outcome:
                actions.append((outcome, when))
        self.assertTrue(gate.heard_speech)
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0][0], "submit")
        self.assertGreaterEqual(actions[0][1], 4.5)
        self.assertLess(actions[0][1], 6.0)
        self.assertEqual(SILENCE_STOP_SECONDS, 3.0)

    def test_loudness_after_speech_does_not_reset_silence_timer(self):
        gate = MicSilencePolicy(started_at=0.0)
        for i in range(5):
            gate.observe_pcm(i * .128, rumbling_traffic(i))
        for i in range(5, 17):
            gate.observe_pcm(i * .128, near_voice(i))
        self.assertTrue(gate.heard_speech)
        result = None
        for i in range(17, 60):
            sound = ambient_hiss(i) if i % 2 else rumbling_traffic(i)
            result = gate.observe_pcm(i * .128, sound)
            if result is not None:
                break
        self.assertEqual(result, "submit")

    def test_hard_limit_even_for_persistent_voice_like_sound(self):
        gate = MicSilencePolicy(started_at=0.0)
        for frame in range(5, 18):
            gate.observe_pcm(frame * .128, near_voice(frame))
        self.assertTrue(gate.heard_speech)
        self.assertEqual(gate.deadline(MAX_GUI_RECORD_SECONDS + .01), "submit")
        self.assertIsNone(gate.deadline(MAX_GUI_RECORD_SECONDS + 1))
        self.assertEqual(MAX_GUI_RECORD_SECONDS, 20.0)

    def test_driver_callback_stops_still_expires(self):
        gate = MicSilencePolicy(started_at=0.0)
        self.assertIsNone(gate.deadline(7.9))
        self.assertEqual(gate.deadline(8.01), "discard")
        self.assertIsNone(gate.deadline(9.0))

    def test_bad_or_dc_pcm_never_counts_as_voice(self):
        gate = MicSilencePolicy(started_at=0.0)
        self.assertEqual(pcm_speech_features(b"\x00"), (0, 0.0, 1.0))
        actions = []
        for frame in range(67):
            result = gate.observe_pcm(frame * .128,
                                      b"\x00\x00" * SIZE)
            if result is not None:
                actions.append(result)
        self.assertEqual(actions, ["discard"])
        self.assertFalse(gate.heard_speech)


if __name__ == "__main__":
    unittest.main()
