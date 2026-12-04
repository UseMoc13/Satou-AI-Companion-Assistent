"""C16-G21.5 fake-only: accurately labeled rate/rearm and selectable cursor anchor.

No camera, Win32 input, screen data, private files, cloud or voice.
Import existing TestCase fixture by MODULE alias to prevent auto-discovery.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as g193
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_tuning_g15 import (
    CURSOR_LANDMARKS, GestureTuning, parse_capri_args,
)
from test_c16_g12_cvzone_finger_preview import hand
from test_c16_g14_three_gesture_desktop import TestCursor


class G215AnchorHintTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()

    def mapping_gate(self, anchor=8, **rules):
        return MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(cursor_landmark=anchor),
            mapping=g193.profile(**rules))

    def step(self, gate, pattern, now_ms, points=None):
        if pattern is None:
            fingers = UNKNOWN
        else:
            fingers = FingerPattern(pattern, "SYNTHETIC", sum(pattern))
        return gate.tick(points, fingers, now_ms,
                         control=self.owner, lease=self.lease)

    def arm(self, gate):
        palm = hand(thumb=True, index=True, middle=True,
                    ring=True, pinky=True)
        for ms in (0, 80, 160):
            self.step(gate, (True,) * 5, ms, palm)
        self.assertTrue(gate.ready)

    def test_safe_default_is_index_tip_eight(self):
        self.assertEqual(CURSOR_LANDMARKS, (8, 6, 5, 9))
        self.assertEqual(GestureTuning().cursor_landmark, 8)

    def test_four_allowlisted_anchors_are_valid(self):
        for landmark in CURSOR_LANDMARKS:
            with self.subTest(landmark=landmark):
                self.assertEqual(GestureTuning(
                    cursor_landmark=landmark).cursor_landmark, landmark)

    def test_unknown_bool_and_string_anchors_fail_closed(self):
        for bad in (0, 7, 10, 20, -1, True, False, "8", 8.0):
            with self.subTest(landmark=bad), self.assertRaises(ValueError):
                GestureTuning(cursor_landmark=bad)

    def test_historical_ten_and_thirteen_field_cli_default_to_eight(self):
        base = ["--capri-gesture-g15", "balanced", "100", "balanced",
                "100", "240", "0", "0", "1", "100"]
        for args in (base, base + ["100", "10", "1"]):
            self.assertEqual(parse_capri_args(args).cursor_landmark, 8)

    def test_new_fourteen_field_cli_accepts_only_allowlist(self):
        base = ["--capri-gesture-g20", "balanced", "100", "balanced",
                "100", "240", "0", "0", "1", "100", "100", "10", "1"]
        for landmark in CURSOR_LANDMARKS:
            with self.subTest(landmark=landmark):
                self.assertEqual(parse_capri_args(
                    base + [str(landmark)]).cursor_landmark, landmark)

    def test_malformed_or_unknown_cli_anchor_is_rejected(self):
        base = ["--capri-gesture-g20", "balanced", "100", "balanced",
                "100", "240", "0", "0", "1", "100", "100", "10", "1"]
        for bad in ("0", "7", "21", "-1", "8;cmd", "true", ""):
            with self.subTest(raw=bad):
                self.assertIsNone(parse_capri_args(base + [bad]))

    def test_mapped_move_anchor_eight_ignores_palm_shift(self):
        gate = self.mapping_gate(
            index_only={"Enabled": True, "ActionId": "cursor_move",
                        "MoveCursor": True})
        self.assertEqual(gate.cursor_landmark, 8)
        for i in range(6):
            points = hand(index=True)
            points[9] = type(points[9])(.50 + i * .016, .50)
            self.step(gate, (False, True, False, False, False),
                      i * 60, points)
        self.assertEqual(self.cursor.moves, [])

    def test_mapped_selected_palm_anchor_nine_moves_with_palm(self):
        gate = self.mapping_gate(
            9, index_only={"Enabled": True, "ActionId": "cursor_move",
                           "MoveCursor": True})
        for i in range(6):
            points = hand(index=True)
            points[9] = type(points[9])(.50 + i * .016, .50)
            self.step(gate, (False, True, False, False, False),
                      i * 60, points)
        self.assertGreater(len(self.cursor.moves), 0)

    def test_mapped_selected_pip_six_tracks_only_pip(self):
        gate = self.mapping_gate(
            6, index_only={"Enabled": True, "ActionId": "cursor_move",
                           "MoveCursor": True})
        for i in range(6):
            points = hand(index=True)
            points[6] = type(points[6])(.44 + i * .014, .40)
            self.step(gate, (False, True, False, False, False),
                      i * 60, points)
        self.assertGreater(len(self.cursor.moves), 0)

    def test_mapped_shaka_action_uses_same_index_tip_anchor(self):
        gate = self.mapping_gate(
            shaka={"Enabled": True, "ActionId": "left_click",
                   "TriggerMs": 1500, "MoveCursor": True})
        self.arm(gate)
        for i in range(6):
            points = hand(thumb=True, pinky=True)
            points[9] = type(points[9])(.50 + i * .016, .50)
            self.step(gate, (True, False, False, False, True),
                      200 + i * 60, points)
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_legacy_moving_mode_also_uses_tip_default(self):
        gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                speed="balanced", tuning=GestureTuning())
        for i in range(6):
            points = hand(index=True)
            points[9] = type(points[9])(.50 + i * .016, .50)
            self.step(gate, (False, True, False, False, False),
                      i * 60, points)
        self.assertEqual(self.cursor.moves, [])

    def test_legacy_can_select_mcp_five(self):
        gate = ThreeGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(cursor_landmark=5))
        for i in range(6):
            points = hand(index=True)
            points[5] = type(points[5])(.44 + i * .016, .50)
            self.step(gate, (False, True, False, False, False),
                      i * 60, points)
        self.assertGreater(len(self.cursor.moves), 0)

    def test_open_palm_and_no_hand_never_move_any_anchor(self):
        for landmark in CURSOR_LANDMARKS:
            with self.subTest(landmark=landmark):
                gate = self.mapping_gate(landmark)
                for i in range(5):
                    p = hand(thumb=True, index=True, middle=True,
                             ring=True, pinky=True)
                    p[landmark] = type(p[landmark])(
                        p[landmark].x + i * .013, p[landmark].y)
                    self.step(gate, (True,) * 5, i * 60, p)
                self.step(gate, None, 320, None)
                self.assertEqual(self.cursor.moves, [])

    def test_scroll_does_not_move_pointer_even_palm_selected(self):
        gate = self.mapping_gate(
            9, fist={"Enabled": True, "ActionId": "scroll_up",
                     "TriggerMs": 20})
        self.arm(gate)
        for i in range(5):
            points = hand()
            points[9] = type(points[9])(.50, .50 - i * .012)
            self.step(gate, (False,) * 5, 200 + i * 70, points)
        self.assertEqual(self.cursor.moves, [])

    def test_requires_neutral_hint_is_not_rate_limit(self):
        gate = self.mapping_gate()
        hint = gate.action_hint("mapped_requires_neutral", 200)
        self.assertIn("OPEN PALM", hint)
        self.assertIn("NOT a rate limit", hint)
        self.assertNotIn("wait", hint)

    def test_real_button_rate_hint_shows_wait_not_false_ready(self):
        gate = self.mapping_gate(shaka={
            "Enabled": True, "ActionId": "left_click"})
        for ms in range(100, 112):
            self.assertTrue(gate._button_budget.record(ms))
        hint = gate.action_hint("mapped_action_rate_limit", 200)
        self.assertIn("CLICK RATE: wait", hint)
        self.assertIn("then OPEN PALM", hint)
        self.assertIn("CLICK RATE", gate.rate_status(200, "shaka"))
        self.assertIn("RATE ready: OPEN PALM",
                      gate.action_hint("mapped_action_rate_limit", 30150))

    def test_other_action_rate_does_not_mislabel_current_click_pose(self):
        gate = self.mapping_gate(
            shaka={"Enabled": True, "ActionId": "left_click"})
        for i in range(4):
            self.assertTrue(gate._drag_budget.record(100 + i))
        self.assertEqual(gate.rate_status(200, "shaka"), "CLICK READY 0/12 (30s)")

    def test_hold_limit_message_is_distinct_from_quota(self):
        gate = self.mapping_gate()
        self.assertIn("HOLD LIMIT",
                      gate.action_hint("drag_safety_limit", 200))
        self.assertEqual(gate.action_hint("mapped_pose_dwell", 200), "")


if __name__ == "__main__":
    unittest.main()
