"""C16-G19.5 fake-only checks for micro-jitter, read timing and wheel-button click.

No real camera, OS SendInput, user screen, files, mic or network.
"""
from __future__ import annotations

import unittest

from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_preview_pacing_g194 import FramePerformance
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g193_mapping_runtime_optin import (
    STATES, document, encode, hand, profile,
)


class WheelButtonFake(TestCursor):
    def __init__(self):
        super().__init__()
        self.middle_clicks = 0

    def click_middle(self):
        self.middle_clicks += 1
        return True


class G195MiddleClickTests(unittest.TestCase):
    def test_single_middle_click_allowed_and_is_distinct_from_scroll(self):
        mapped = profile(shaka={
            "ActionId": "middle_click", "Enabled": True,
            "TriggerEnabled": True, "HoldEnabled": False,
        })
        self.assertEqual(mapped.for_pose("shaka").action, "middle_click")

    def test_middle_hold_and_hold_only_fail_before_camera_consent(self):
        for change in (
            {"TriggerEnabled": True, "HoldEnabled": True},
            {"TriggerEnabled": False, "HoldEnabled": True},
        ):
            with self.subTest(change=change):
                raw = document(shaka={
                    "ActionId": "middle_click", "Enabled": True, **change,
                })
                self.assertIsNone(parse_mapping_snapshot(encode(raw)))
        # Legacy disabled middle-click drafts remain safe and loadable.
        self.assertIsNotNone(parse_mapping_snapshot(encode(document(
            shaka={"ActionId": "middle_click", "Enabled": False,
                   "TriggerEnabled": True, "HoldEnabled": True}))))

    def test_native_flags_are_middle_down_up_not_wheel(self):
        # Construct without __init__: no native user32 library is opened.
        cursor = GestureWindowsCursor.__new__(GestureWindowsCursor)
        cursor._held = False
        cursor._held_right = False
        calls = []
        cursor._send = lambda *flags: calls.append(flags) or True
        self.assertTrue(cursor.click_middle())
        self.assertEqual(calls, [(0x0020, 0x0040)])
        self.assertNotIn((0x0800,), calls)  # never WHEEL

    def test_partial_native_send_retries_up_only(self):
        cursor = GestureWindowsCursor.__new__(GestureWindowsCursor)
        cursor._held = False
        cursor._held_right = False
        calls = []
        def fail_once(*flags):
            calls.append(flags)
            return False
        cursor._send = fail_once
        self.assertFalse(cursor.click_middle())
        self.assertEqual(calls, [(0x0020, 0x0040), (0x0040,)])

    def test_middle_trigger_requires_rearm_and_never_scrolls(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = WheelButtonFake()
        gate = MappedGestureGate(
            cursor.bounds(), cursor, speed="balanced",
            tuning=GestureTuning(), mapping=profile(shaka={
                "ActionId": "middle_click", "Enabled": True,
                "TriggerEnabled": True, "HoldEnabled": False,
            }))
        def step(pose, ts):
            pattern = FingerPattern(STATES[pose], "SYNTHETIC",
                                    sum(STATES[pose]))
            return gate.tick(hand(), pattern, ts, control=owner, lease=lease)
        for ts in (0, 100, 200, 400):
            step("shaka", ts)
        self.assertEqual(cursor.middle_clicks, 0)  # no neutral: no action
        for ts in (500, 600, 750):
            step("open_palm", ts)
        for ts in (850, 1000, 1200, 1450):
            result = step("shaka", ts)
        self.assertEqual(cursor.middle_clicks, 1)
        self.assertEqual(cursor.scroll_directions, [])
        self.assertEqual(cursor.left_clicks, 0)
        self.assertEqual(cursor.right_clicks, 0)
        for ts in (1500, 1650, 1800):
            step("open_palm", ts)
        for ts in (1950, 2150, 2350, 2500, 2700):
            step("shaka", ts)
        self.assertEqual(cursor.middle_clicks, 2)
        self.assertEqual(gate._button_budget.in_window, 2)
        self.assertFalse(gate.finished)

    def test_f12_stops_before_middle_button_input(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = WheelButtonFake()
        gate = MappedGestureGate(
            cursor.bounds(), cursor, speed="balanced",
            tuning=GestureTuning(), mapping=profile(shaka={
                "ActionId": "middle_click", "Enabled": True,
                "TriggerEnabled": True, "HoldEnabled": False,
            }))
        cursor.f12 = True
        pattern = FingerPattern(STATES["shaka"], "SYNTHETIC", 2)
        decision = gate.tick(hand(), pattern, 0, control=owner, lease=lease)
        self.assertEqual(decision.reason, "emergency_f12")
        self.assertEqual(cursor.middle_clicks, 0)


class G195CursorAndDiagnosticsTests(unittest.TestCase):
    def test_alternating_tiny_palm_jitter_is_not_converted_to_windows_moves(self):
        pointer = TestCursor()
        gate = ThreeGestureGate(pointer.bounds(), pointer, speed="balanced",
                                tuning=GestureTuning())
        gate._move((.5, .5), 0, palm_mode=True)
        for i in range(1, 12):
            dx = .002 if i % 2 else -.002
            self.assertIsNone(gate._move((.5 + dx, .5), i * 100,
                                          palm_mode=True))
        self.assertEqual(pointer.moves, [])
        for j in range(1, 7):
            self.assertIsNone(gate._move((.5 + j * .006, .5),
                                          (12 + j) * 100,
                                          palm_mode=True))
        self.assertGreater(len(pointer.moves), 0)

    def test_camera_read_latency_is_bounded_numeric_only(self):
        perf = FramePerformance()
        perf.record(100, 12.0, 3.0, 15.0)
        perf.record(140, 14.0, 2.0, 40.0)
        shown = perf.status("shown")
        self.assertIn("mode=shown read_ms=", shown)
        self.assertIn("read_peak_ms=40", shown)
        self.assertNotIn("camera_image", shown)
        perf.record(180, 2.0, 2.0, -1.0)
        self.assertEqual(perf.last_ms, 140)
        self.assertIn("read_peak_ms=40", perf.status("hidden"))


if __name__ == "__main__":
    unittest.main()
