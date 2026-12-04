"""S15-C6.7.2: no irreversible 8s discard of Whisper-readable audio.

Offline synthetic PCM and mocked VoiceEngine tests. No OS microphone, GPU,
network, private recordings, assistant model, or GUI process is required.
"""
from __future__ import annotations

import queue
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.mic_silence_policy import (
    MicSilencePolicy, NO_SPEECH_TIMEOUT_SECONDS, MAX_GUI_RECORD_SECONDS,
)


def engine(voice_confirmation: bool = True):
    assistant = SimpleNamespace(settings=SimpleNamespace(
        character_id="capri", mic_device="", profile=False,
        voice_confirmation=voice_confirmation,
        stt_phrase_correction=False,
        stt_contextual_correction=False,
    ))
    return VoiceEngine(assistant)


class AcousticSafetyTests(unittest.TestCase):
    def test_still_speaking_at_eight_seconds_does_not_timeout_or_discard(self):
        policy = MicSilencePolicy(started_at=0.0)
        # The user's real speech can be loud and syllabic but fail both
        # frequency/flatness tests (AGC, room echo, voice/noise mixture).
        # This lane intentionally does NOT assert a strong spectral VAD.
        from satou.voice import mic_silence_policy as mod
        pattern = (600, 850, 1120, 750, 1050, 650, 980, 730)
        with patch.object(mod, "pcm_speech_features",
                          side_effect=lambda _: (
                              pattern[next_sample[0] % len(pattern)],
                              0.29, 0.97)):
            next_sample = [0]
            for frame in range(80):  # 10.24 seconds including speech at 8
                result = policy.observe_pcm(frame * 0.128, b"pcm")
                self.assertIsNone(result, f"Mic cut off at {frame * .128:.2f}s")
                next_sample[0] += 1
        self.assertTrue(policy.acoustic_evidence)
        self.assertFalse(policy.heard_speech)
        self.assertFalse(policy.possible_speech)
        self.assertIsNone(policy.deadline(10.3))

        # After speech ends, do not wait for the hard 20-second timeout.
        with patch.object(mod, "pcm_speech_features",
                          return_value=(0, 0.0, 1.0)):
            for frame in range(80, 107):
                result = policy.observe_pcm(frame * 0.128, b"pcm")
                if result is not None:
                    break
        self.assertEqual(result, "verify")
        self.assertGreater(frame * .128, 12.0)
        self.assertIsNone(policy.deadline(19.0))  # one-shot timeout

    def test_noise_and_absolute_silence_are_still_discarded_at_eight(self):
        from satou.voice import mic_silence_policy as mod
        for rms in (0, 85, 700):
            with self.subTest(rms=rms):
                policy = MicSilencePolicy(0.0)
                # Stable 700 RMS is a fan/motor hum, not modulated speech.
                with patch.object(mod, "pcm_speech_features",
                                  return_value=(rms, 0.20, 0.98)):
                    outcomes = [
                        policy.observe_pcm(frame * 0.128, b"pcm")
                        for frame in range(70)
                    ]
                self.assertEqual([x for x in outcomes if x], ["discard"])
                self.assertFalse(policy.acoustic_evidence)

    def test_short_noise_burst_does_not_become_permanent_voice_evidence(self):
        policy = MicSilencePolicy(0.0)
        from satou.voice import mic_silence_policy as mod
        pattern = (500, 2000, 500, 500, 500, 500)
        with patch.object(mod, "pcm_speech_features",
                          side_effect=[(r, .2, .98) for r in pattern]):
            for i in range(len(pattern)):
                policy.observe_pcm(i * .128, b"pcm")
        # One impulsive event is not sufficient evidence of a real sentence.
        self.assertFalse(policy.acoustic_evidence)

    def test_hard_cap_preserved_even_if_noise_never_quiets(self):
        policy = MicSilencePolicy(0)
        policy.acoustic_evidence = True
        policy.last_acoustic_at = 19.99
        self.assertEqual(policy.deadline(MAX_GUI_RECORD_SECONDS + 0.01), "verify")
        self.assertIsNone(policy.deadline(21))

    def test_old_no_speech_time_is_not_a_kill_switch(self):
        policy = MicSilencePolicy(0)
        policy.acoustic_evidence = True
        policy.last_acoustic_at = 7.9
        self.assertIsNone(policy.deadline(NO_SPEECH_TIMEOUT_SECONDS))
        self.assertEqual(policy.deadline(11.0), "verify")


class VoiceAuthorityTests(unittest.TestCase):
    def test_fft_failure_still_tracks_raw_pcm_energy(self):
        import struct
        voice = engine()
        gate = MicSilencePolicy(0.0)
        voice._mic_silence_policy = gate
        fake_input = SimpleNamespace(
            tobytes=lambda: struct.pack("<h", 1300) * 2048)
        with patch("satou.voice.mic_silence_policy.pcm_speech_features",
                   side_effect=ValueError("bad FFT")), \
             patch("satou.voice.engine.time.monotonic",
                   return_value=0.15):
            voice._record_callback(fake_input, 2048, None, None)
        self.assertEqual(gate.observed_audio_frames, 1)
        self.assertEqual(gate.max_input_rms, 1300)
        self.assertFalse(gate.heard_speech)

    def test_verify_event_uses_same_recorder_but_requests_human_review(self):
        voice = engine()
        policy = MicSilencePolicy(0)
        voice._mic_silence_policy = policy
        voice.phase = VoicePhase.RECORDING
        with patch.object(voice, "_stop_recording") as stop:
            voice._handle("mic_silence_timeout", (policy, "verify"))
            stop.assert_called_once_with(
                discard=False, require_voice_review=True)
        # Stale event cannot end a subsequent recording.
        with patch.object(voice, "_stop_recording") as stop:
            voice._mic_silence_policy = MicSilencePolicy(1)
            voice._handle("mic_silence_timeout", (policy, "verify"))
            stop.assert_not_called()

    def test_whisper_text_is_not_sent_to_ai_without_f8(self):
        voice = engine(voice_confirmation=True)
        with patch.object(voice, "_transcribe", return_value="Buka catatan saya"):
            voice._process_turn(b"pcm", threading.Event(),
                                require_voice_review=True)
        actions = []
        while not voice.events.empty():
            actions.append(voice.events.get_nowait())
        self.assertIn(("confirm_required", "Buka catatan saya"), actions)
        self.assertFalse(any(a == "workspace_voice" for a, _ in actions))

    def test_uncertain_noise_with_whisper_hallucination_fails_closed(self):
        voice = engine(voice_confirmation=False)
        with patch.object(voice, "_transcribe", return_value="Hello?"):
            voice._process_turn(b"pcm", threading.Event(),
                                require_voice_review=True)
        actions = []
        while not voice.events.empty():
            actions.append(voice.events.get_nowait()[0])
        self.assertNotIn("confirm_required", actions)
        self.assertNotIn("workspace_voice", actions)

    def test_no_whisper_speech_never_generates_question(self):
        voice = engine()
        with patch.object(voice, "_transcribe", return_value=""):
            voice._process_turn(b"pcm", threading.Event(),
                                require_voice_review=True)
        actions = []
        while not voice.events.empty():
            actions.append(voice.events.get_nowait()[0])
        self.assertNotIn("confirm_required", actions)
        self.assertNotIn("workspace_voice", actions)

    def test_keyboard_f9_recorder_still_has_no_auto_policy(self):
        voice = engine()
        self.assertIsNone(voice._mic_silence_policy)
        self.assertFalse(voice._gui_mic_capture)


if __name__ == "__main__":
    unittest.main()
