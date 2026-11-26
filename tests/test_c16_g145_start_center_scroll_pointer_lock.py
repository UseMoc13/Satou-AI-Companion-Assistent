"""C16 G14.5: fake-only startup centering + pointer-frozen fist wheel checks.

No camera/Win32 activation. All runtime tests inject local fake devices.
"""
from __future__ import annotations

import ctypes
import io
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_session_center_g145 import approved_session_center
from satou.control.gesture_three_modes_g14 import (
    SCROLL_EXIT_GRACE_MS, ThreeGestureGate,
)
from satou.control.gesture_runtime_g14 import (
    APPROVAL, main as g145_main, run_g14,
)
from satou.control.gesture_windows_input_g14 import (
    GestureWindowsCursor, _Input,
)
from test_c16_g14_three_gesture_desktop import (
    TestCursor as FakeCursor, TestCV, fake_mp_hand, pose,
)
from test_c16_gesture_g6_3b_camera_cursor_bridge import FakeMP, Monotonic


class StartupCenterPolicyTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()

    def start(self, bounds=None):
        return approved_session_center(
            cursor=self.cursor, bounds=bounds or self.cursor.bounds(),
            control=self.control, lease=self.lease)

    def test_one_time_center_of_virtual_desktop_fallback(self):
        out = self.start()
        self.assertTrue(out.ok)
        self.assertTrue(out.moved)
        self.assertEqual(self.cursor.position(), (960, 540))
        self.assertEqual(self.cursor.moves, [(960, 540)])

    def test_already_centered_requires_no_pointer_move(self):
        self.cursor.xy = (960, 540)
        out = self.start()
        self.assertTrue(out.ok)
        self.assertFalse(out.moved)
        self.assertEqual(self.cursor.moves, [])

    def test_multi_monitor_prefers_primary_screen_not_virtual_midpoint(self):
        self.cursor.rect = ScreenRect(-1920, 0, 3840, 1080)
        self.cursor.primary_screen_center = lambda bounds: (960, 540)
        out = self.start()
        self.assertTrue(out.ok)
        self.assertEqual(self.cursor.xy, (960, 540))

    def test_f12_prevents_startup_relocation(self):
        self.cursor.f12 = True
        self.assertEqual(self.start().reason, "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_pressed_hardware_button_prevents_relocation(self):
        self.cursor.physical_button = True
        self.assertEqual(self.start().reason, "mouse_button_held")
        self.assertEqual(self.cursor.moves, [])

    def test_manual_pointer_takeover_just_before_center_stops(self):
        cursor = self.cursor
        orig = cursor.position
        times = [0]
        def position():
            times[0] += 1
            if times[0] == 2:
                cursor.xy = (720, 420)
            return orig()
        cursor.position = position
        out = self.start()
        self.assertEqual(out.reason, "manual_pointer_takeover")
        self.assertEqual(cursor.moves, [])
        self.assertEqual(cursor.xy, (720, 420))

    def test_center_outside_virtual_desktop_is_rejected(self):
        self.cursor.primary_screen_center = lambda bounds: (9000, 9000)
        out = self.start()
        self.assertEqual(out.reason, "invalid_center_position")
        self.assertEqual(self.cursor.moves, [])

    def test_center_failed_injection_stops_without_retry(self):
        def fail(x, y):
            return False
        self.cursor.move = fail
        out = self.start()
        self.assertEqual(out.reason, "startup_center_failed")
        self.assertEqual(self.cursor.xy, (500, 400))

    def test_center_postcheck_detects_ignored_move(self):
        def lying_move(x, y):
            self.cursor.moves.append((x,y))
            return True
        self.cursor.move = lying_move
        out = self.start()
        self.assertEqual(out.reason, "startup_center_postcheck_failed")
        self.assertEqual(len(self.cursor.moves), 1)

    def test_revoked_lease_denies_center(self):
        self.control.fail_closed()
        with self.assertRaises(PermissionError):
            self.start()
        self.assertEqual(self.cursor.moves, [])


class PrimaryWindowsCenterTests(unittest.TestCase):
    def test_primary_center_uses_primary_dimensions_not_virtual_bounds(self):
        obj = object.__new__(GestureWindowsCursor)
        obj._api = SimpleNamespace(
            GetSystemMetrics=lambda idx: {0:1920, 1:1080}[idx])
        center = obj.primary_screen_center(
            ScreenRect(-1920, 0, 3840, 1080))
        self.assertEqual(center, (960, 540))

    def test_invalid_primary_dimensions_fail_closed(self):
        obj = object.__new__(GestureWindowsCursor)
        obj._api = SimpleNamespace(GetSystemMetrics=lambda idx: 0)
        with self.assertRaises(ValueError):
            obj.primary_screen_center(ScreenRect(0, 0, 1920, 1080))


class ScrollPointerFreezeTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.cursor.xy = (960,540)
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def tick(self, name, ms, x=0):
        points = [NormalizedPoint(p.x+x, p.y) for p in pose(name)]
        return self.gate.tick(points, classify_fingers(points), ms,
                              control=self.control, lease=self.lease)

    def fist(self):
        self.tick("NEUTRAL", 0)
        self.tick("NEUTRAL", 150)
        self.tick("DRAG", 200)
        self.tick("DRAG", 350)

    def test_fist_scrolls_without_any_cursor_move_after_center(self):
        self.fist()
        for ts in (470, 590, 710):
            self.tick("DRAG", ts, x=.04)
        self.assertEqual(self.cursor.xy, (960,540))
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.scroll_directions, ["right"]*3)
        self.assertEqual(self.cursor.downs, 0)

    def test_one_frame_fist_misclassification_does_not_move_cursor(self):
        self.fist()
        self.tick("DRAG", 470, x=.04)
        before = len(self.cursor.scroll_directions)
        result = self.tick("INDEX_ONLY", 560, x=.15)
        self.assertEqual(result.reason, "scroll_transition_frozen")
        self.assertEqual(self.cursor.xy, (960,540))
        self.assertEqual(self.cursor.moves, [])
        self.tick("DRAG", 640, x=.04)
        self.assertEqual(self.gate.pose, "SCROLL")
        self.assertEqual(len(self.cursor.scroll_directions), before + 1)

    def test_sustained_changed_pose_exits_scroll_with_fresh_move_anchor(self):
        self.fist()
        self.tick("INDEX_ONLY", 470, x=.08)
        self.tick("INDEX_ONLY", 550, x=.09)
        self.assertEqual(self.cursor.xy, (960,540))
        self.tick("INDEX_ONLY", 630, x=.10)
        self.assertEqual(self.cursor.xy, (960,540))
        self.tick("INDEX_ONLY", 730, x=.12)
        self.assertNotEqual(self.cursor.xy, (960,540))
        self.assertGreaterEqual(SCROLL_EXIT_GRACE_MS, 120)

    def test_open_palm_stops_scroll_immediately(self):
        self.fist()
        self.tick("DRAG", 470, x=.04)
        self.tick("NEUTRAL", 550)
        self.assertIsNone(self.gate.scroll_anchor)
        self.assertEqual(self.cursor.xy, (960,540))

    def test_wheel_that_moved_pointer_fails_closed_without_recenter(self):
        self.fist()
        def bad_scroll(direction):
            self.cursor.xy = (980, 550)
            return True
        self.cursor.scroll_wheel = bad_scroll
        out = self.tick("DRAG", 470, x=.04)
        self.assertEqual(out.reason, "manual_pointer_takeover")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.xy, (980,550))


class CameraStartIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.model = Path(tmp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x"*100001)
        self.cursor = FakeCursor()
        self.cv = TestCV()
        self.cv.escape_at = 26

    def run_mock(self, poses, *, approved=True):
        mp = FakeMP([
            [fake_mp_hand(p)] for p in poses
        ])
        result = run_g14(
            control=self.control, lease=self.lease,
            approved=approved, speed="balanced",
            model_path=self.model, cv2_module=self.cv, mp_module=mp,
            cursor_factory=lambda: self.cursor, clock=Monotonic())
        return result

    def test_unapproved_never_centers_cursor(self):
        out = self.run_mock([pose("NEUTRAL")]*30, approved=False)
        self.assertEqual(out.reason, "explicit_approval_required")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cv.created, 0)

    def test_camera_failure_does_not_center_cursor(self):
        self.cv.capture.is_open = False
        out = self.run_mock([pose("NEUTRAL")]*30)
        self.assertEqual(out.reason, "camera_unavailable")
        self.assertEqual(self.cursor.moves, [])

    def test_startup_centers_once_then_open_palm_stays_stationary(self):
        out = self.run_mock([pose("NEUTRAL")]*30)
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(self.cursor.xy, (960,540))
        self.assertEqual(self.cursor.moves, [(960,540)])
        self.assertEqual(out.moves, 0)
        self.assertEqual(out.scrolls, 0)
        self.assertTrue(self.cv.capture.released)

    def test_live_fake_fist_scroll_never_moves_cursor_again(self):
        frames = ([pose("NEUTRAL")]*11 +
                  [pose("DRAG")]*4 +
                  [pose("DRAG", .035)]*15)
        out = self.run_mock(frames)
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(self.cursor.moves, [(960,540)])
        self.assertEqual(self.cursor.xy, (960,540))
        self.assertGreater(out.scrolls, 0)
        self.assertEqual(out.moves, 0)
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.right_downs, 0)


class NewPermissionAndNativeWheelTests(unittest.TestCase):
    def test_old_g144_consent_cannot_relocate_cursor(self):
        self.assertEqual(APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14.5")
        with (patch("builtins.input",
                    return_value="IZINKAN KONTROL GESTUR DESKTOP G14.4"),
              patch("satou.control.gesture_runtime_g14.run_with_input_lock")
              as locked,
              redirect_stdout(io.StringIO())):
            self.assertEqual(g145_main(["--three-gesture-balanced"]), 1)
        locked.assert_not_called()

    def test_native_wheel_packets_only_dx_dy_zero(self):
        class WheelSink:
            def __init__(self):
                self.packets = []

            def __call__(self, count, pointer, size):
                mouse = ctypes.cast(pointer, ctypes.POINTER(_Input))[0].mi
                self.packets.append((count, mouse.dx, mouse.dy,
                                     mouse.dwFlags, mouse.mouseData))
                return count

        obj = object.__new__(GestureWindowsCursor)
        sink = WheelSink()
        obj._api = SimpleNamespace(SendInput=sink)
        obj._held = False
        obj._held_right = False
        for direction in ("up", "down", "left", "right"):
            self.assertTrue(obj.scroll_wheel(direction))
        self.assertEqual(len(sink.packets), 4)
        self.assertTrue(all(count == 1 and dx == 0 and dy == 0
                            for count, dx, dy, flags, data in sink.packets))
        self.assertEqual([v[3] for v in sink.packets],
                         [0x0800, 0x0800, 0x1000, 0x1000])


if __name__ == "__main__":
    unittest.main()
