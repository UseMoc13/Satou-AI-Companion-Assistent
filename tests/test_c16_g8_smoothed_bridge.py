"""G8 opt-in bridge mock tests. Webcam and OS input remain FAKE."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL, FingerSessionResult, main, run_finger_session,
)
from test_c16_gesture_g6_3b_camera_cursor_bridge import (
    FakeCV, FakeCursor, FakeMP, Monotonic, hand,
)


class SmoothBridgeTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.model = Path(temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = FakeCV()
        self.cursor = FakeCursor()
        self.mp = FakeMP([[hand(0.65)], [hand(0.69)],
                          [hand(0.74)], [hand(0.80)],
                          [hand(0.85)], [hand(0.88)]])

    def session(self, *, smooth=True, prearm=True):
        return run_finger_session(
            control=self.control, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor,
            clock=Monotonic(), smooth_enabled=smooth,
            prearm_enabled=prearm)

    def test_smoothed_mode_moves_after_prearm(self):
        self.cv.escape_at = 10
        result = self.session()
        self.assertEqual(result.reason, "user_stop")
        self.assertGreater(result.moves, 0)
        self.assertEqual(result.moves, len(self.cursor.moves))
        self.assertTrue(all(abs(x - 500) <= 120 and abs(y - 400) <= 120
                            for x, y in self.cursor.moves))

    def test_prearm_and_first_open_frame_do_not_move(self):
        self.cv.escape_at = 4
        result = self.session()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.moves, 0)
        self.assertEqual(self.cursor.moves, [])

    def test_hands_missing_keeps_input_off(self):
        self.mp = FakeMP([[]] * 25)
        self.cv.escape_at = 8
        result = self.session()
        self.assertEqual(result.moves, 0)

    def test_f12_stops_smoothed_mode(self):
        def stop_at_preview(delay):
            self.cursor.f12 = True
            return -1
        self.cv.waitKey = stop_at_preview
        result = self.session()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(result.moves, 0)

    def test_external_takeover_after_first_smoothed_move(self):
        self.cv.escape_at = 999
        def takeover_after_first_move(delay):
            if self.cursor.moves:
                self.cursor.xy = (800, 650)
            return -1
        self.cv.waitKey = takeover_after_first_move
        result = self.session()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(result.moves, 1)

    def test_revoked_lease_during_prearm_stops(self):
        self.cv.escape_at = 999
        def revoke_on_preview(delay):
            self.control.fail_closed()
            return -1
        self.cv.waitKey = revoke_on_preview
        result = self.session()
        self.assertEqual(result.reason, "lease_revoked")
        self.assertEqual(result.moves, 0)

    def test_smoothing_without_prearm_denied_before_camera(self):
        result = self.session(smooth=True, prearm=False)
        self.assertEqual(result.reason, "invalid_smoothing_mode")
        self.assertEqual(self.cv.created, 0)

    def test_invalid_smoothing_flag_denied_before_camera(self):
        result = run_finger_session(
            control=self.control, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv,
            mp_module=self.mp, smooth_enabled="yes", prearm_enabled=True)
        self.assertEqual(result.reason, "invalid_smoothing_mode")
        self.assertEqual(self.cv.created, 0)

    def test_smooth_cli_exact_consent_explicitly_enables(self):
        fake = FingerSessionResult("stopped", "emergency_f12")
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=fake) as runner, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-smooth"]), 0)
        self.assertIs(runner.call_args.kwargs["smooth_enabled"], True)
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], True)

    def test_smooth_cli_refusal_blocks_lock_and_camera(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-smooth"]), 1)
        lock.assert_not_called()

    def test_legacy_cli_does_not_opt_in_smoothing(self):
        fake = FingerSessionResult("stopped", "emergency_f12")
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=fake) as runner, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move"]), 0)
        self.assertIs(runner.call_args.kwargs["smooth_enabled"], False)
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], False)


if __name__ == "__main__":
    unittest.main()
