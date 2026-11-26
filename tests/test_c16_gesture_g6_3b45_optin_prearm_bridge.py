"""G6.3B.4.5 opt-in camera pre-arm bridge — OFFLINE MOCK TESTS ONLY.

Imports existing fake devices; no Windows cursor API, webcam, model inference,
network, physical input or real file/window control.
"""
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


class AfterFirstMoveDrift(FakeCursor):
    def __init__(self):
        super().__init__()
        self.reads_after_movement = 0

    def position(self):
        if self.moves:
            self.reads_after_movement += 1
            if self.reads_after_movement == 2:
                self.xy = (800, 600)
        return super().position()


class AlwaysDriftingCursor(FakeCursor):
    def position(self):
        self.xy = (self.xy[0] + 9, self.xy[1])
        return super().position()


class OscillatingCursor(FakeCursor):
    def position(self):
        self.xy = (510 if self.read_count % 2 else 500, 400)
        return super().position()


class PrearmBridgeTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.model = Path(self.temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = FakeCV()
        self.mp = FakeMP([[hand(0.68)], [hand(0.78)],
                          [hand(0.89)], [hand(0.95)],
                          [hand(0.78)], [hand(0.90)]])
        self.cursor = FakeCursor()

    def run_bridge(self, **kw):
        return run_finger_session(
            control=self.control, lease=self.lease,
            approved=True, model_path=self.model,
            cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor,
            clock=Monotonic(), prearm_enabled=True, **kw)

    def test_prearm_escape_never_moves(self):
        self.cv.escape_at = 2
        out = self.run_bridge()
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(out.moves, 0)
        self.assertEqual(out.frames, 2)
        self.assertEqual(self.cursor.moves, [])

    def test_startup_drift_before_gate_can_stabilize_and_move(self):
        self.cursor.manual_takeover_after = 2
        self.cv.escape_at = 9
        out = self.run_bridge()
        self.assertEqual(out.reason, "user_stop")
        self.assertGreater(out.moves, 0)
        self.assertEqual(len(self.cursor.moves), out.moves)
        # New start is (700,600), NOT the stale (500,400).
        self.assertTrue(all(abs(x - 700) <= 120 and abs(y - 600) <= 120
                            for x, y in self.cursor.moves))

    def test_first_stable_frame_has_no_movement(self):
        self.cv.escape_at = 3
        out = self.run_bridge()
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(out.frames, 3)
        self.assertEqual(out.moves, 0)

    def test_no_hand_even_after_prearm_never_moves(self):
        self.mp = FakeMP([[]] * 30)
        self.cv.escape_at = 8
        out = self.run_bridge()
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(out.moves, 0)

    def test_f12_during_warmup_aborts_before_movement(self):
        def stop_on_preview(_delay):
            self.cursor.f12 = True
            return -1
        self.cv.waitKey = stop_on_preview
        out = self.run_bridge()
        self.assertEqual(out.reason, "emergency_f12")
        self.assertEqual(out.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_button_held_aborts_before_camera_read(self):
        self.cursor.button_down = True
        out = self.run_bridge()
        self.assertEqual(out.reason, "mouse_button_held")
        self.assertEqual(out.moves, 0)
        self.assertEqual(self.cv.capture.reads, 0)

    def test_manual_displacement_after_arming_still_aborts(self):
        self.cursor = AfterFirstMoveDrift()
        self.cv.escape_at = 30
        out = self.run_bridge()
        self.assertEqual(out.reason, "manual_pointer_takeover")
        self.assertEqual(out.moves, 1)
        self.assertEqual(len(self.cursor.moves), 1)

    def test_continuous_startup_drift_fails_closed(self):
        self.cursor = AlwaysDriftingCursor()
        self.cv.escape_at = 999
        out = self.run_bridge()
        self.assertEqual(out.reason, "startup_unstable")
        self.assertEqual(out.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_escape_during_prearm_stops(self):
        self.cv.escape_at = 1
        out = self.run_bridge()
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(out.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_window_close_during_prearm_stops(self):
        self.cv.window_closed = True
        out = self.run_bridge()
        self.assertEqual(out.reason, "window_closed")
        self.assertEqual(out.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_entire_session_time_cap_includes_prearm(self):
        out = run_finger_session(
            control=self.control, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor,
            clock=Monotonic(step=20.0), prearm_enabled=True)
        self.assertEqual(out.reason, "session_limit")
        self.assertEqual(out.moves, 0)

    def test_frame_cap_includes_unfinished_prearm(self):
        self.cv.escape_at = 999
        self.cursor = OscillatingCursor()
        out = run_finger_session(
            control=self.control, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor,
            clock=Monotonic(step=0.001), prearm_enabled=True)
        self.assertEqual(out.reason, "frame_limit")
        self.assertEqual(out.frames, 400)
        self.assertEqual(out.moves, 0)

    def test_invalid_flag_type_denied_before_camera(self):
        out = run_finger_session(
            control=self.control, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            prearm_enabled="yes")
        self.assertEqual(out.reason, "invalid_prearm_mode")
        self.assertEqual(self.cv.created, 0)

    def test_wrong_consent_never_runs_prearm_session(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session") as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm"]), 1)
        runner.assert_not_called()

    def test_exact_prearm_cli_consent_sets_optin(self):
        fake = FingerSessionResult("stopped", "emergency_f12")
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=fake) as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm"]), 0)
        runner.assert_called_once()
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], True)
        self.assertIs(runner.call_args.kwargs["approved"], True)

    def test_original_cli_still_uses_non_prearm_path(self):
        fake = FingerSessionResult("stopped", "emergency_f12")
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=fake) as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move"]), 0)
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], False)

    def test_unknown_flags_blocked_before_consent(self):
        with patch("builtins.input", side_effect=AssertionError("prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm", "--click"]), 2)


if __name__ == "__main__":
    unittest.main()
