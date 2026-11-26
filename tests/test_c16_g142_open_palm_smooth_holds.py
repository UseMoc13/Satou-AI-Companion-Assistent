"""C16 G14.2 offline-only: open-palm pause, smoother cursor, held buttons.

All input devices are fakes; no physical webcam, mouse, Windows SendInput,
cloud API, personal files, videos or screenshots are read or triggered.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl,
)
from satou.control.gesture_finger_states_g12 import classify_fingers, UNKNOWN
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    PALM_DEPTH_MIN, PALM_DEPTH_MAX, PALM_HALF_WIDTH,
    thumb_inside_palm,
)
from satou.control.gesture_three_modes_g14 import (
    MAX_HOLD_MS, PALM_MOTION_DEADZONE, ThreeGestureGate,
)
from satou.control.gesture_runtime_g14 import (
    APPROVAL, main as g142_main,
)
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor
from test_c16_g14_three_gesture_desktop import (
    TestCursor as FakeCursor, pose,
)
from test_c16_g12_cvzone_finger_preview import hand


class HoldAndSmoothingTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def step(self, gesture, ts, dx=0.0):
        p = pose(gesture, dx) if gesture != "NO_HAND" else None
        return self.gate.tick(p, classify_fingers(p) if p else UNKNOWN,
                              ts, control=self.owner, lease=self.lease)

    def arm(self):
        for ts in range(0, 500, 100):
            result = self.step("NEUTRAL", ts)
            self.assertEqual(result.reason, "open_palm_cursor_frozen")
        self.assertTrue(self.gate.ready)

    def hold(self, gesture):
        self.arm()
        for ts in range(500, 1600, 100):
            out = self.step(gesture, ts)
        return out

    def test_open_palm_freezes_even_with_large_hand_motion(self):
        for i, ts in enumerate(range(0, 1700, 100)):
            out = self.step("NEUTRAL", ts, i*.015)
            self.assertEqual(out.reason, "open_palm_cursor_frozen")
        self.assertEqual(self.gate.moves, 0)
        self.assertEqual(self.cursor.moves, [])
        self.assertTrue(self.gate.ready)

    def test_index_only_moves_and_never_holds_mouse(self):
        self.arm()
        for i, ts in enumerate(range(500, 1800, 100)):
            self.step("INDEX_ONLY", ts, i*.02)
        self.assertGreater(self.gate.moves, 0)
        self.assertEqual(self.gate.hold_button, None)
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_open_palm_pauses_after_motion_and_resets_anchor(self):
        self.arm()
        for i, ts in enumerate(range(500, 1500, 100)):
            self.step("INDEX_ONLY", ts, i*.02)
        previous = self.gate.moves
        for i, ts in enumerate(range(1500, 2300, 100)):
            self.step("NEUTRAL", ts, i*.02)
        self.assertEqual(self.gate.moves, previous)
        self.assertIsNone(self.gate.point)
        self.assertIsNone(self.gate.filtered_point)

    def test_left_gesture_holds_button_until_open_palm(self):
        result = self.hold("LEFT_CLICK")
        self.assertEqual(result.reason, "left_hold")
        self.assertTrue(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 0)
        self.step("NEUTRAL", 1700)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_right_gesture_holds_button_until_open_palm(self):
        result = self.hold("RIGHT_CLICK")
        self.assertEqual(result.reason, "right_hold")
        self.assertTrue(self.cursor.right_held)
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 0)
        self.step("NEUTRAL", 1700)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_right_hold_is_not_repeated_on_long_pose(self):
        self.hold("RIGHT_CLICK")
        for ts in range(1600, 3000, 100):
            self.step("RIGHT_CLICK", ts)
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 0)

    def test_left_hold_is_not_repeated_on_long_pose(self):
        self.hold("LEFT_CLICK")
        for ts in range(1600, 3000, 100):
            self.step("LEFT_CLICK", ts)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 0)

    def test_hand_loss_releases_right_hold(self):
        self.hold("RIGHT_CLICK")
        self.step("NO_HAND", 1700)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertEqual(self.gate.hold_button, None)

    def test_f12_releases_right_hold_and_stops(self):
        self.hold("RIGHT_CLICK")
        self.cursor.f12 = True
        result = self.step("RIGHT_CLICK", 1700)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertTrue(self.gate.finished)

    def test_f12_releases_left_hold_and_stops(self):
        self.hold("LEFT_CLICK")
        self.cursor.f12 = True
        self.step("LEFT_CLICK", 1700)
        self.assertEqual(self.cursor.ups, 1)
        self.assertTrue(self.gate.finished)

    def test_takeover_releases_right_hold(self):
        self.hold("RIGHT_CLICK")
        self.cursor.xy = (1200, 750)
        result = self.step("RIGHT_CLICK", 1700)
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(self.cursor.right_ups, 1)

    def test_right_hold_does_not_survive_pose_switch(self):
        self.hold("RIGHT_CLICK")
        self.step("LEFT_CLICK", 1700)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertEqual(self.cursor.downs, 0)
        for ts in range(1800, 2800, 100):
            self.step("LEFT_CLICK", ts)
        self.assertEqual(self.cursor.downs, 0)  # requires fresh neutral

    def test_left_hold_can_move_cursor_while_down(self):
        self.hold("LEFT_CLICK")
        baseline = self.gate.moves
        for i, ts in enumerate(range(1600, 2300, 100)):
            self.step("LEFT_CLICK", ts, i*.02)
        self.assertGreater(self.gate.moves, baseline)
        self.assertTrue(self.cursor.held)
        self.step("NEUTRAL", 2400)
        self.assertEqual(self.cursor.ups, 1)

    def test_right_hold_can_move_cursor_while_down(self):
        self.hold("RIGHT_CLICK")
        baseline = self.gate.moves
        for i, ts in enumerate(range(1600, 2300, 100)):
            self.step("RIGHT_CLICK", ts, i*.02)
        self.assertGreater(self.gate.moves, baseline)
        self.assertTrue(self.cursor.right_held)
        self.step("NEUTRAL", 2400)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_hold_time_limit_releases_and_disarms(self):
        self.hold("RIGHT_CLICK")
        # All consecutive frames remain within the tracking-gap guard;
        # actual HOLD cap, not a missing-frame event, must cause release.
        result = None
        for ts in range(1600, 1600 + MAX_HOLD_MS + 500, 100):
            result = self.step("RIGHT_CLICK", ts)
            if result.reason == "hold_safety_limit":
                break
        self.assertEqual(result.reason, "hold_safety_limit")
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertFalse(self.gate.pose_authorized)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_hold_failed_up_retains_marker_for_cleanup(self):
        self.hold("RIGHT_CLICK")
        self.cursor.fail_release = True
        out = self.step("NEUTRAL", 1700)
        self.assertEqual(out.reason, "drag_release_failed")
        self.assertTrue(self.gate.finished)
        self.cursor.fail_release = False
        self.assertTrue(self.gate.stop())
        self.assertEqual(self.cursor.right_ups, 1)

    def test_smoothed_motion_limits_frame_displacement(self):
        self.arm()
        for i, ts in enumerate(range(500, 2500, 100)):
            self.step("INDEX_ONLY", ts, i*.022)
        self.assertGreater(self.gate.moves, 0)
        jumps = [abs(b[0]-a[0]) for a,b in zip(
            [ (500,400) ] + self.cursor.moves[:-1], self.cursor.moves)]
        self.assertTrue(all(step <= 54 for step in jumps))

    def test_moderate_palm_deadzone_allows_slow_movement(self):
        self.assertLess(PALM_MOTION_DEADZONE, .012)
        self.arm()
        for i, ts in enumerate(range(500, 1800, 100)):
            self.step("INDEX_ONLY", ts, i*.006)
        self.assertGreater(self.gate.moves, 0)

    def test_jitter_below_deadzone_does_not_move(self):
        self.arm()
        for i, ts in enumerate(range(500, 1600, 100)):
            self.step("INDEX_ONLY", ts, .001 if i%2 else -.001)
        self.assertEqual(self.gate.moves, 0)


class G142PalmAndApprovalTests(unittest.TestCase):
    def test_palm_deadzone_shrunk_from_g141(self):
        self.assertAlmostEqual(PALM_DEPTH_MIN, .18)
        self.assertAlmostEqual(PALM_DEPTH_MAX, .87)
        self.assertAlmostEqual(PALM_HALF_WIDTH, .59)

    def test_thumb_center_of_palm_still_folded(self):
        self.assertTrue(thumb_inside_palm(hand()))

    def test_previous_approval_does_not_grant_held_clicks(self):
        self.assertEqual(APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14.4")
        with patch("builtins.input",
                   return_value="IZINKAN KONTROL GESTUR DESKTOP G14.1"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(g142_main(["--three-gesture-balanced"]), 1)
        lock.assert_not_called()

    def test_open_palm_is_not_a_button_hold_pose(self):
        self.assertEqual(classify_fingers(pose("NEUTRAL")).states,
                         (True, True, True, True, True))


class FakePackets:
    def __init__(self, counts):
        self.counts = list(counts)
        self.flags = []

    def __call__(self, n, entries, size):
        self.flags.append(tuple(entries[i].mi.dwFlags for i in range(n)))
        return self.counts.pop(0)


class G142Win32HeldRightTests(unittest.TestCase):
    def make(self, values):
        class API:
            pass
        api = API()
        api.SendInput = FakePackets(values)
        api.GetAsyncKeyState = lambda key: 0
        cursor = object.__new__(GestureWindowsCursor)
        cursor._api = api
        cursor._held = False
        cursor._held_right = False
        return cursor, api.SendInput

    def test_rightdown_stays_held_until_rightup(self):
        cursor, sender = self.make([1, 1])
        self.assertTrue(cursor.press_right())
        self.assertTrue(cursor._held_right)
        self.assertEqual(sender.flags, [(0x0008,)])
        self.assertTrue(cursor.release_right())
        self.assertFalse(cursor._held_right)
        self.assertEqual(sender.flags, [(0x0008,), (0x0010,)])

    def test_failed_rightdown_only_attempts_rightup(self):
        cursor, sender = self.make([0, 1])
        self.assertFalse(cursor.press_right())
        self.assertEqual(sender.flags, [(0x0008,), (0x0010,)])
        self.assertFalse(cursor._held_right)

    def test_failed_rightup_retains_held_for_safe_retry(self):
        cursor, sender = self.make([1, 0, 1])
        self.assertTrue(cursor.press_right())
        self.assertFalse(cursor.release_right())
        self.assertTrue(cursor._held_right)
        self.assertTrue(cursor.release_right())
        self.assertFalse(cursor._held_right)

    def test_right_held_skips_only_synthetic_right_button(self):
        cursor, sender = self.make([1])
        checked = []
        cursor._api.GetAsyncKeyState = lambda key: checked.append(key) or 0
        self.assertTrue(cursor.press_right())
        self.assertFalse(cursor.buttons_pressed())
        self.assertIn(0x01, checked)
        self.assertIn(0x04, checked)
        self.assertNotIn(0x02, checked)

    def test_left_and_right_holds_are_mutually_exclusive(self):
        cursor, sender = self.make([1, 1])
        self.assertTrue(cursor.press_left())
        self.assertFalse(cursor.press_right())
        self.assertEqual(sender.flags, [(0x0002,)])
        self.assertTrue(cursor.release_left())


if __name__ == "__main__":
    unittest.main()
