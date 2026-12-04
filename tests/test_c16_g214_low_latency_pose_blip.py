"""C16-G21.4 local-only low-latency mapped Trigger/Hold + pose blip QA.

Pure synthetic landmarks and fake cursor. No webcam, desktop mouse, Mic,
keyboard, cloud, private files or live OS input are used. Import legacy test
helpers as a MODULE to avoid unittest discovering their TestCase again.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_mapping_gate_g193 import (
    MappedGestureGate, PRE_ACTION_BLIP_MS,
)
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor

STATES = dict(legacy.STATES)
STATES.update({
    "thumb_only": (True, False, False, False, False),
    "thumb_index_middle": (True, True, True, False, False),
    "index_middle_ring": (False, True, True, True, False),
})


class G214TimingPoseTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.configure()

    def configure(self, pose="shaka", action="left_click", **overrides):
        row = {
            "Enabled": True, "ActionId": action,
            "TriggerEnabled": True, "HoldEnabled": False,
            "TriggerMs": 20, "HoldStartMs": 20, "CooldownMs": 200,
            "MoveCursor": False,
        }
        row.update(overrides)
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(),
            mapping=legacy.profile(**{pose: row}),
        )

    def step(self, pose, ms):
        if pose is None:
            hand, pattern = None, UNKNOWN
        else:
            hand = legacy.hand()
            states = STATES[pose]
            pattern = FingerPattern(states, "SYNTHETIC", sum(states))
        return self.gate.tick(hand, pattern, ms, control=self.owner,
                              lease=self.lease)

    def arm(self):
        for ms in (0, 80, 160):
            self.step("open_palm", ms)
        self.assertTrue(self.gate.ready)

    def test_schema_accepts_exact_20_ms_for_trigger_and_hold(self):
        doc = legacy.document(shaka={
            "ActionId": "left_click", "Enabled": True,
            "TriggerMs": 20, "HoldStartMs": 20,
            "TriggerEnabled": True, "HoldEnabled": True})
        rule = parse_mapping_snapshot(legacy.encode(doc)).for_pose("shaka")
        self.assertEqual((rule.trigger_ms, rule.hold_start_ms), (20, 20))

    def test_schema_rejects_19_ms_trigger(self):
        doc = legacy.document(shaka={"TriggerMs": 19})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_schema_rejects_19_ms_hold(self):
        doc = legacy.document(shaka={"HoldStartMs": 19})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_schema_accepts_exact_20_ms_cooldown(self):
        doc = legacy.document(shaka={
            "ActionId": "left_click", "Enabled": True, "CooldownMs": 20})
        rule = parse_mapping_snapshot(legacy.encode(doc)).for_pose("shaka")
        self.assertEqual(rule.cooldown_ms, 20)

    def test_schema_rejects_19_ms_cooldown(self):
        doc = legacy.document(shaka={"CooldownMs": 19})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_20ms_cooldown_governs_trigger_then_hold(self):
        self.configure(action="left_click", TriggerEnabled=True,
                       HoldEnabled=True, CooldownMs=20)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason, "mapped_left_click")
        self.assertEqual(self.step("shaka", 244).reason, "mapped_cooldown")
        self.assertEqual(self.step("shaka", 245).state, "holding")
        self.assertTrue(self.cursor.held)
        self.step("open_palm", 250)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_old_defaults_unchanged(self):
        rule = legacy.profile().for_pose("shaka")
        self.assertEqual((rule.trigger_ms, rule.hold_start_ms), (300, 400))

    def test_shaka_triggers_after_20ms_and_second_frame(self):
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 219).reason, "mapped_pose_dwell")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.step("shaka", 221).reason, "mapped_left_click")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_thumb_index_middle_triggers_with_20ms(self):
        self.configure("thumb_index_middle")
        self.arm()
        self.step("thumb_index_middle", 200)
        self.assertEqual(self.step("thumb_index_middle", 235).state,
                         "triggered")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_index_middle_ring_triggers_with_20ms(self):
        self.configure("index_middle_ring")
        self.arm()
        self.step("index_middle_ring", 200)
        self.assertEqual(self.step("index_middle_ring", 235).state,
                         "triggered")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_one_cursor_only_blip_does_not_disarm_shaka(self):
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("cursor_only", 212).reason,
                         "mapped_pose_blip_guard")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.step("shaka", 238).state, "triggered")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_one_thumb_only_blip_does_not_disarm_shaka(self):
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("thumb_only", 215).reason,
                         "mapped_pose_blip_guard")
        self.assertEqual(self.step("shaka", 235).state, "triggered")

    def test_second_blip_disarms_without_click(self):
        self.arm()
        self.step("shaka", 200)
        self.step("cursor_only", 215)
        self.step("cursor_only", 235)
        for ms in (260, 280):
            self.step("shaka", ms)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertFalse(self.gate.pose_authorized)

    def test_open_palm_and_lost_hand_are_not_blip_graced(self):
        self.arm()
        self.step("shaka", 200)
        self.step(None, 210)
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.step("shaka", 230).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.step("open_palm", 240)
        self.assertEqual(self.gate.pose, "open_palm")

    def test_held_button_releases_immediately_on_other_pose(self):
        self.configure(action="left_hold", TriggerEnabled=False,
                       HoldEnabled=True)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 235).state, "holding")
        self.assertTrue(self.cursor.held)
        result = self.step("thumb_only", 240)
        self.assertNotEqual(result.reason, "mapped_pose_blip_guard")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_20ms_drag_retains_hold_only_and_release_safety(self):
        self.configure(action="drag", TriggerEnabled=False,
                       HoldEnabled=True, MoveCursor=True)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 460).reason, "mapped_drag_hold")
        self.assertEqual(self.cursor.downs, 1)
        self.step("open_palm", 470)
        self.assertEqual(self.cursor.ups, 1)
        self.assertFalse(self.cursor.held)

    def test_action_switch_never_gets_blip_tolerance(self):
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(),
            mapping=legacy.profile(
                shaka={"Enabled": True, "ActionId": "left_click",
                       "TriggerMs": 20, "CooldownMs": 200},
                peace={"Enabled": True, "ActionId": "right_click",
                       "TriggerMs": 20, "CooldownMs": 200}))
        self.arm()
        self.step("shaka", 200)
        self.assertNotEqual(self.step("peace", 210).reason,
                            "mapped_pose_blip_guard")
        self.step("peace", 235)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_mapped_user_cooldown_does_not_inherit_1400ms_hidden_floor(self):
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        self.step("open_palm", 230)
        self.step("open_palm", 380)
        self.step("shaka", 400)
        self.step("shaka", 430)
        self.assertEqual(self.cursor.left_clicks, 2)

    def test_blip_grace_is_bounded(self):
        self.assertTrue(0 < PRE_ACTION_BLIP_MS <= 100)


if __name__ == "__main__":
    unittest.main()
