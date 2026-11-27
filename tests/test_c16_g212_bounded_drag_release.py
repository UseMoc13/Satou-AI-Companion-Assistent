"""C16 G21.2: purely synthetic bounded left-drag + UP-only release QA.

All tests use the existing fake cursor/hand and local immutable snapshot.
NEVER opens a camera, calls real Win32 input, accesses user data or cloud.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as g193
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_mouse_dispatch_g211 import button_route
from satou.control.gesture_three_modes_g14 import MAX_DRAGS
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor


def drag_rule(**overrides):
    rule = dict(Enabled=True, ActionId="drag", TriggerEnabled=False,
                HoldEnabled=True, MoveCursor=True, HoldStartMs=400,
                MaxHoldMs=900)
    rule.update(overrides)
    return rule


class G212DragTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(), mapping=g193.profile(
                shaka=drag_rule()))
        self.addCleanup(self.gate.stop)

    def step(self, pose, ms, *, offset=0.0):
        if pose is None:
            points, pattern = None, g193.UNKNOWN
        else:
            points = g193.hand()
            if pose == "shaka":
                # Move just the tip; synthetic geometry stays a shaka.
                points[8] = NormalizedPoint(.44 + offset, .53)
            flags = g193.STATES[pose]
            pattern = g193.FingerPattern(flags, "SYNTHETIC", sum(flags))
        return self.gate.tick(
            points, pattern, ms, control=self.owner, lease=self.lease)

    def arm(self, base=0):
        for ms in (base, base+100, base+200):
            self.step("open_palm", ms)
        # A long fake camera gap intentionally clears neutral_since.
        # Give the protected Open Palm a fresh 150ms re-arm dwell.
        if not self.gate.ready:
            self.step("open_palm", base+250)
        self.assertTrue(self.gate.ready)

    def pressed(self, base=0):
        self.arm(base)
        for ms in (base+300, base+500, base+700):
            result = self.step("shaka", ms)
        self.assertTrue(self.cursor.held)
        self.assertEqual(result.reason, "mapped_drag_hold")
        return result

    def test_snapshot_accepts_only_hold_moving_left_drag(self):
        snapshot = g193.profile(shaka=drag_rule())
        row = snapshot.for_pose("shaka")
        self.assertTrue(row.enabled)
        self.assertFalse(row.trigger)
        self.assertTrue(row.hold)
        self.assertTrue(row.move_cursor)

    def test_snapshot_rejects_trigger_only_drag(self):
        self.assertIsNone(parse_mapping_snapshot(g193.encode(
            g193.document(shaka=drag_rule(
                TriggerEnabled=True, HoldEnabled=False)))))

    def test_snapshot_rejects_trigger_plus_hold_drag(self):
        self.assertIsNone(parse_mapping_snapshot(g193.encode(
            g193.document(shaka=drag_rule(TriggerEnabled=True)))))

    def test_snapshot_rejects_hold_without_cursor(self):
        self.assertIsNone(parse_mapping_snapshot(g193.encode(
            g193.document(shaka=drag_rule(MoveCursor=False)))))

    def test_disabled_legacy_draft_can_still_load_without_authorizing_drag(self):
        result = parse_mapping_snapshot(g193.encode(
            g193.document(shaka=drag_rule(
                Enabled=False, TriggerEnabled=True,
                HoldEnabled=False, MoveCursor=False))))
        self.assertIsNotNone(result)
        self.assertFalse(result.for_pose("shaka").enabled)

    def test_protected_pose_never_accepts_drag(self):
        for pose in ("neutral_none", "open_palm", "cursor_only"):
            with self.subTest(pose=pose):
                self.assertIsNone(parse_mapping_snapshot(g193.encode(
                    g193.document(**{pose: drag_rule()}))))

    def test_drag_route_is_only_left_press_release_without_click(self):
        route = button_route("drag", trigger=False, hold=True)
        self.assertEqual(route.side, "left")
        self.assertIsNone(route.click_method)
        self.assertEqual(route.press_method, "press_left")
        self.assertEqual(route.release_method, "release_left")
        for trigger, hold in ((True, False), (True, True), (False, False)):
            self.assertIsNone(button_route(
                "drag", trigger=trigger, hold=hold))

    def test_without_open_palm_rearm_never_presses(self):
        for ms in (0, 200, 400, 600):
            self.step("shaka", ms)
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.gate.drags, 0)

    def test_drag_starts_once_no_trigger_click(self):
        result = self.pressed()
        self.assertEqual(result.state, "holding")
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertEqual(self.gate.drags, 1)
        self.step("shaka", 900)
        self.assertEqual(self.cursor.downs, 1)

    def test_pointer_moves_during_drag_without_repeated_down(self):
        self.pressed()
        before = self.cursor.position()
        result = self.step("shaka", 900, offset=.05)
        self.assertEqual(result.state, "dragging")
        self.assertEqual(result.reason, "mapped_drag_moving")
        self.assertNotEqual(self.cursor.position(), before)
        after = self.cursor.position()
        self.assertLessEqual(abs(after[0] - before[0]), self.gate.max_step)
        self.assertLessEqual(abs(after[1] - before[1]), self.gate.max_step)
        self.assertEqual(self.cursor.downs, 1)
        self.assertTrue(self.cursor.held)

    def test_open_palm_releases_left_and_disarms(self):
        self.pressed()
        result = self.step("open_palm", 850)
        self.assertEqual(result.reason, "open_palm_cursor_frozen")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.gate.drag_held)

    def test_missing_hand_releases_without_another_down(self):
        self.pressed()
        result = self.step(None, 850)
        self.assertEqual(result.reason, "no_hand_no_interaction")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 1)

    def test_switch_to_different_action_pose_releases_first(self):
        self.pressed()
        result = self.step("peace", 850)
        self.assertEqual(result.reason, "mapping_pose_disabled")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 1)

    def test_f12_halts_and_releases_one_left_up(self):
        self.pressed()
        self.cursor.f12 = True
        result = self.step("shaka", 850)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertFalse(self.cursor.held)
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.ups, 1)

    def test_physical_pointer_takeover_halts_and_releases(self):
        self.pressed()
        x, y = self.cursor.position()
        self.cursor.xy = (x + 12, y)
        result = self.step("shaka", 850)
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_manual_stop_releases_without_extra_down(self):
        self.pressed()
        self.assertTrue(self.gate.stop())
        self.assertTrue(self.gate.finished)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 1)

    def test_tracking_gap_releases_drag(self):
        self.pressed()
        result = self.step("shaka", 1600)
        self.assertEqual(result.reason, "tracking_gap")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_hold_cap_releases_before_next_cursor_move(self):
        self.pressed()
        self.step("shaka", 900)
        self.step("shaka", 1100)
        before = len(self.cursor.moves)
        result = self.step("shaka", 1600, offset=.05)
        self.assertEqual(result.reason, "drag_safety_limit")
        self.assertEqual(len(self.cursor.moves), before)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)
        stale = self.step("shaka", 1700, offset=.05)
        self.assertEqual(stale.reason, "mapped_requires_neutral")
        self.assertEqual(len(self.cursor.moves), before)
        self.assertEqual(self.cursor.downs, 1)

    def test_failed_release_retains_marker_for_up_only_recovery(self):
        self.pressed()
        self.cursor.fail_release = True
        result = self.step(None, 900)
        self.assertEqual(result.reason, "drag_release_failed")
        self.assertTrue(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.cursor.fail_release = False
        self.assertTrue(self.gate.stop())
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)
        self.assertEqual(self.cursor.downs, 1)

    def test_revoked_exclusive_lease_issues_up_before_raising(self):
        self.pressed()
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.step("shaka", 850)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 1)

    def test_physical_other_mouse_button_halts_and_releases(self):
        self.pressed()
        self.cursor.physical_button = True
        result = self.step("shaka", 850)
        self.assertEqual(result.reason, "mouse_button_held")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_denied_drag_press_never_counts_a_drag(self):
        self.arm()
        self.cursor.fail_press = True
        for ms in (300, 500, 700):
            result = self.step("shaka", ms)
        self.assertEqual(result.reason, "gesture_input_failed")
        self.assertTrue(self.gate.finished)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.gate.drags, 0)

    def test_drag_starts_have_rolling_quota_and_neutral_rearm(self):
        for index in range(MAX_DRAGS):
            base = index * 3000
            self.pressed(base)
            self.step("open_palm", base+900)
        self.assertEqual(self.gate.drags, MAX_DRAGS)
        self.arm(12000)
        for ms in (12300, 12500, 12700):
            result = self.step("shaka", ms)
        self.assertEqual(result.reason, "mapped_drag_rate_limit")
        self.assertTrue(self.gate.rate_status(12700).startswith(
            "DRAG RATE 4/30s wait "))
        self.assertEqual(self.cursor.downs, MAX_DRAGS)
        self.step("shaka", 33000)
        self.assertEqual(self.cursor.downs, MAX_DRAGS)
        self.pressed(33100)
        self.assertEqual(self.gate.drags, MAX_DRAGS+1)


if __name__ == "__main__":
    unittest.main()
