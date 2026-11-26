"""G14 fake-only tests: full desktop, fast pointer, fist drag, index left, peace right.

No camera/Win32/cloud in the pure cases; bridge uses fake MediaPipe,
fake OpenCV and fake cursor. Real device commands are NEVER invoked.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers, UNKNOWN
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_runtime_g14 import (
    APPROVAL, G14Result, main, run_g14,
)
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor
from test_c16_g12_cvzone_finger_preview import PreviewCV, hand, rotated
from test_c16_gesture_g6_3b_camera_cursor_bridge import FakeMP, Monotonic


class TestCursor:
    __test__ = False

    def __init__(self, bounds=None, initial=(500, 400)):
        self.rect = bounds or ScreenRect(0, 0, 1920, 1080)
        self.xy = initial
        self.moves = []
        self.left_clicks = 0
        self.right_clicks = 0
        self.right_downs = 0
        self.right_ups = 0
        self.right_held = False
        self.scroll_directions = []
        self.downs = 0
        self.ups = 0
        self.held = False
        self.f12 = False
        self.physical_button = False
        self.fail_press = False
        self.fail_release = False

    def bounds(self):
        return self.rect

    def position(self):
        return self.xy

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.physical_button

    def move(self, x, y):
        self.xy = (x, y)
        self.moves.append(self.xy)
        return True

    def scroll_wheel(self, direction):
        if direction not in ("up", "down", "left", "right"):
            return False
        self.scroll_directions.append(direction)
        return True

    def click_left(self):
        self.left_clicks += 1
        return True

    def click_right(self):
        self.right_clicks += 1
        return True

    def press_left(self):
        if self.fail_press or self.held or self.right_held:
            return False
        self.held = True
        self.downs += 1
        self.left_clicks += 1  # count one LEFTDOWN per held gesture
        return True

    def press_right(self):
        if self.fail_press or self.held or self.right_held:
            return False
        self.right_held = True
        self.right_downs += 1
        self.right_clicks += 1  # count one RIGHTDOWN per held gesture
        return True

    def release_right(self):
        if self.fail_release:
            return False
        if self.right_held:
            self.right_ups += 1
            self.right_held = False
        return True

    def release_left(self):
        if self.fail_release:
            return False
        if self.held:
            self.ups += 1
            self.held = False
        return True


def pose(label, shift_x=0.0):
    values = {
        "NEUTRAL": dict(thumb=True, index=True, middle=True,
                        ring=True, pinky=True),
        "LEFT_CLICK": dict(thumb=True, index=True),
        "INDEX_ONLY": dict(index=True),
        "RIGHT_CLICK": dict(index=True, middle=True),
        "DRAG": {},
        "UNKNOWN": dict(index=True),
        "THUMB_ONLY": dict(thumb=True),
        "OTHER": dict(index=True, pinky=True),
    }
    pts = hand(**values[label])
    if shift_x:
        pts = [NormalizedPoint(p.x + shift_x, p.y) for p in pts]
    return pts


class ThreeGesturePolicyTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="fast")

    def step(self, label, ts, dx=0.0):
        h = pose(label, dx) if label != "NO_HAND" else None
        pattern = classify_fingers(h) if h is not None else UNKNOWN
        return self.gate.tick(
            h, pattern, ts, control=self.owner, lease=self.lease)

    def neutral(self, start=0):
        for t in range(start, start + 401, 100):
            self.step("NEUTRAL", t)
        self.assertTrue(self.gate.ready)

    def test_other_visible_poses_move_cursor_but_no_button_actions(self):
        for i, t in enumerate(range(0, 900, 100)):
            self.step("NEUTRAL", t, i * .018)
        for i, t in enumerate(range(900, 1700, 100)):
            self.step("THUMB_ONLY", t, i * .018)
        for i, t in enumerate(range(1700, 2500, 100)):
            self.step("OTHER", t, i * .018)
        self.assertGreater(len(self.cursor.moves), 0)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)
        self.assertEqual(self.cursor.downs, 0)

    def test_thumb_index_moves_full_desktop_beyond_450_px_limit(self):
        self.neutral()
        self.step("LEFT_CLICK", 500)
        for i in range(1, 17):
            self.step("LEFT_CLICK", 500+i*100, i*.025)
        self.assertGreater(self.cursor.xy[0] - 500, 450)
        self.assertLessEqual(self.cursor.xy[0], 1919)

    def test_thumb_index_stable_issues_one_left_down(self):
        self.neutral()
        for t in range(500, 1700, 100):
            self.step("LEFT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertEqual(self.cursor.right_clicks, 0)
        self.assertTrue(self.cursor.held)
        self.assertEqual(self.cursor.ups, 0)

    def test_peace_stable_issues_one_right_down(self):
        self.neutral()
        for t in range(500, 1700, 100):
            self.step("RIGHT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 1)
        self.assertTrue(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 0)

    def test_fist_scrolls_without_drag_then_stops_on_neutral(self):
        self.neutral()
        self.step("DRAG", 500)
        self.step("DRAG", 700)  # center scroll anchor
        self.step("DRAG", 900, .09)  # palm moves right
        self.assertEqual(self.cursor.scroll_directions, ["right"])
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.ups, 0)
        before = len(self.cursor.scroll_directions)
        self.step("NEUTRAL", 1000)
        self.assertEqual(len(self.cursor.scroll_directions), before)
        self.assertFalse(self.cursor.held)

    def test_no_hand_immediately_stops_fist_scroll(self):
        self.neutral()
        self.step("DRAG", 500)
        self.step("DRAG", 700)
        self.step("DRAG", 900, .09)
        before = len(self.cursor.scroll_directions)
        self.step("NO_HAND", 1000)
        self.assertEqual(len(self.cursor.scroll_directions), before)
        self.assertIsNone(self.gate.scroll_anchor)
        self.assertFalse(self.cursor.held)

    def test_f12_stops_fist_scroll(self):
        self.neutral()
        self.step("DRAG", 500)
        self.step("DRAG", 700)
        self.cursor.f12 = True
        self.assertEqual(self.step("DRAG", 900, .09).reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.scroll_directions, [])
        self.assertFalse(self.cursor.held)

    def test_takeover_stops_scroll_without_restoring_pointer(self):
        self.neutral()
        self.step("DRAG", 500)
        self.step("DRAG", 700)
        self.cursor.xy = (1200, 800)
        outcome = self.step("DRAG", 900, .09)
        self.assertEqual(outcome.reason, "manual_pointer_takeover")
        self.assertEqual(self.cursor.xy, (1200, 800))
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_click_requires_visible_neutral_before_hand_gesture(self):
        for t in range(0, 1400, 100):
            self.step("LEFT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.moves, [])

    def test_missing_hand_does_not_arm_gesture(self):
        for t in range(0, 1000, 100):
            self.step("NO_HAND", t)
        self.assertFalse(self.gate.ready)
        for t in range(1000, 2000, 100):
            self.step("DRAG", t)
        self.assertEqual(self.cursor.downs, 0)

    def test_switch_thumb_index_to_peace_without_neutral_does_not_click(self):
        self.neutral()
        for t in range(500, 900, 100):
            self.step("LEFT_CLICK", t)
        for t in range(900, 1900, 100):
            self.step("RIGHT_CLICK", t)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_fist_scroll_does_not_start_before_pose_dwell(self):
        self.neutral()
        self.step("DRAG", 500)
        self.step("DRAG", 600)
        self.assertEqual(self.cursor.scroll_directions, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_hold_down_does_not_repeat_until_new_neutral(self):
        self.neutral()
        for t in range(500, 2600, 100):
            self.step("LEFT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_hover_moving_does_not_click_early(self):
        self.neutral()
        self.step("LEFT_CLICK", 500)
        for i in range(1, 13):
            self.step("LEFT_CLICK", 500+i*100, i*.02)
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_after_neutral_rearm_can_hold_again(self):
        self.neutral()
        for t in range(500, 1600, 100):
            self.step("LEFT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 1)
        self.neutral(start=1600)
        for t in range(2100, 3300, 100):
            self.step("LEFT_CLICK", t)
        self.assertEqual(self.cursor.left_clicks, 2)

    def test_fast_speed_higher_than_balanced(self):
        c1, c2 = TestCursor(), TestCursor()
        owner, lease = self.owner, self.lease
        balanced = ThreeGestureGate(c1.bounds(), c1, speed="balanced")
        fast = ThreeGestureGate(c2.bounds(), c2, speed="fast")
        for t in range(0, 401, 100):
            for c, g in ((c1, balanced), (c2, fast)):
                h = pose("NEUTRAL")
                g.tick(h, classify_fingers(h), t, control=owner, lease=lease)
        for t, delta in ((500, 0), (700, 0), (800, .13)):
            for c, g in ((c1, balanced), (c2, fast)):
                h = pose("LEFT_CLICK", delta)
                g.tick(h, classify_fingers(h), t, control=owner, lease=lease)
        self.assertGreater(c2.xy[0]-500, c1.xy[0]-500)

    def test_multi_monitor_negative_origin_can_reach_left_monitor(self):
        self.cursor = TestCursor(ScreenRect(-1920, 0, 3840, 1080))
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="fast")
        self.neutral()
        self.step("LEFT_CLICK", 500)
        for i in range(1, 45):
            self.step("LEFT_CLICK", 500 + 100*i, -i*.015)
        self.assertLess(self.cursor.xy[0], 0)
        self.assertGreaterEqual(self.cursor.xy[0], -1920)

    def test_physical_mouse_button_stops_no_click(self):
        self.neutral()
        self.cursor.physical_button = True
        out = self.step("LEFT_CLICK", 500)
        self.assertEqual(out.reason, "mouse_button_held")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_release_failure_stops_session(self):
        self.neutral()
        for t in range(500, 1600, 100):
            self.step("LEFT_CLICK", t)
        self.assertTrue(self.cursor.held)
        self.cursor.fail_release = True
        out = self.step("NEUTRAL", 1700)
        self.assertEqual(out.reason, "drag_release_failed")
        self.assertTrue(self.gate.finished)

    def test_invalid_speed_rejected_before_cursor_motion(self):
        with self.assertRaises(ValueError):
            ThreeGestureGate(self.cursor.bounds(), self.cursor, speed="99")
        self.assertEqual(self.cursor.moves, [])

    def test_revoked_lease_releases_drag(self):
        self.neutral()
        for t in range(500, 1600, 100):
            self.step("LEFT_CLICK", t)
        self.assertTrue(self.cursor.held)
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.step("LEFT_CLICK", 1700)
        self.assertFalse(self.cursor.held)

    def test_stop_is_idempotent_and_releases_once(self):
        self.neutral()
        for t in range(500, 1600, 100):
            self.step("LEFT_CLICK", t)
        self.assertTrue(self.gate.stop())
        self.assertTrue(self.gate.stop())
        self.assertEqual(self.cursor.ups, 1)

class TestCV(PreviewCV):
    __test__ = False
    def imshow(self, title, frame):
        self.windows += 1

    def destroyWindow(self, title):
        self.closed = True


def fake_mp_hand(points):
    return [SimpleNamespace(x=p.x, y=p.y) for p in points]


class G14MockRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.model = Path(temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = TestCV()
        self.cv.escape_at = 26
        self.cursor = TestCursor()
        self.mp = FakeMP(
            [[fake_mp_hand(pose("NEUTRAL"))] for _ in range(8)] +
            [[fake_mp_hand(pose("LEFT_CLICK", .005*i))]
             for i in range(10)] +
            [[fake_mp_hand(pose("NEUTRAL"))] for _ in range(8)]
        )

    def session(self, approved=True, speed="fast"):
        return run_g14(
            control=self.owner, lease=self.lease, approved=approved,
            speed=speed, model_path=self.model,
            cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor, clock=Monotonic())

    def test_live_mock_full_desktop_runtime_closes_camera(self):
        result = self.session()
        self.assertEqual(result.reason, "user_stop")
        self.assertTrue(self.cv.capture.released)
        self.assertTrue(self.cv.closed)
        self.assertTrue(self.mp.tracker.closed)
        self.assertGreaterEqual(result.frames, 20)

    def test_unapproved_g14_denied_before_camera(self):
        result = self.session(approved=False)
        self.assertEqual(result.reason, "explicit_approval_required")
        self.assertEqual(self.cv.created, 0)

    def test_malformed_speed_denied_before_camera(self):
        result = self.session(speed="turbo")
        self.assertEqual(result.reason, "invalid_speed_profile")
        self.assertEqual(self.cv.created, 0)

    def test_f12_stops_camera_session(self):
        def stop(_ms):
            self.cursor.f12 = True
            return -1
        self.cv.waitKey = stop
        result = self.session()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(self.cv.capture.released)

    def test_no_hand_never_grants_any_actions(self):
        self.mp = FakeMP([[]] * 30)
        result = self.session()
        self.assertEqual(result.left_clicks, 0)
        self.assertEqual(result.right_clicks, 0)
        self.assertEqual(result.drags, 0)
        self.assertEqual(result.moves, 0)

    def test_live_mock_fist_scroll_cleanup_on_preview_close(self):
        self.mp = FakeMP(
            [[fake_mp_hand(pose("NEUTRAL"))] for _ in range(8)] +
            [[fake_mp_hand(pose("DRAG"))] for _ in range(22)])
        self.cv.escape_at = 19
        result = self.session()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.drags, 0)
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.ups, 0)
        self.assertFalse(self.cursor.held)

class G14CliTests(unittest.TestCase):
    def test_new_exact_approval_precedes_input_lock(self):
        for answer in ("IZINKAN KAMERA KURSOR DAN KLIK G13", "no", ""):
            with self.subTest(answer=answer), \
                 patch("builtins.input", return_value=answer), \
                 patch("satou.control.gesture_runtime_g14.run_with_input_lock") as lock, \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--three-gesture-fast"]), 1)
            lock.assert_not_called()

    def test_explicit_consent_selects_fast_g14_under_lock(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda f: f()) as lock, \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "emergency_f12")
                   ) as run, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--three-gesture-fast"]), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertEqual(run.call_args.kwargs["speed"], "fast")

    def test_balanced_speed_is_optin(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda f: f()), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "emergency_f12")
                   ) as run, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--three-gesture-balanced"]), 0)
        self.assertEqual(run.call_args.kwargs["speed"], "balanced")

    def test_unknown_flag_blocks_consent_and_hardware(self):
        with patch("builtins.input", side_effect=AssertionError("no prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--three-gesture-fast", "--auto"]), 2)


class FakeSendInput:
    def __init__(self, returns):
        self.returns = list(returns)
        self.calls = []

    def __call__(self, count, entries, struct_size):
        flags = [entries[i].mi.dwFlags for i in range(count)]
        self.calls.append((count, flags, struct_size))
        return self.returns.pop(0)


class G14SyntheticWin32Tests(unittest.TestCase):
    def make(self, returns):
        class API:
            pass
        api = API()
        api.SendInput = FakeSendInput(returns)
        api.GetAsyncKeyState = lambda k: 0
        obj = object.__new__(GestureWindowsCursor)
        obj._api = api
        obj._held = False
        return obj, api.SendInput

    def test_left_down_then_release(self):
        obj, send = self.make([1, 1])
        self.assertTrue(obj.press_left())
        self.assertTrue(obj._held)
        self.assertTrue(obj.release_left())
        self.assertFalse(obj._held)
        self.assertEqual([c[1] for c in send.calls], [[2], [4]])

    def test_right_click_is_single_down_up_packet(self):
        obj, send = self.make([2])
        self.assertTrue(obj.click_right())
        self.assertEqual(send.calls[0][1], [8, 16])

    def test_left_click_is_single_down_up_packet(self):
        obj, send = self.make([2])
        self.assertTrue(obj.click_left())
        self.assertEqual(send.calls[0][1], [2, 4])

    def test_failed_press_attempts_release_only(self):
        obj, send = self.make([0, 1])
        self.assertFalse(obj.press_left())
        self.assertEqual([c[1] for c in send.calls], [[2], [4]])

    def test_partial_right_click_releases_only(self):
        obj, send = self.make([1, 1])
        self.assertFalse(obj.click_right())
        self.assertEqual([c[1] for c in send.calls], [[8, 16], [16]])


if __name__ == "__main__":
    unittest.main()
