"""G23.3c owner-loop hook tests using mocked recorder only.

No GUI, camera, sounddevice, cloud, or user settings are modified.
"""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase


SESSION = "a" * 32
START = "gmic-" + "c" * 32
STOP = "gmic-" + "d" * 32


def make_engine():
    settings = SimpleNamespace(character_id="capri")
    voice = VoiceEngine(SimpleNamespace(settings=settings))
    voice._voice_ready = True
    return voice


def begin_args():
    return dict(session_id=SESSION, request_id=START, now_ms=1000,
                pose_stable_ms=300, exact_hold_only=True,
                managed_capri=True, voice_ready=True, bridge_connected=True)


def finish_args(**changes):
    result = dict(session_id=SESSION, request_id=STOP, now_ms=1600,
                  pose_released=True, emergency_stop=False,
                  bridge_connected=True)
    result.update(changes)
    return result


class OwnerLoopWiringTests(unittest.TestCase):
    def test_hook_is_default_off(self):
        voice = make_engine()
        with patch.object(voice, "_start_recording") as start:
            self.assertTrue(voice._handle("gesture_mic_owner_internal",
                            (voice._gesture_mic_owner_key, "begin", begin_args())))
            start.assert_not_called()
        self.assertIsNone(voice._gesture_mic_adapter.owner)

    def test_public_untrusted_packet_is_inert(self):
        voice = make_engine()
        voice._gesture_mic_adapter.enable(True, True)
        with patch.object(voice, "_start_recording") as start:
            for payload in (None, ("begin", begin_args()),
                            (object(), "begin", begin_args()),
                            (voice._gesture_mic_owner_key, "begin", [])):
                voice._handle("gesture_mic_owner_internal", payload)
            start.assert_not_called()

    def test_exact_owner_hook_can_open_and_submit_one_fake_recorder(self):
        voice = make_engine()
        voice._gesture_mic_adapter.enable(True, True)
        starts = []
        stops = []
        def start():
            starts.append(1)
            voice._stream = SimpleNamespace(active=True)
            voice.phase = VoicePhase.RECORDING
        def stop(*, discard):
            stops.append(discard)
            voice._stream = None
            voice.phase = VoicePhase.IDLE if discard else VoicePhase.PROCESSING
        with patch.object(voice, "_start_recording", side_effect=start), \\
             patch.object(voice, "_stop_recording", side_effect=stop):
            # Adapter callbacks capture a bound method at construction.
            voice._gesture_mic_adapter._start = voice._start_recording
            voice._gesture_mic_adapter._stop = lambda discard: voice._stop_recording(
                discard=discard)
            key = voice._gesture_mic_owner_key
            voice._handle("gesture_mic_owner_internal", (key, "begin", begin_args()))
            self.assertEqual(len(starts), 1)
            self.assertIsNotNone(voice._gesture_mic_adapter.owner)
            voice._handle("gesture_mic_owner_internal",
                          (key, "finish", finish_args()))
            self.assertEqual(stops, [False])
            self.assertIsNone(voice._gesture_mic_adapter.owner)

    def test_manual_f9_recording_not_borrowed(self):
        voice = make_engine()
        voice._gesture_mic_adapter.enable(True, True)
        voice.phase = VoicePhase.RECORDING
        voice._stream = SimpleNamespace(active=True)
        with patch.object(voice, "_start_recording") as start, \\
             patch.object(voice, "_stop_recording") as stop:
            voice._handle("gesture_mic_owner_internal",
                          (voice._gesture_mic_owner_key, "begin", begin_args()))
            start.assert_not_called()
            stop.assert_not_called()

    def test_private_key_is_unique_per_voice_engine(self):
        one, two = make_engine(), make_engine()
        self.assertIsNot(one._gesture_mic_owner_key, two._gesture_mic_owner_key)

    def test_legacy_f9_starts_without_gesture_consent(self):
        voice = make_engine()
        def start():
            voice.phase = VoicePhase.RECORDING
        with patch.object(voice, "_start_recording", side_effect=start) as start_call:
            voice._handle("f9")
            start_call.assert_called_once_with()
            self.assertIsNone(voice._gesture_mic_adapter.owner)


if __name__ == "__main__":
    unittest.main()
