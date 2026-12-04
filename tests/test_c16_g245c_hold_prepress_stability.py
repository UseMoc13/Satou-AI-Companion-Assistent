"""G24.5c: synthetic-only Hold-before-DOWN jitter regression.

Real MappedGestureGate, synthetic FingerPattern and fake cursor only.
No camera, HWND, pointer mutation, Mic, network, files, or privileged input.
G24.5c changes NO active-Hold release tolerance or action permissions.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_gate_g193 import (
    MappedGestureGate, PRE_ACTION_BLIP_MS,
    HOLD_PREPRESS_BLIP_MS, HOLD_PREPRESS_MAX_BLIPS,
    HOLD_PREPRESS_RECONFIRM_MS,
)
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor

STATES = {
    "horns": (False, True, False, False, True),
    "ily": (True, True, False, False, True),
    "index_only": (False, True, False, False, False),
    "open_palm": (True, True, True, True, True),
    "thumb_only": (True, False, False, False, False),
    "peace": (False, True, True, False, False),
}


class G245cHoldStabilityTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.configure()

    def configure(self, *, action="right_hold", hold_start=250,
                  max_hold=1000, trigger=False, **extra):
        row = {
            "Enabled": True,
            "ActionId": action,
            "TriggerEnabled": trigger,
            "HoldEnabled": True,
            "HoldStartMs": hold_start,
            "MaxHoldMs": max_hold,
            "CooldownMs": 20,
            "MoveCursor": False,
        }
        row.update(extra)
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose="index_only"),
            mapping=legacy.profile(
                horns=row,
                index_only={"Enabled": True, "ActionId": "cursor_move",
                            "TriggerEnabled": True, "HoldEnabled": False,
                            "MoveCursor": False},
            ),
        )

    def step(self, pose, ms):
        if pose is None:
            points, pattern = None, UNKNOWN
        else:
            points = legacy.hand()
            fingers = STATES[pose]
            pattern = FingerPattern(
                fingers, "SYNTHETIC", sum(fingers))
        return self.gate.tick(
            points, pattern, ms, control=self.owner, lease=self.lease)

    def arm(self):
        for ms in (0, 80, 160):
            self.step("index_only", ms)
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_horns_right_hold_only_configured(self):
        rule = self.gate.mapping.for_pose("horns")
        self.assertEqual(rule.action, "right_hold")
        self.assertFalse(rule.trigger)
        self.assertTrue(rule.hold)

    def test_grace_is_short_and_bounded(self):
        self.assertEqual(PRE_ACTION_BLIP_MS, 100)
        self.assertTrue(100 <= HOLD_PREPRESS_BLIP_MS <= 150)
        self.assertEqual(HOLD_PREPRESS_MAX_BLIPS, 3)
        self.assertTrue(50 <= HOLD_PREPRESS_RECONFIRM_MS <= 100)

    def test_clean_horns_hold_unchanged(self):
        self.arm()
        self.assertEqual(self.step("horns", 200).reason, "mapped_pose_dwell")
        self.assertEqual(self.step("horns", 449).reason, "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 450).state, "holding")
        self.assertTrue(self.cursor.right_held)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_three_short_ily_blips_before_down_survive(self):
        self.arm()
        self.step("horns", 200)
        for ms in (240, 270, 300):
            self.assertEqual(
                self.step("ily", ms).reason, "mapped_pose_blip_guard")
            self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.gate.pose, "horns")
        self.assertTrue(self.gate.pose_authorized)
        self.assertEqual(self.step("horns", 330).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 460).state, "holding")
        self.assertTrue(self.cursor.right_held)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_return_first_frame_never_auto_presses_after_blip(self):
        self.configure(hold_start=20)
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("ily", 225).reason,
                         "mapped_pose_blip_guard")
        self.assertEqual(self.step("horns", 275).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 364).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 365).reason,
                         "mapped_right_hold")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_more_than_three_blips_disarms(self):
        self.arm()
        self.step("horns", 200)
        for ms in (220, 240, 260):
            self.assertEqual(self.step("ily", ms).reason,
                             "mapped_pose_blip_guard")
        self.assertEqual(self.step("ily", 280).reason,
                         "mapping_pose_disabled")
        self.assertFalse(self.gate.pose_authorized)
        self.assertEqual(self.step("horns", 320).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_one_long_mismatch_disarms(self):
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("ily", 360).reason,
                         "mapping_pose_disabled")
        self.assertEqual(self.step("horns", 420).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_second_small_burst_requires_new_reconfirmation(self):
        self.configure(hold_start=20)
        self.arm()
        self.step("horns", 200)
        self.step("ily", 215)
        self.assertEqual(self.step("horns", 235).reason,
                         "mapped_action_dwell")
        self.step("ily", 275)
        self.assertEqual(self.step("horns", 300).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.step("horns", 389).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 390).state, "holding")

    def test_never_arms_horns_without_selected_neutral(self):
        self.assertEqual(self.step("horns", 0).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.step("ily", 30).reason,
                         "mapping_pose_disabled")
        self.assertEqual(self.step("horns", 80).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_no_hand_immediately_discards_grace(self):
        self.arm()
        self.step("horns", 200)
        self.step("ily", 220)
        self.assertEqual(self.step(None, 250).reason,
                         "no_hand_no_interaction")
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.step("horns", 300).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_open_palm_never_blip_graced(self):
        self.arm()
        self.step("horns", 200)
        self.step("ily", 220)
        self.assertEqual(self.step("open_palm", 240).reason,
                         "open_palm_cursor_frozen")
        self.assertEqual(self.gate.pose, "open_palm")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_other_enabled_action_never_inherits_hold_authorization(self):
        self.configure(hold_start=20)
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose="index_only"),
            mapping=legacy.profile(
                horns={"Enabled": True, "ActionId": "right_hold",
                       "TriggerEnabled": False, "HoldEnabled": True,
                       "HoldStartMs": 20, "CooldownMs": 20},
                ily={"Enabled": True, "ActionId": "left_click",
                     "TriggerEnabled": True, "HoldEnabled": False,
                     "TriggerMs": 20},
                index_only={"Enabled": True, "ActionId": "cursor_move",
                            "MoveCursor": False},
            ))
        self.arm()
        self.step("horns", 200)
        result = self.step("ily", 220)
        self.assertNotEqual(result.reason, "mapped_pose_blip_guard")
        self.assertEqual(self.cursor.right_downs, 0)
        self.assertEqual(self.step("horns", 260).reason,
                         "mapped_requires_neutral")

    def test_active_hold_releases_immediately_on_ily(self):
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 450).state, "holding")
        self.assertTrue(self.cursor.right_held)
        result = self.step("ily", 460)
        self.assertNotEqual(result.reason, "mapped_pose_blip_guard")
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_active_hold_releases_on_open_palm(self):
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        self.step("open_palm", 460)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_active_hold_releases_on_hand_loss(self):
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        self.step(None, 460)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_f12_during_prepress_grace_stops(self):
        self.arm()
        self.step("horns", 200)
        self.step("ily", 215)
        self.cursor.f12 = True
        self.assertEqual(self.step("horns", 230).reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_physical_mouse_button_blocks_prepress(self):
        self.arm()
        self.step("horns", 200)
        self.step("ily", 225)
        self.cursor.physical_button = True
        result = self.step("horns", 250)
        self.assertEqual(result.reason, "mouse_button_held")
        self.assertEqual(self.cursor.right_downs, 0)

    def test_hold_max_duration_still_releases(self):
        self.configure(max_hold=500)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        self.assertTrue(self.cursor.right_held)
        self.assertEqual(self.step("horns", 950).reason, "hold_safety_limit")
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertFalse(self.cursor.right_held)

    def test_maxhold_lockout_never_reuses_prepress_grace(self):
        self.configure(max_hold=500)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        self.assertEqual(self.step("horns", 950).reason,
                         "hold_safety_limit")
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.step("ily", 960).reason,
                         "mapping_pose_disabled")
        self.assertEqual(self.step("horns", 1000).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_single_hold_down_never_auto_repeats(self):
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        for ts in (475, 600, 750):
            self.assertEqual(self.step("horns", ts).state, "holding")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_trigger_only_click_keeps_old_one_blip_rule(self):
        self.configure(action="left_click", trigger=True,
                       HoldEnabled=False, hold_start=250)
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("ily", 215).reason,
                         "mapped_pose_blip_guard")
        self.assertEqual(self.step("ily", 235).reason,
                         "mapping_pose_disabled")
        self.assertEqual(self.step("horns", 270).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_left_hold_gets_same_prepress_protection(self):
        self.configure(action="left_hold")
        self.arm()
        self.step("horns", 200)
        for ts in (215, 245):
            self.assertEqual(self.step("ily", ts).reason,
                             "mapped_pose_blip_guard")
        self.assertEqual(self.step("horns", 300).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.step("horns", 450).state, "holding")
        self.assertTrue(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)


if __name__ == "__main__":
    unittest.main()
