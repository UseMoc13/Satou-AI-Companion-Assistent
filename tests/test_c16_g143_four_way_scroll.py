"""G14.3 bounded, permissioned 4-way fist scroll and low latency regression.

Fake hand/cursor/Win32 only: NO REAL CAMERA OR DESKTOP INPUT IN THIS SUITE.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import ctypes
import io
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    PALM_DEPTH_MIN, PALM_DEPTH_MAX, PALM_HALF_WIDTH,
    thumb_inside_palm,
)
from satou.control.gesture_runtime_g14 import (
    APPROVAL, G14Result, main as g143_main,
)
from satou.control.gesture_three_modes_g14 import (
    GESTURES, ThreeGestureGate, SCROLL_DISPLACEMENT, SCROLL_INTERVAL_MS,
    SCROLL_MAX_PER_SESSION, NEUTRAL_DWELL_MS, CLICK_POSE_MS,
    PALM_MOTION_DEADZONE,
)
from satou.control.gesture_windows_input_g14 import (
    GestureWindowsCursor, _Input,
)
from test_c16_g14_three_gesture_desktop import TestCursor, pose
from test_c16_g12_cvzone_finger_preview import hand


class WheelCursor(TestCursor):
    def __init__(self):
        super().__init__()
        self.fail_scroll = False

    def scroll_wheel(self, direction):
        if self.fail_scroll:
            return False
        return super().scroll_wheel(direction)


class FourWayGateTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = WheelCursor()
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def step(self, label, ms, x=0.0, y=0.0):
        pts = pose(label) if label != "NO_HAND" else None
        if pts is not None:
            pts = [NormalizedPoint(p.x+x, p.y+y) for p in pts]
        return self.gate.tick(
            pts, classify_fingers(pts) if pts is not None else None,
            ms, control=self.owner, lease=self.lease)

    def arm(self, start=0):
        for ms in range(start, start + 401, 100):
            self.step("NEUTRAL", ms)
        self.assertTrue(self.gate.ready)

    def fist_center(self):
        self.arm()
        self.step("DRAG", 500)
        self.step("DRAG", 700)
        self.assertEqual(self.gate.pose, "SCROLL")
        self.assertIsNotNone(self.gate.scroll_anchor)

    def test_fist_maps_to_scroll_not_drag(self):
        self.assertEqual(GESTURES[(False,)*5], "SCROLL")
        self.fist_center()
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 0)

    def test_scroll_up(self):
        self.fist_center()
        result = self.step("DRAG", 850, y=-.09)
        self.assertEqual(result.reason, "scroll_up")
        self.assertEqual(self.cursor.scroll_directions, ["up"])

    def test_scroll_down(self):
        self.fist_center()
        self.assertEqual(self.step("DRAG", 850, y=.09).reason, "scroll_down")

    def test_scroll_left(self):
        self.fist_center()
        self.assertEqual(self.step("DRAG", 850, x=-.09).reason, "scroll_left")

    def test_scroll_right(self):
        self.fist_center()
        self.assertEqual(self.step("DRAG", 850, x=.09).reason, "scroll_right")

    def test_scroll_never_moves_pointer(self):
        self.fist_center()
        for ms in range(850, 1800, 150):
            self.step("DRAG", ms, x=.08)
        self.assertEqual(self.cursor.xy, (500, 400))
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_fist_without_neutral_cannot_scroll(self):
        for ms in range(0, 1600, 100):
            self.step("DRAG", ms, x=.10 if ms > 300 else 0)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_first_scroll_uses_pose_entry_anchor_after_short_dwell(self):
        self.arm()
        self.step("DRAG", 500)  # stationary fist anchored immediately
        self.assertIsNotNone(self.gate.scroll_anchor)
        # Movement is intentionally ignored until dwell is completed.
        self.step("DRAG", 600, x=.08)
        self.assertEqual(self.cursor.scroll_directions, [])
        result = self.step("DRAG", 700, x=.08)
        self.assertEqual(result.reason, "scroll_right")
        self.assertEqual(self.cursor.scroll_directions, ["right"])

    def test_no_scroll_during_initial_dwell(self):
        self.arm()
        self.step("DRAG", 500)
        self.step("DRAG", 600, x=.09)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_small_fist_jitter_is_deadzone(self):
        self.fist_center()
        for i, ms in enumerate(range(800, 1700, 100)):
            self.step("DRAG", ms, x=.008 if i%2 else -.008)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_diagonal_ambiguous_has_no_scroll(self):
        self.fist_center()
        self.step("DRAG", 850, x=.08, y=.08)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_scroll_rate_limit(self):
        self.fist_center()
        self.step("DRAG", 850, x=.08)
        self.step("DRAG", 900, x=.08)
        self.step("DRAG", 1000, x=.08)
        self.assertEqual(self.cursor.scroll_directions, ["right", "right"])
        self.assertGreaterEqual(SCROLL_INTERVAL_MS, 90)

    def test_kept_fist_repeats_slowly_but_bounded(self):
        self.fist_center()
        for ms in range(850, 1950, 150):
            self.step("DRAG", ms, y=-.08)
        self.assertGreater(len(self.cursor.scroll_directions), 1)
        self.assertLess(len(self.cursor.scroll_directions), 15)

    def test_return_to_center_silences_scroll(self):
        self.fist_center()
        self.step("DRAG", 850, y=-.08)
        before = len(self.cursor.scroll_directions)
        self.step("DRAG", 1000)
        self.assertEqual(len(self.cursor.scroll_directions), before)

    def test_open_palm_freezes_scrolling_and_rearms(self):
        self.fist_center()
        self.step("DRAG", 850, y=-.08)
        before = len(self.cursor.scroll_directions)
        for ms in range(1000, 1500, 100):
            self.step("NEUTRAL", ms, x=.01)
        self.assertEqual(len(self.cursor.scroll_directions), before)
        self.assertIsNone(self.gate.scroll_anchor)
        self.assertTrue(self.gate.ready)

    def test_no_hand_clears_scroll_anchor(self):
        self.fist_center()
        self.step("NO_HAND", 850)
        self.assertIsNone(self.gate.scroll_anchor)
        self.assertEqual(self.cursor.moves, [])

    def test_f12_stops_scroll_before_native_event(self):
        self.fist_center()
        self.cursor.f12 = True
        self.assertEqual(self.step("DRAG", 850, x=.08).reason, "emergency_f12")
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_physical_button_takes_over(self):
        self.fist_center()
        self.cursor.physical_button = True
        self.assertEqual(self.step("DRAG", 850, x=.08).reason, "mouse_button_held")
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_physical_pointer_takeover_stops_scroll(self):
        self.fist_center()
        self.cursor.xy = (750, 700)
        self.assertEqual(self.step("DRAG", 850, x=.08).reason,
                         "manual_pointer_takeover")
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_scroll_native_failure_fails_closed(self):
        self.fist_center()
        self.cursor.fail_scroll = True
        self.assertEqual(self.step("DRAG", 850, y=.08).reason,
                         "scroll_injection_failed")
        self.assertTrue(self.gate.finished)

    def test_scroll_session_cap_prevents_more_events(self):
        self.fist_center()
        self.gate.scrolls = SCROLL_MAX_PER_SESSION
        result = self.step("DRAG", 850, x=.08)
        self.assertEqual(result.reason, "scroll_session_cap")
        self.assertEqual(self.cursor.scroll_directions, [])
        self.assertFalse(self.gate.pose_authorized)

    def test_scroll_hold_cap_prevents_runaway(self):
        self.fist_center()
        # Jumping the timestamp >MAX_FRAME_GAP always resets, so mimic
        # continuous tracked scrolling with a shortened anchor timestamp.
        self.gate.scroll_started_ms = -15000
        result = self.step("DRAG", 850, x=.08)
        self.assertEqual(result.reason, "scroll_hold_cap")
        self.assertFalse(self.gate.pose_authorized)

    def test_other_pose_moves_cursor_only(self):
        self.arm()
        for i, ms in enumerate(range(500, 1550, 100)):
            self.step("INDEX_ONLY", ms, x=i*.015)
        self.assertGreater(self.gate.moves, 0)
        self.assertEqual(self.cursor.scroll_directions, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_hold_clicks_still_work(self):
        self.arm()
        for ms in range(500, 1350, 100):
            self.step("LEFT_CLICK", ms)
        self.assertTrue(self.cursor.held)
        self.step("NEUTRAL", 1450)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_direct_hold_to_fist_cannot_auto_scroll(self):
        self.arm()
        for ms in range(500, 1350, 100):
            self.step("RIGHT_CLICK", ms)
        self.assertTrue(self.cursor.right_held)
        for ms in range(1350, 2350, 100):
            self.step("DRAG", ms, x=.08)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_smoothing_responds_to_slow_motion(self):
        self.arm()
        for i, ms in enumerate(range(500, 1450, 100)):
            self.step("INDEX_ONLY", ms, x=i*.007)
        self.assertGreater(self.gate.moves, 0)
        self.assertLess(PALM_MOTION_DEADZONE, .007)

    def test_faster_gesture_dwell_still_positive(self):
        self.assertGreater(NEUTRAL_DWELL_MS, 100)
        self.assertLess(NEUTRAL_DWELL_MS, 280)
        self.assertGreater(CLICK_POSE_MS, 400)
        self.assertLess(CLICK_POSE_MS, 700)


class G143PalmTests(unittest.TestCase):
    def test_region_is_slightly_smaller(self):
        self.assertAlmostEqual(PALM_DEPTH_MIN, .18)
        self.assertAlmostEqual(PALM_DEPTH_MAX, .87)
        self.assertAlmostEqual(PALM_HALF_WIDTH, .59)

    def test_folded_center_remains_folded(self):
        self.assertTrue(thumb_inside_palm(hand()))


class _WheelAPI:
    def __init__(self, outcomes=None):
        self.outcomes = outcomes or []
        self.flags = []
        self.data = []

    def __call__(self, n, ptr, size):
        entry = ctypes.cast(ptr, ctypes.POINTER(_Input))[0]
        self.flags.append(entry.mi.dwFlags)
        self.data.append(entry.mi.mouseData)
        return self.outcomes.pop(0) if self.outcomes else n


class G143NativeWheelTests(unittest.TestCase):
    def fake(self, results=None):
        class API:
            pass
        api = API()
        api.SendInput = _WheelAPI(results)
        c = object.__new__(GestureWindowsCursor)
        c._api = api
        c._held = False
        c._held_right = False
        return c, api.SendInput

    def test_vertical_up_down_packets(self):
        cursor, calls = self.fake()
        self.assertTrue(cursor.scroll_wheel("up"))
        self.assertTrue(cursor.scroll_wheel("down"))
        self.assertEqual(calls.flags, [0x0800, 0x0800])
        self.assertEqual(calls.data, [240, 2**32 - 240])

    def test_horizontal_left_right_packets(self):
        cursor, calls = self.fake()
        self.assertTrue(cursor.scroll_wheel("left"))
        self.assertTrue(cursor.scroll_wheel("right"))
        self.assertEqual(calls.flags, [0x1000, 0x1000])
        self.assertEqual(calls.data, [2**32 - 240, 240])

    def test_rejects_arbitrary_wheel_directions(self):
        cursor, calls = self.fake()
        for wrong in ("diagonal", None, 120, "", "wheel"):
            self.assertFalse(cursor.scroll_wheel(wrong))
        self.assertEqual(calls.flags, [])

    def test_wheel_denied_while_mouse_held(self):
        cursor, calls = self.fake()
        cursor._held = True
        self.assertFalse(cursor.scroll_wheel("up"))
        cursor._held = False
        cursor._held_right = True
        self.assertFalse(cursor.scroll_wheel("right"))
        self.assertEqual(calls.flags, [])

    def test_failed_wheel_send_does_not_retry(self):
        cursor, calls = self.fake([0])
        self.assertFalse(cursor.scroll_wheel("down"))
        self.assertEqual(len(calls.flags), 1)


class G143CliTests(unittest.TestCase):
    def test_previous_approval_does_not_grant_scroll(self):
        self.assertEqual(APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14.3")
        with patch("builtins.input",
                   return_value="IZINKAN KONTROL GESTUR DESKTOP G14.2"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(g143_main(["--three-gesture-balanced"]), 1)
        lock.assert_not_called()

    def test_new_approval_calls_one_locked_session(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda fn: fn()) as locked, \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "emergency_f12")
                   ) as run, redirect_stdout(io.StringIO()):
            self.assertEqual(g143_main(["--three-gesture-balanced"]), 0)
        self.assertEqual(locked.call_count, 1)
        self.assertEqual(run.call_args.kwargs["speed"], "balanced")


if __name__ == "__main__":
    unittest.main()
