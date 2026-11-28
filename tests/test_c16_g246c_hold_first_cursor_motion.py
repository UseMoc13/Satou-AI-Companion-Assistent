"""G24.6c hold-first cursor movement: synthetic-only safety regression.

One per-pose opt-in changes MOVEMENT ORDER only. A held mouse button
must already exist before cursor movement; the normal HoldStart timer,
button/drag budgets, auto rearm, F12 and frame-gap guards still apply.
No webcam, real mouse, keyboard, cloud, microphone or OS APIs.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor


FINGER_POSES = {
    "horns": (False, True, False, False, True),
    "ily": (True, True, False, False, True),
    "index_only": (False, True, False, False, False),
    "open_palm": (True, True, True, True, True),
}


class G246cHoldFirstCursorTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.make_gate()
        self.addCleanup(lambda: self.gate.stop())

    def make_gate(self, *, mode=True, action="left_hold", move=True,
                  hold=True, trigger=False, auto=False, max_hold=500,
                  hold_start=100, delay=300, repeats=2):
        row = {
            "Enabled": True, "ActionId": action,
            "TriggerEnabled": trigger, "HoldEnabled": hold,
            "MoveCursor": move,
            "CursorMoveWhileHoldingOnly": mode,
            "HoldStartMs": hold_start,
            "MaxHoldMs": max_hold, "CooldownMs": 20,
            "AutoRearmEnabled": auto,
            "AutoRearmDelayMs": delay, "AutoRearmMaxRepeats": repeats,
        }
        mapping = legacy.profile(
            horns=row,
            index_only={"Enabled": True, "ActionId": "cursor_move",
                        "MoveCursor": False})
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose="index_only"),
            mapping=mapping)

    def step(self, pose, ms, offset=0.0):
        if pose is None:
            points, fingers = None, UNKNOWN
        else:
            points = legacy.hand()
            points[8] = NormalizedPoint(.44 + offset, .53)
            states = FINGER_POSES[pose]
            fingers = FingerPattern(states, "SYNTHETIC", sum(states))
        return self.gate.tick(
            points, fingers, ms, control=self.owner, lease=self.lease)

    def arm(self):
        for ms in (0, 80, 160):
            self.step("index_only", ms)
        self.assertTrue(self.gate.ready)

    def first_down(self):
        self.arm()
        self.step("horns", 200)
        result = self.step("horns", 300, .06)
        self.assertEqual(result.state, "holding")
        self.assertEqual(self.cursor.downs, 1)
        self.assertTrue(self.cursor.held)

    def test_missing_legacy_field_keeps_original_behavior(self):
        old = legacy.profile(horns={
            "Enabled": True, "ActionId": "left_hold",
            "TriggerEnabled": False, "HoldEnabled": True,
            "MoveCursor": True})
        self.assertFalse(old.for_pose("horns").cursor_move_while_holding_only)

    def test_new_flag_is_optin_and_frozen_in_snapshot(self):
        self.assertTrue(self.gate.mapping.for_pose(
            "horns").cursor_move_while_holding_only)

    def test_reject_non_boolean_flag(self):
        for value in (1, "true", None, [], {"value": True}):
            with self.subTest(value=value):
                self.assertIsNone(parse_mapping_snapshot(
                    legacy.encode(legacy.document(horns={
                        "Enabled": True, "ActionId": "left_hold",
                        "TriggerEnabled": False, "HoldEnabled": True,
                        "MoveCursor": True,
                        "CursorMoveWhileHoldingOnly": value}))))

    def test_reject_mode_without_cursor(self):
        self.assertIsNone(parse_mapping_snapshot(
            legacy.encode(legacy.document(horns={
                "Enabled": True, "ActionId": "left_hold",
                "TriggerEnabled": False, "HoldEnabled": True,
                "MoveCursor": False,
                "CursorMoveWhileHoldingOnly": True}))))

    def test_reject_mode_for_disabled_pose(self):
        self.assertIsNone(parse_mapping_snapshot(
            legacy.encode(legacy.document(horns={
                "Enabled": False, "ActionId": "left_hold",
                "TriggerEnabled": False, "HoldEnabled": True,
                "MoveCursor": True,
                "CursorMoveWhileHoldingOnly": True}))))

    def test_reject_mode_for_click_trigger(self):
        self.assertIsNone(parse_mapping_snapshot(
            legacy.encode(legacy.document(horns={
                "Enabled": True, "ActionId": "left_click",
                "TriggerEnabled": True, "HoldEnabled": False,
                "MoveCursor": True,
                "CursorMoveWhileHoldingOnly": True}))))

    def test_reject_mode_for_trigger_plus_hold(self):
        self.assertIsNone(parse_mapping_snapshot(
            legacy.encode(legacy.document(horns={
                "Enabled": True, "ActionId": "left_hold",
                "TriggerEnabled": True, "HoldEnabled": True,
                "MoveCursor": True,
                "CursorMoveWhileHoldingOnly": True}))))

    def test_accept_explicit_drag_mode(self):
        self.make_gate(action="drag")
        self.assertTrue(self.gate.mapping.for_pose("horns")
                        .cursor_move_while_holding_only)

    def test_accept_right_hold_movement_without_auto(self):
        self.make_gate(action="right_hold")
        self.assertTrue(self.gate.mapping.for_pose("horns")
                        .cursor_move_while_holding_only)

    def test_no_movement_while_waiting_for_hold(self):
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 230, .05).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_holding_starts_despite_continuing_finger_motion(self):
        self.first_down()
        self.assertEqual(self.cursor.moves, [])
        self.assertTrue(self.cursor.held)

    def test_high_frequency_prepress_motion_does_not_block_hold(self):
        self.arm()
        self.step("horns", 200)
        for ts, dx in ((230, .02), (260, .04), (290, .06)):
            self.assertEqual(self.step("horns", ts, dx).reason,
                             "mapped_action_dwell")
        self.assertEqual(self.step("horns", 300, .08).state, "holding")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 1)

    def test_first_postdown_frame_initializes_anchor_only(self):
        self.first_down()
        before = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 330, .10).state, "holding")
        self.assertEqual(len(self.cursor.moves), before)

    def test_cursor_moves_after_button_is_down(self):
        self.first_down()
        self.step("horns", 330, .10)
        before = self.cursor.position()
        self.assertEqual(self.step("horns", 360, .16).state, "holding")
        self.assertNotEqual(self.cursor.position(), before)
        self.assertEqual(self.cursor.downs, 1)

    def test_legacy_mode_can_move_before_hold(self):
        self.make_gate(mode=False)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 230, .05)
        self.step("horns", 260, .09)
        self.assertGreater(len(self.cursor.moves), 0)
        self.assertFalse(self.cursor.held)

    def test_legacy_movement_may_extend_hover_settle(self):
        self.make_gate(mode=False)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 230, .05)
        self.assertEqual(self.step("horns", 300, .10).reason,
                         "mapped_hover_settle")
        self.assertEqual(self.cursor.downs, 0)

    def test_no_position_jump_from_prepress_motion(self):
        self.first_down()
        pos = self.cursor.position()
        self.step("horns", 330, .27)
        self.assertEqual(self.cursor.position(), pos)
        self.step("horns", 360, .27)
        self.assertEqual(self.cursor.position(), pos)

    def test_max_hold_releases_before_any_last_frame_move(self):
        self.first_down()
        self.step("horns", 330, .10)
        self.step("horns", 360, .14)
        before = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 800, .20).reason,
                         "hold_safety_limit")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)
        self.assertEqual(len(self.cursor.moves), before)

    def test_no_movement_after_release_without_auto(self):
        self.first_down()
        self.step("horns", 800)
        moves = len(self.cursor.moves)
        for t in (900, 1000, 1100):
            self.step("horns", t, .10)
        self.assertEqual(len(self.cursor.moves), moves)
        self.assertEqual(self.cursor.downs, 1)

    def test_auto_drag_stays_still_between_cycles(self):
        self.make_gate(auto=True)
        self.first_down()
        self.step("horns", 800)
        before = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 950, .08).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(self.step("horns", 1100, .15).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(len(self.cursor.moves), before)
        self.assertFalse(self.cursor.held)

    def test_auto_drag_second_down_after_delay_and_holdstart(self):
        self.make_gate(auto=True)
        self.first_down()
        self.step("horns", 800)
        self.step("horns", 1100, .04)  # auto-rearms for second cycle
        self.assertEqual(self.step("horns", 1150, .09).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.step("horns", 1200, .13).state, "holding")
        self.assertEqual(self.cursor.downs, 2)
        self.assertEqual(self.cursor.ups, 1)

    def test_lost_hand_releases_immediately(self):
        self.first_down()
        self.assertEqual(self.step(None, 320).reason,
                         "no_hand_no_interaction")
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.cursor.held)

    def test_open_palm_releases_immediately(self):
        self.first_down()
        self.step("open_palm", 320)
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.cursor.held)

    def test_changing_pose_releases_immediately(self):
        self.first_down()
        self.step("ily", 320)
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.cursor.held)

    def test_f12_stops_and_releases(self):
        self.first_down()
        self.cursor.f12 = True
        self.assertEqual(self.step("horns", 320).reason,
                         "emergency_f12")
        self.assertEqual(self.cursor.ups, 1)
        self.assertTrue(self.gate.finished)

    def test_frame_gap_still_releases(self):
        self.first_down()
        self.assertEqual(self.step("horns", 1050).reason, "tracking_gap")
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.cursor.held)

    def test_failed_press_does_not_move_or_retry(self):
        self.arm()
        self.cursor.fail_press = True
        self.step("horns", 200)
        result = self.step("horns", 300, .08)
        self.assertNotEqual(result.state, "holding")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_stop_during_dwell_never_moves(self):
        self.arm()
        self.step("horns", 200)
        self.assertTrue(self.gate.stop())
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_auto_drag_budget_still_applies(self):
        self.make_gate(auto=True)
        self.gate._drag_budget.limit = 1
        self.first_down()
        self.step("horns", 800)
        self.assertEqual(self.step("horns", 1100).reason,
                         "mapped_drag_rate_limit")
        self.assertEqual(self.cursor.downs, 1)

    def test_right_hold_releases_after_mode_enabled(self):
        self.make_gate(action="right_hold", auto=False)
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 300, .08).state, "holding")
        self.assertEqual(self.cursor.right_downs, 1)
        self.step("horns", 330, .10)
        self.step("horns", 360, .16)
        self.assertGreater(len(self.cursor.moves), 0)
        self.step("open_palm", 400)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertFalse(self.cursor.right_held)


if __name__ == "__main__":
    unittest.main()
