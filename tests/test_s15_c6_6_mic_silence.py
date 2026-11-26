"""S15-C6.6: offline silence auto-stop; no audio device or cloud access."""
from __future__ import annotations

import struct
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.mic_silence_policy import (
    MicSilencePolicy, sampled_pcm_rms, SILENCE_STOP_SECONDS,
    NO_SPEECH_TIMEOUT_SECONDS,
)


class SilencePolicyTests(unittest.TestCase):
    def test_energy_is_local_deterministic_pcm16(self):
        silence = b"\x00\x00" * 2048
        loud = struct.pack("<h", 1000) * 2048
        self.assertEqual(sampled_pcm_rms(silence), 0)
        self.assertEqual(sampled_pcm_rms(loud), 1000)
        self.assertEqual(sampled_pcm_rms(b""), 0)
        self.assertEqual(sampled_pcm_rms(b"\xff"), 0)

    def test_three_seconds_quiet_after_real_speech_stops_once(self):
        policy = MicSilencePolicy(started_at=10.0)
        self.assertIsNone(policy.observe(10.1, 900))
        self.assertIsNone(policy.observe(10.36, 900))
        self.assertTrue(policy.heard_speech)
        self.assertIsNone(policy.observe(12.8, 0))
        self.assertEqual(policy.observe(13.37, 0), "submit")
        self.assertIsNone(policy.observe(17, 0))
        self.assertEqual(SILENCE_STOP_SECONDS, 3.0)

    def test_speech_restarts_silence_countdown(self):
        policy = MicSilencePolicy(started_at=0.0)
        policy.observe(0.1, 800)
        policy.observe(0.35, 800)
        policy.observe(2.5, 0)
        policy.observe(2.6, 800)
        policy.observe(2.85, 800)
        self.assertIsNone(policy.observe(5.5, 0))
        self.assertEqual(policy.observe(5.9, 0), "submit")

    def test_initial_silence_discards_without_asking_ai(self):
        policy = MicSilencePolicy(started_at=1.0)
        self.assertIsNone(policy.observe(8.8, 0))
        self.assertEqual(policy.observe(9.01, 0), "discard")
        self.assertFalse(policy.heard_speech)
        self.assertIsNone(policy.observe(10, 0))
        self.assertEqual(NO_SPEECH_TIMEOUT_SECONDS, 8.0)

    def test_short_noise_does_not_count_as_voice(self):
        policy = MicSilencePolicy(started_at=0.0)
        policy.observe(0.0, 2000)
        policy.observe(0.10, 0)
        self.assertFalse(policy.heard_speech)
        self.assertEqual(policy.observe(8.2, 0), "discard")


class VoiceEngineSilenceIntegrationTests(unittest.TestCase):
    def engine(self):
        assistant = SimpleNamespace(settings=SimpleNamespace(
            character_id="capri", mic_device="", profile=False,
            mic_auto_stop_experimental=True))
        return VoiceEngine(assistant)

    def test_gui_capture_only_arms_vad_for_existing_recorder(self):
        engine = self.engine()
        class FakeStream:
            def start(self): pass
            def stop(self): pass
            def close(self): pass
        import sys
        fake_sounddevice = SimpleNamespace(InputStream=lambda **kw: FakeStream())
        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice}):
            engine._start_recording()
            self.assertIsNone(engine._mic_silence_policy)
            engine._stop_recording(discard=True)
            engine._gui_mic_capture = True
            engine._start_recording()
            self.assertIsInstance(engine._mic_silence_policy, MicSilencePolicy)
            self.assertEqual(engine.phase, VoicePhase.RECORDING)
            engine._stop_recording(discard=True)
        self.assertIsNone(engine._mic_silence_policy)
        self.assertFalse(engine._gui_mic_capture)

    def test_audio_callback_only_queues_timeout(self):
        engine = self.engine()
        policy = MicSilencePolicy(started_at=0.0)
        engine._mic_silence_policy = policy
        fake_audio = SimpleNamespace(tobytes=lambda: struct.pack("<h", 1000) * 2048)
        silent = SimpleNamespace(tobytes=lambda: b"\x00\x00" * 2048)
        # C6.7: spectral analysis is exercised in its own noise fixtures.
        # This integration check only asserts that callback results enqueue
        # an event without stopping the sounddevice stream on that thread.
        with patch("satou.voice.engine.time.monotonic",
                   side_effect=[0.10, 0.40, 3.50]), \
             patch.object(policy, "observe_pcm",
                          side_effect=[None, None, "submit"]):
            engine._record_callback(fake_audio, 2048, None, None)
            engine._record_callback(fake_audio, 2048, None, None)
            engine._record_callback(silent, 2048, None, None)
        action, payload = engine.events.get_nowait()
        self.assertEqual(action, "mic_silence_timeout")
        self.assertIs(payload[0], policy)
        self.assertEqual(payload[1], "submit")
        self.assertEqual(engine.phase, VoicePhase.IDLE)  # no stop in callback

    def test_owner_stops_only_matching_recording_policy(self):
        engine = self.engine()
        policy = MicSilencePolicy(0)
        engine._mic_silence_policy = policy
        engine.phase = VoicePhase.RECORDING
        with patch.object(engine, "_stop_recording") as stop:
            engine._handle("mic_silence_timeout", (MicSilencePolicy(0), "submit"))
            stop.assert_not_called()
            engine._handle("mic_silence_timeout", (policy, "submit"))
            stop.assert_called_once_with(discard=False)

    def test_faulty_audio_close_does_not_crash_voice_owner(self):
        engine = self.engine()
        policy = MicSilencePolicy(0)
        engine._mic_silence_policy = policy
        engine._gui_mic_capture = True
        engine.phase = VoicePhase.RECORDING
        with patch.object(engine, "_stop_recording",
                          side_effect=OSError("device error")), \
             patch.object(engine, "_close_recording", return_value=b""):
            self.assertTrue(engine._handle("mic_silence_timeout",
                                          (policy, "submit")))
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertIsNone(engine._mic_silence_policy)
        self.assertFalse(engine._gui_mic_capture)

    def test_timeout_discard_for_no_speech(self):
        engine = self.engine()
        policy = MicSilencePolicy(0)
        engine._mic_silence_policy = policy
        engine.phase = VoicePhase.RECORDING
        with patch.object(engine, "_stop_recording") as stop:
            engine._handle("mic_silence_timeout", (policy, "discard"))
            stop.assert_called_once_with(discard=True)


if __name__ == "__main__":
    unittest.main()
