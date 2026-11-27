"""G22.3 synthetic-only selectable rearm pose and guard regression.

No real webcam, Windows mouse, keyboard, microphone, cloud, files or tools.
All candidates use exact synthetic 5-bit hand pattern and fake input.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import (
    GestureTuning, NEUTRAL_REARM_POSES, parse_capri_args,
)
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g222_rate_controls import argv14

STATES = dict(legacy.STATES)
STATES.update({
    "index_only": (False, True, False, False, False),
    "thumb_only": (True, False, False, False, False),
    "middle_only": (False, False, True, False, False),
    "ring_only": (False, False, False, True, False),
    "pinky_only": (False, False, False, False, True),
    "cursor_only": (False, True, False, True, False),
})
FINGERS = (
    "index_only", "thumb_only", "middle_only", "ring_only", "pinky_only",
)


def mapping(**updates):
    initial = {
        name: {"ActionId": "cursor_move", "Enabled": True,
               "MoveCursor": True} for name in FINGERS
    }
    initial["shaka"] = {
        "ActionId": "left_click", "Enabled": True,
        "TriggerEnabled": True, "HoldEnabled": False,
        "TriggerMs": 20, "CooldownMs": 20, "MoveCursor": False,
    }
    initial.update(updates)
    return legacy.profile(**initial)


class G223NeutralRearmTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = self.make_gate()

    def make_gate(self, mode="cursor_move", **updates):
        return MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose=mode),
            mapping=mapping(**updates))

    def step(self, pose, ms):
        if pose is None:
            points, pattern = None, UNKNOWN
        else:
            points = legacy.hand()
            states = STATES[pose]
            pattern = FingerPattern(states, "SYNTHETIC", sum(states))
        return self.gate.tick(
            points, pattern, ms, control=self.owner, lease=self.lease)

    def arm(self, pose, start=0):
        for dt in (0, 80, 160):
            self.step(pose, start + dt)

    def click(self, start=200):
        self.step("shaka", start)
        return self.step("shaka", start + 30)

    def test_default_any_cursor_move_preserves_legacy_rearm(self):
        self.arm("index_only")
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_left_click")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_index_only_rearms_when_explicitly_selected(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_left_click")

    def test_index_dwell_149ms_does_not_rearm_but_150ms_does(self):
        self.gate = self.make_gate("index_only")
        for ms in (0, 80, 149):
            self.step("index_only", ms)
        self.assertFalse(self.gate.ready)
        self.step("index_only", 150)
        self.assertTrue(self.gate.ready)

    def test_index_mode_other_cursor_pose_still_moves_but_cannot_rearm(self):
        self.gate = self.make_gate("index_only")
        self.arm("thumb_only")
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_index_mode_cursor_only_fallback_cannot_rearm(self):
        self.gate = self.make_gate("index_only")
        self.arm("cursor_only")
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_default_cursor_only_fallback_remains_legacy_usable(self):
        self.arm("cursor_only")
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_left_click")

    def test_only_open_palm_mode_disallows_all_cursor_rearms(self):
        self.gate = self.make_gate("open_palm")
        self.arm("index_only")
        self.assertFalse(self.gate.ready)
        self.step("open_palm", 200)
        self.step("open_palm", 380)
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click(420).reason, "mapped_left_click")

    def test_open_palm_still_rearms_in_index_mode(self):
        self.gate = self.make_gate("index_only")
        self.arm("open_palm")
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_left_click")

    def test_each_explicit_single_finger_may_rearm_only_if_cursor_mapped(self):
        for name in FINGERS:
            with self.subTest(name=name):
                self.cursor = TestCursor()
                self.gate = self.make_gate(name)
                self.arm(name)
                self.assertTrue(self.gate.ready)
                self.assertEqual(self.click().reason, "mapped_left_click")

    def test_named_finger_disabled_mapping_does_not_arm(self):
        self.gate = self.make_gate("index_only", index_only={
            "ActionId": "cursor_move", "Enabled": False, "MoveCursor": True})
        self.arm("index_only")
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_named_finger_mapped_to_click_is_never_hidden_neutral(self):
        self.gate = self.make_gate("index_only", index_only={
            "ActionId": "right_click", "Enabled": True,
            "MoveCursor": False, "TriggerMs": 20, "CooldownMs": 20})
        self.arm("index_only")
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.cursor.right_clicks, 0)
        self.assertEqual(self.click().reason, "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_rearm_never_changes_successful_action_quota(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.click()
        self.assertEqual(self.gate._button_budget.in_window, 1)
        self.arm("index_only", 260)
        self.assertEqual(self.gate._button_budget.in_window, 1)
        self.click(450)
        self.assertEqual(self.cursor.left_clicks, 2)
        self.assertEqual(self.gate._button_budget.in_window, 2)

    def test_exhausted_quota_still_blocks_after_selected_index_rearm(self):
        self.gate = self.make_gate("index_only")
        for ts in range(100, 112):
            self.gate._button_budget.record(ts)
        self.arm("index_only")
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.click().reason, "mapped_action_rate_limit")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_hand_loss_never_arms_and_invalidates_ready(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.assertTrue(self.gate.ready)
        self.step(None, 190)
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.click(220).reason, "mapped_requires_neutral")

    def test_selected_index_rearm_after_click_requires_new_dwell(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.click()
        self.step("index_only", 260)
        self.assertFalse(self.gate.ready)
        self.step("index_only", 409)
        self.assertFalse(self.gate.ready)
        self.step("index_only", 410)
        self.assertTrue(self.gate.ready)

    def test_f12_always_overrides_selected_finger_rearm(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.cursor.f12 = True
        result = self.step("shaka", 200)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_config_strict_allowlist_and_boolean_rejection(self):
        for mode in ("cursor_move", "open_palm", *FINGERS):
            self.assertIn(mode, NEUTRAL_REARM_POSES)
            self.assertEqual(GestureTuning(neutral_rearm_pose=mode)
                             .neutral_rearm_pose, mode)
        for bad in (None, 8, True, "index_fingertip", "shaka",
                    "cursor_only", "index_only ", "", "none"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                GestureTuning(neutral_rearm_pose=bad)

    def test_old_eighteen_field_cli_keeps_legacy_cursor_mode(self):
        argv18 = argv14() + ["10", "12", "4", "100"]
        self.assertEqual(parse_capri_args(argv18).neutral_rearm_pose,
                         "cursor_move")

    def test_new_nineteen_field_cli_roundtrip(self):
        argv18 = argv14() + ["10", "12", "4", "100"]
        for mode in ("cursor_move", "open_palm", *FINGERS):
            with self.subTest(mode=mode):
                out = parse_capri_args(argv18 + [mode])
                self.assertIsNotNone(out)
                self.assertEqual(out.neutral_rearm_pose, mode)

    def test_cli_rejects_unrecognized_rearm_or_extra_argument(self):
        argv18 = argv14() + ["10", "12", "4", "100"]
        for value in ("shaka", "cursor_only", "open-palm", "OFF"):
            self.assertIsNone(parse_capri_args(argv18 + [value]))
        self.assertIsNone(parse_capri_args(argv18 + ["index_only", "X"]))

    def test_preview_explains_index_rearm_is_not_rate_limit(self):
        self.gate = self.make_gate("index_only")
        hint = self.gate.action_hint("mapped_requires_neutral", 200)
        self.assertIn("OPEN PALM 150ms", hint)
        self.assertIn("INDEX 150ms", hint)
        self.assertIn("NOT a rate limit", hint)

    def test_preview_warns_to_use_open_palm_if_index_is_click_mapped(self):
        self.gate = self.make_gate("index_only", index_only={
            "ActionId": "left_click", "Enabled": True, "MoveCursor": False})
        hint = self.gate.action_hint("mapped_requires_neutral", 200)
        self.assertIn("OPEN PALM 150ms", hint)
        self.assertNotIn("INDEX 150ms", hint)

    def test_preview_rearm_ready_on_chosen_index_cursor_pose(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.assertIn("REARM READY", self.gate.rate_status(160, "index_only"))
        self.assertIn("INDEX", self.gate.rate_status(160, "index_only"))

    def test_finished_trigger_preview_shows_index_as_option(self):
        self.gate = self.make_gate("index_only")
        self.arm("index_only")
        self.click()
        self.assertEqual(self.gate.rate_status(230, "shaka"),
                         "CLICK DONE | OPEN PALM / INDEX")

    def test_open_palm_mode_does_not_claim_alternative(self):
        self.gate = self.make_gate("open_palm")
        hint = self.gate.action_hint("mapped_requires_neutral", 200)
        self.assertIn("OPEN PALM", hint)
        self.assertNotIn("INDEX", hint)
        self.assertNotIn("CURSOR MOVE", hint)


if __name__ == "__main__":
    unittest.main()
