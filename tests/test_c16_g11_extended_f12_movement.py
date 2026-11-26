"""G11 long F12-first cursor experiment: OFFLINE FAKE INPUT ONLY.

A 10-minute hard backup stop remains, plus F12, ESC/Q, window-close,
held mouse buttons, manual mouse takeover, tracking loss, and lease loss.
No webcam, physical cursor, click, cloud, personal files or model access.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.desktop_input_lock_g7 import InputLockDenied
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect
from satou.control.gesture_finger_move_gate_g6_3b import (
    FingerMoveGate, MovementSafetyLimits, EXTENDED_F12_LIMITS,
    MAX_MOVES, MAX_SESSION_MS, MAX_DISTANCE_FROM_START,
)
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL, EXTENDED_APPROVAL, FingerSessionResult,
    run_finger_session, main,
)
from satou.control.gesture_runtime_status_g101 import LocalGestureStatusObserver
from test_c16_gesture_g6_3b_camera_cursor_bridge import (
    FakeCV, FakeCursor, FakeMP, Monotonic, hand,
)

F12_FLAG = ["--finger-move-prearm-smooth-status-f12"]


def point(x: int, y: int = 500) -> PixelPreview:
    return PixelPreview("pointer_preview", "mapped", x, y)


class ExtendedF12GateTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.screen = ScreenRect(0, 0, 1920, 1080)
        self.cursor = FakeCursor()
        self.gate = FingerMoveGate(
            self.screen, self.cursor.xy, limits=EXTENDED_F12_LIMITS)

    def feed(self, event, ts):
        return self.gate.evaluate(
            event, ts, cursor=self.cursor, owner=self.owner, lease=self.lease)

    def test_legacy_constants_unchanged(self):
        legacy = FingerMoveGate(self.screen, self.cursor.xy)
        self.assertEqual(legacy.limits.max_moves, MAX_MOVES)
        self.assertEqual(legacy.limits.max_session_ms, MAX_SESSION_MS)
        self.assertEqual(legacy.limits.max_distance_from_start,
                         MAX_DISTANCE_FROM_START)

    def test_extended_limit_constants_not_unbounded(self):
        self.assertEqual(EXTENDED_F12_LIMITS.max_session_ms, 600000)
        self.assertGreater(EXTENDED_F12_LIMITS.max_moves, 45)
        self.assertGreater(EXTENDED_F12_LIMITS.max_frames, 400)
        self.assertEqual(EXTENDED_F12_LIMITS.max_distance_from_start, 450)

    def test_unsafe_limits_rejected(self):
        for params in (
            {"max_session_ms": 0}, {"max_session_ms": 600001},
            {"max_frames": 120001}, {"max_moves": True},
            {"max_moves": 60001}, {"max_distance_from_start": 451},
            {"max_distance_from_start": "all"},
            {"pause_on_hand_loss": "yes"},
        ):
            with self.subTest(params=params):
                with self.assertRaises(ValueError):
                    MovementSafetyLimits(**params)

    def test_invalid_limit_object_denied_before_movement(self):
        with self.assertRaises(ValueError):
            FingerMoveGate(self.screen, self.cursor.xy, limits=object())
        self.assertEqual(self.cursor.moves, [])

    def test_more_than_45_moves_does_not_end_long_session(self):
        self.feed(point(800), 30)
        for i in range(100):
            x = 900 if i % 2 else 1200
            result = self.feed(point(x), (i + 2) * 30)
        self.assertGreater(result.moves, 45)
        self.assertEqual(result.status, "moved")
        self.assertFalse(self.gate.finished)
        self.assertTrue(all(abs(x - 500) <= 450 and abs(y - 400) <= 450
                            for x, y in self.cursor.moves))

    def test_f12_after_long_motion_stops_and_does_not_move_again(self):
        self.feed(point(800), 30)
        for i in range(80):
            self.feed(point(900 if i % 2 else 1200), (i + 2) * 40)
        prior = len(self.cursor.moves)
        self.assertGreater(prior, 45)
        self.cursor.f12 = True
        result = self.feed(point(1200), 3300)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(len(self.cursor.moves), prior)
        self.assertEqual(self.feed(point(900), 3340).status, "stopped")

    def test_more_than_400_frames_and_12_seconds_without_timeout(self):
        self.feed(point(800), 30)
        for i in range(500):
            result = self.feed(point(900 if i % 2 else 1200),
                               (i + 2) * 40)
        self.assertGreater(self.gate.frames, 400)
        self.assertGreater(self.gate.last_ts, 12000)
        self.assertNotEqual(result.status, "stopped")

    def test_mouse_takeover_stops_without_restoring(self):
        self.feed(point(800), 50)
        self.feed(point(1200), 100)
        self.cursor.xy = (700, 600)
        prior = len(self.cursor.moves)
        result = self.feed(point(900), 150)
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(len(self.cursor.moves), prior)
        self.assertEqual(self.cursor.xy, (700, 600))

    def test_physical_mouse_button_stops(self):
        self.feed(point(800), 50)
        self.cursor.button_down = True
        self.assertEqual(self.feed(point(1200), 100).reason,
                         "mouse_button_held")
        self.assertEqual(self.cursor.moves, [])

    def test_hard_ten_minute_cap_still_ends(self):
        self.feed(point(800), 0)
        self.assertEqual(self.feed(point(1200), 600000).reason,
                         "session_limit")
        self.assertTrue(self.gate.finished)

    def test_frame_backup_cap_still_ends(self):
        self.gate.frames = EXTENDED_F12_LIMITS.max_frames
        self.assertEqual(self.feed(point(800), 20).reason, "frame_limit")

    def test_move_backup_cap_still_ends(self):
        self.gate.moves = EXTENDED_F12_LIMITS.max_moves
        self.assertEqual(self.feed(point(800), 20).reason, "move_limit")

    def test_long_mode_tracking_loss_pauses_and_never_moves_without_hand(self):
        self.feed(point(800), 50)
        for ts in range(100, 3100, 100):
            self.assertEqual(
                self.feed(PixelPreview("paused", "tracking_lost"), ts).status,
                "paused")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.feed(point(1200), 3100).status, "armed")
        self.assertEqual(self.cursor.moves, [])  # fresh anchor, never a jump
        self.assertEqual(self.feed(point(1250), 3150).status, "moved")

    def test_long_mode_no_hand_at_start_waits_until_f12(self):
        for ts in range(100, 5000, 100):
            result = self.feed(PixelPreview("paused", "tracking_lost"), ts)
            self.assertEqual(result.status, "paused")
            self.assertEqual(result.reason, "waiting_for_hand")
        self.assertEqual(self.cursor.moves, [])
        self.cursor.f12 = True
        self.assertEqual(
            self.feed(PixelPreview("paused", "tracking_lost"), 5000).reason,
            "emergency_f12")

    def test_per_frame_delta_stays_bounded_to_12_px(self):
        self.feed(point(800), 30)
        for i in range(75):
            self.feed(point(1500 if i % 2 else 200),
                      (i + 2) * 40)
        last = (500, 400)
        for current in self.cursor.moves:
            self.assertLessEqual(abs(current[0] - last[0]), 12)
            self.assertLessEqual(abs(current[1] - last[1]), 12)
            last = current


class ExtendedF12BridgeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.model = Path(temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = FakeCV()
        self.cursor = FakeCursor()
        self.mp = FakeMP([
            [hand(0.65 + 0.025 * (i % 9))]
            for i in range(600)
        ])

    def session(self, extended=True, prearm=True, smooth=True):
        return run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor, clock=Monotonic(step=0.04),
            prearm_enabled=prearm, smooth_enabled=smooth,
            extended_enabled=extended)

    def test_native_bridge_mock_stays_active_past_400_frames_until_f12(self):
        def press_f12_after_520_frames(_delay):
            if self.cv.windows >= 520:
                self.cursor.f12 = True
            return -1
        self.cv.waitKey = press_f12_after_520_frames
        result = self.session()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertGreater(result.frames, 400)
        self.assertGreater(result.moves, 45)
        self.assertTrue(self.cv.capture.released)
        self.assertTrue(self.cv.closed)
        self.assertEqual(result.moves, len(self.cursor.moves))

    def test_camera_absent_hand_stays_open_until_f12(self):
        self.mp = FakeMP([[]] * 200)
        def stop_after_startup(_delay):
            if self.cv.windows >= 115:
                self.cursor.f12 = True
            return -1
        self.cv.waitKey = stop_after_startup
        result = self.session()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertGreater(result.frames, 100)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_extended_without_prearm_denied_before_camera(self):
        result = self.session(prearm=False)
        self.assertEqual(result.reason, "invalid_extended_mode")
        self.assertEqual(self.cv.created, 0)

    def test_extended_without_smoother_denied_before_camera(self):
        result = self.session(smooth=False)
        self.assertEqual(result.reason, "invalid_extended_mode")
        self.assertEqual(self.cv.created, 0)

    def test_nonboolean_extended_denied_before_camera(self):
        result = run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            prearm_enabled=True, smooth_enabled=True, extended_enabled="yes")
        self.assertEqual(result.reason, "invalid_extended_mode")
        self.assertEqual(self.cv.created, 0)

    def test_exact_extended_approval_required(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(F12_FLAG), 1)
        lock.assert_not_called()

    def test_explicit_extended_approval_runs_one_session_under_lock(self):
        observed = FingerSessionResult("stopped", "emergency_f12", 500, 100)
        with patch("builtins.input", return_value=EXTENDED_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda action: action()) as lock, \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=observed) as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(F12_FLAG), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertIs(runner.call_args.kwargs["extended_enabled"], True)
        self.assertIs(runner.call_args.kwargs["smooth_enabled"], True)
        self.assertIs(runner.call_args.kwargs["prearm_enabled"], True)
        self.assertIsInstance(runner.call_args.kwargs["status_observer"],
                              LocalGestureStatusObserver)

    def test_lock_busy_denies_session_even_with_extended_approval(self):
        with patch("builtins.input", return_value=EXTENDED_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=InputLockDenied("desktop_input_busy_or_unavailable")), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session") as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(F12_FLAG), 1)
        runner.assert_not_called()

    def test_extended_approval_does_not_grant_legacy_flag(self):
        with patch("builtins.input", return_value=EXTENDED_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-smooth-status"]), 1)
        lock.assert_not_called()

    def test_unknown_extended_variant_blocked_without_prompt(self):
        with patch("builtins.input", side_effect=AssertionError("no prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-move-prearm-smooth-status-f12",
                                   "--click"]), 2)


if __name__ == "__main__":
    unittest.main()
