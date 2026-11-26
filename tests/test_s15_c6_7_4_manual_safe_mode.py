"""C6.7.4: GUI Mic auto-stop is an opt-in experimental setting.

All tests are offline, with a mocked PortAudio stream. The user must
confirm actual Windows microphone and desktop settings behavior.
"""
from __future__ import annotations

import struct
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.mic_silence_policy import MicSilencePolicy


class FakeStream:
    def start(self): pass
    def stop(self): pass
    def close(self): pass


def make_engine(flag=None):
    values = {"character_id": "capri", "mic_device": "", "profile": False}
    if flag is not None:
        values["mic_auto_stop_experimental"] = flag
    return VoiceEngine(SimpleNamespace(settings=SimpleNamespace(**values)))


class ManualSafeModeTests(unittest.TestCase):
    def test_missing_option_defaults_to_manual_for_old_settings(self):
        engine = make_engine()
        engine._gui_mic_capture = True
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(
                InputStream=lambda **kwargs: FakeStream())}):
            engine._start_recording()
            self.assertIsNone(engine._mic_silence_policy)
            self.assertEqual(engine.phase, VoicePhase.RECORDING)
            engine._stop_recording(discard=True)

    def test_explicit_false_does_not_arm_silence_gate(self):
        engine = make_engine(False)
        engine._gui_mic_capture = True
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(
                InputStream=lambda **kwargs: FakeStream())}):
            engine._start_recording()
            self.assertIsNone(engine._mic_silence_policy)
            with patch.object(engine, "_handle", wraps=engine._handle) as handle:
                for _ in range(85):
                    engine._record_callback(SimpleNamespace(
                        tobytes=lambda: struct.pack("<h", 1800) * 2048),
                        2048, None, None)
                self.assertFalse(any(
                    c.args and c.args[0] == "mic_silence_timeout"
                    for c in handle.call_args_list))
            self.assertFalse(any(
                action == "mic_silence_timeout"
                for action, _ in list(engine.events.queue)))
            self.assertEqual(engine.phase, VoicePhase.RECORDING)
            engine._stop_recording(discard=True)

    def test_opt_in_only_gui_capture_arms_existing_policy(self):
        engine = make_engine(True)
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(
                InputStream=lambda **kwargs: FakeStream())}):
            engine._start_recording()
            self.assertIsNone(engine._mic_silence_policy)
            engine._stop_recording(discard=True)
            engine._gui_mic_capture = True
            engine._start_recording()
            self.assertIsInstance(engine._mic_silence_policy, MicSilencePolicy)
            engine._stop_recording(discard=True)

    def test_manual_recording_still_no_auto_policy_when_enabled(self):
        engine = make_engine(True)
        engine._gui_mic_capture = False
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(
                InputStream=lambda **kwargs: FakeStream())}):
            engine._start_recording()
            self.assertIsNone(engine._mic_silence_policy)
            engine._stop_recording(discard=True)

    def test_manual_gui_ignores_stale_timeout_events(self):
        engine = make_engine(False)
        engine._gui_mic_capture = True
        engine.phase = VoicePhase.RECORDING
        self.assertIsNone(engine._mic_silence_policy)
        old_policy = MicSilencePolicy(0.0)
        with patch.object(engine, "_stop_recording") as stop:
            engine._handle("mic_silence_timeout", (old_policy, "discard"))
            stop.assert_not_called()


if __name__ == "__main__":
    unittest.main()
