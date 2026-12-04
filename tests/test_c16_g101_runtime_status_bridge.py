"""C16 G10.1 fake camera bridge / CLI status JSON. No physical IO."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.desktop_input_lock_g7 import InputLockDenied
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL, FingerSessionResult, main, run_finger_session,
)
from satou.control.gesture_runtime_status_g101 import LocalGestureStatusObserver
from test_c16_gesture_g6_3b_camera_cursor_bridge import (
    FakeCV, FakeCursor, FakeMP, Monotonic, hand,
)


class G101RuntimeBridgeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.model = Path(self.temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = FakeCV()
        self.cursor = FakeCursor()
        self.mp = FakeMP([[hand(0.65)], [hand(0.69)],
                          [hand(0.74)], [hand(0.80)],
                          [hand(0.85)], [hand(0.88)]])
        self.messages = []
        self.status = LocalGestureStatusObserver(self.messages.append)
        self.status.begin(consent_confirmed=True,
                          lease_valid=self.owner.allows(self.lease),
                          lock_held=True)

    def session(self, smooth=False):
        return run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor, clock=Monotonic(),
            prearm_enabled=True, smooth_enabled=smooth,
            status_observer=self.status)

    def phases(self):
        return [json.loads(m)["phase"] for m in self.messages]

    def test_live_mock_emits_prearm_to_moving(self):
        self.cv.escape_at = 10
        result = self.session()
        self.assertEqual(result.reason, "user_stop")
        self.assertGreater(result.moves, 0)
        self.assertEqual(self.phases()[:4],
                         ["prearm", "waiting_hand", "armed", "moving"])

    def test_smoothed_path_emits_same_safe_phases(self):
        self.cv.escape_at = 10
        result = self.session(smooth=True)
        self.assertEqual(result.reason, "user_stop")
        self.assertGreater(result.moves, 0)
        self.assertEqual(self.phases()[:4],
                         ["prearm", "waiting_hand", "armed", "moving"])

    def test_missing_hand_never_reports_armed(self):
        self.mp = FakeMP([[]] * 40)
        self.cv.escape_at = 8
        result = self.session()
        self.assertEqual(result.moves, 0)
        self.assertNotIn("armed", self.phases())
        self.assertNotIn("moving", self.phases())

    def test_real_gate_takeover_stops_observer(self):
        self.cv.escape_at = 999
        def move_mouse_after_first_motion(_delay):
            if self.cursor.moves:
                self.cursor.xy = (800, 600)
            return -1
        self.cv.waitKey = move_mouse_after_first_motion
        result = self.session()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertIn("stopped", self.phases())
        self.assertEqual(json.loads(self.messages[-1])["reason"],
                         "manual_pointer_takeover")

    def test_real_gate_f12_during_prearm_never_arms(self):
        self.cursor.f12 = True
        result = self.session()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(result.moves, 0)
        self.assertEqual(self.phases(), ["prearm"])

    def test_invalid_observer_denied_before_camera(self):
        result = run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            status_observer=object(), prearm_enabled=True)
        self.assertEqual(result.reason, "invalid_status_observer")
        self.assertEqual(self.cv.created, 0)

    def test_status_stream_never_contains_coordinates(self):
        self.cv.escape_at = 10
        self.session()
        output = "\n".join(self.messages)
        self.assertNotIn("500", output)
        self.assertNotIn("400", output)
        self.assertNotIn("hands", output)
        for item in self.messages:
            self.assertEqual(len(json.loads(item)), 5)

    def test_explicit_cli_status_flag_reports_cleaned_off(self):
        mock = FingerSessionResult("stopped", "emergency_f12", 3, 0)
        capture = io.StringIO()
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=mock) as runner, redirect_stdout(capture):
            self.assertEqual(main(["--finger-move-prearm-status"]), 0)
        self.assertIsNotNone(runner.call_args.kwargs["status_observer"])
        self.assertIs(runner.call_args.kwargs["smooth_enabled"], False)
        self.assertIn('"phase":"prearm"', capture.getvalue())
        self.assertIn('"phase":"stopped"', capture.getvalue())
        self.assertIn('"phase":"off"', capture.getvalue())

    def test_smooth_status_cli_only_opt_in(self):
        mock = FingerSessionResult("stopped", "emergency_f12", 3, 0)
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=mock) as runner, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-smooth-status"]), 0)
        self.assertIs(runner.call_args.kwargs["smooth_enabled"], True)
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], True)

    def test_status_cli_refusal_never_acquires_os_lock(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-status"]), 1)
        lock.assert_not_called()

    def test_lock_busy_blocks_camera_and_movement(self):
        capture = io.StringIO()
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=InputLockDenied("desktop_input_busy_or_unavailable")), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session") as run, \
             redirect_stdout(capture):
            self.assertEqual(main(["--finger-move-prearm-status"]), 1)
        run.assert_not_called()
        self.assertIn("desktop_input_busy_or_unavailable", capture.getvalue())

    def test_unknown_status_flag_refused(self):
        with patch("builtins.input", side_effect=AssertionError("prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-status", "--click"]), 2)

    def test_no_status_export_on_legacy_default(self):
        mock = FingerSessionResult("stopped", "emergency_f12", 3, 0)
        capture = io.StringIO()
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=mock) as runner, redirect_stdout(capture):
            self.assertEqual(main(["--finger-move-prearm"]), 0)
        self.assertIsNone(runner.call_args.kwargs["status_observer"])
        self.assertNotIn('"phase":"prearm"', capture.getvalue())


if __name__ == "__main__":
    unittest.main()
