"""G23.3g authenticated runtime exit mapping tests: no camera or mic."""
import unittest
from types import SimpleNamespace

from satou.control.gesture_mic_runtime_exit_g233g import (
    translate_trusted_runtime_exit, F12_REASONS, CAMERA_FAILURE_REASONS,
    CAMERA_STOP_REASONS, OTHER_FAILURE_REASONS,
)
from satou.voice.engine import VoiceEngine, VoicePhase

S = "a" * 32
OTHER = "b" * 32
START = "gmic-" + "c" * 32


def owned():
    e = VoiceEngine(SimpleNamespace(settings=SimpleNamespace(
        character_id="capri")))
    e._voice_ready = True
    a = e._gesture_mic_adapter
    assert a.enable(True, True)
    stopped = []
    def start():
        e._stream = SimpleNamespace(active=True)
        e.phase = VoicePhase.RECORDING
    def stop(discard):
        stopped.append(discard)
        e._stream = None
        e.phase = VoicePhase.IDLE
    a._start, a._stop = start, stop
    assert e._gesture_mic_owner_event((
        e._gesture_mic_owner_key, "begin", dict(
            session_id=S, request_id=START, now_ms=1000,
            pose_stable_ms=300, exact_hold_only=True,
            managed_capri=True, voice_ready=True, bridge_connected=True)))
    return e, stopped


class RuntimeExitBridgeTests(unittest.TestCase):
    def test_f12_reason(self):
        self.assertEqual(translate_trusted_runtime_exit(
            S, "emergency_f12").reason, "f12")

    def test_all_camera_errors(self):
        for cause in CAMERA_FAILURE_REASONS:
            self.assertEqual(translate_trusted_runtime_exit(
                S, cause).reason, "camera_disconnected")

    def test_all_stop_reasons(self):
        for cause in CAMERA_STOP_REASONS:
            self.assertEqual(translate_trusted_runtime_exit(
                S, cause).reason, "camera_stopped")

    def test_all_other_failures(self):
        for cause in OTHER_FAILURE_REASONS:
            self.assertEqual(translate_trusted_runtime_exit(
                S, cause).reason, "bridge_disconnected")

    def test_malformed_exit_rejected(self):
        for cause in (None, "", "fake_success", "submit", "f12", 5,
                      "emergency_f12\nsecret"):
            self.assertIsNone(translate_trusted_runtime_exit(S, cause))

    def test_malformed_session_rejected(self):
        self.assertIsNone(translate_trusted_runtime_exit(
            "wrong", "emergency_f12"))

    def test_private_key_required(self):
        e, calls = owned()
        e._handle("gesture_runtime_exit_internal",
                  (object(), S, "emergency_f12"))
        self.assertEqual(calls, [])
        self.assertIsNotNone(e._gesture_mic_adapter.owner)

    def test_owner_loop_cancel_f12_once(self):
        e, calls = owned()
        args = (e._gesture_mic_owner_key, S, "emergency_f12")
        e._handle("gesture_runtime_exit_internal", args)
        e._handle("gesture_runtime_exit_internal", args)
        self.assertEqual(calls, [True])

    def test_wrong_session_preserves_owned_recorder(self):
        e, calls = owned()
        e._handle("gesture_runtime_exit_internal",
                  (e._gesture_mic_owner_key, OTHER, "camera_read_failed"))
        self.assertEqual(calls, [])
        self.assertIsNotNone(e._gesture_mic_adapter.owner)

    def test_camera_disconnect_cancels(self):
        e, calls = owned()
        e._handle("gesture_runtime_exit_internal",
                  (e._gesture_mic_owner_key, S, "camera_frame_stalled"))
        self.assertEqual(calls, [True])

    def test_invalid_payload_does_not_crash(self):
        e, calls = owned()
        for payload in (None, [], (S,), (object(), S),
                        (e._gesture_mic_owner_key, S, "unknown")):
            self.assertTrue(e._handle("gesture_runtime_exit_internal", payload))
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
