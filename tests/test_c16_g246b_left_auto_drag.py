"""G24.6b: opt-in repeated LEFT DOWN + pointer move + LEFT UP.

Synthetic cursor and hand only. No OS input, camera, mic or cloud.
Normal 700ms frame-gap, input ownership, rate and Max Hold remain strict.
"""
import unittest

import test_c16_g193_mapping_runtime_optin as g193
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor

FINGERS = {
    "horns": (False, True, False, False, True),
    "ily": (True, True, False, False, True),
    "index_only": (False, True, False, False, False),
    "open_palm": (True, True, True, True, True),
}


class G246bLeftAutoDragTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.configure()
        self.addCleanup(self.gate.stop)

    def configure(self, *, delay=300, repeats=2, max_hold=500,
                  auto=True, action="left_hold", move=True):
        row = {
            "Enabled": True, "ActionId": action,
            "TriggerEnabled": False, "HoldEnabled": True,
            "MoveCursor": move, "HoldStartMs": 100,
            "MaxHoldMs": max_hold, "CooldownMs": 20,
            "AutoRearmEnabled": auto,
            "AutoRearmDelayMs": delay,
            "AutoRearmMaxRepeats": repeats,
        }
        snapshot = g193.profile(
            horns=row,
            index_only={"Enabled": True, "ActionId": "cursor_move",
                        "MoveCursor": False})
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose="index_only"),
            mapping=snapshot)

    def step(self, name, ms, offset=0.0):
        if name is None:
            hand, pattern = None, UNKNOWN
        else:
            hand = g193.hand()
            hand[8] = NormalizedPoint(.44 + offset, .53)
            vals = FINGERS[name]
            pattern = FingerPattern(vals, "SYNTHETIC", sum(vals))
        return self.gate.tick(
            hand, pattern, ms, control=self.owner, lease=self.lease)

    def arm(self):
        for t in (0, 80, 160):
            self.step("index_only", t)
        self.assertTrue(self.gate.ready)

    def first_down(self):
        self.arm()
        self.assertEqual(self.step("horns", 200).reason,
                         "mapped_pose_dwell")
        result = self.step("horns", 450)
        self.assertEqual(result.state, "holding")
        self.assertTrue(self.cursor.held)
        self.assertEqual(self.cursor.downs, 1)

    def first_up(self):
        self.first_down()
        result = self.step("horns", 950)
        self.assertEqual(result.reason, "hold_safety_limit")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def second_down(self):
        self.first_up()
        self.assertEqual(self.step("horns", 1250).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(self.step("horns", 1500).state, "holding")
        self.assertEqual(self.cursor.downs, 2)

    def test_left_hold_cursor_optin_snapshot_accepted(self):
        rule = self.gate.mapping.for_pose("horns")
        self.assertTrue(rule.enabled and rule.hold)
        self.assertFalse(rule.trigger)
        self.assertTrue(rule.move_cursor and rule.auto_rearm_enabled)

    def test_right_hold_cursor_optin_rejected(self):
        self.assertIsNone(parse_mapping_snapshot(g193.encode(g193.document(
            horns={"Enabled": True, "ActionId": "right_hold",
                   "TriggerEnabled": False, "HoldEnabled": True,
                   "MoveCursor": True, "AutoRearmEnabled": True}))))

    def test_plain_drag_action_not_implicitly_autorepeated(self):
        self.assertIsNone(parse_mapping_snapshot(g193.encode(g193.document(
            horns={"Enabled": True, "ActionId": "drag",
                   "TriggerEnabled": False, "HoldEnabled": True,
                   "MoveCursor": True, "AutoRearmEnabled": True}))))

    def test_no_optin_preserves_previous_hold_motion(self):
        self.configure(auto=False)
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 450).state, "holding")
        self.assertEqual(self.cursor.downs, 1)
        self.step("horns", 520, .05)
        self.assertTrue(self.cursor.held)
        self.assertGreater(len(self.cursor.moves), 0)

    def test_initial_autodrag_requires_selected_neutral(self):
        for ts in (200, 400, 600):
            self.step("horns", ts)
        self.assertEqual(self.cursor.downs, 0)

    def test_one_left_down_per_successful_cycle(self):
        self.first_down()
        for ts in (500, 550, 600):
            self.assertEqual(self.step("horns", ts, .04).state, "holding")
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.gate.drags, 1)
        self.assertEqual(self.gate._drag_budget.in_window, 1)

    def test_moves_while_button_actually_held(self):
        self.first_down()
        before = self.cursor.position()
        result = self.step("horns", 520, .05)
        self.assertEqual(result.state, "holding")
        self.assertTrue(self.cursor.held)
        self.assertNotEqual(self.cursor.position(), before)

    def test_no_move_on_maxhold_release_frame(self):
        self.first_down()
        self.step("horns", 520, .05)
        count = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 950, .09).reason,
                         "hold_safety_limit")
        self.assertEqual(len(self.cursor.moves), count)
        self.assertEqual((self.cursor.downs, self.cursor.ups), (1, 1))

    def test_no_move_during_rearm_countdown(self):
        self.first_up()
        moves = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 1100, .12).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(self.step("horns", 1249, .17).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(len(self.cursor.moves), moves)
        self.assertFalse(self.cursor.held)

    def test_rearmed_dwell_stays_still_until_new_down(self):
        self.first_up()
        self.step("horns", 1250, .1)
        moves = len(self.cursor.moves)
        self.assertEqual(self.step("horns", 1300, .2).reason,
                         "mapped_action_dwell")
        self.assertEqual(len(self.cursor.moves), moves)
        self.assertEqual(self.step("horns", 1500, .2).state, "holding")
        self.assertEqual(self.cursor.downs, 2)
        self.assertTrue(self.cursor.held)

    def test_motion_resumes_after_second_down(self):
        self.second_down()
        count = len(self.cursor.moves)
        self.step("horns", 1530, .05)
        self.step("horns", 1560, .10)
        self.assertTrue(self.cursor.held)
        self.assertGreater(len(self.cursor.moves), count)

    def test_repeat_limit_stops_third_extra_down(self):
        self.configure(repeats=1)
        self.second_down()
        self.assertEqual(self.step("horns", 2000).reason,
                         "hold_safety_limit")
        self.assertEqual(self.step("horns", 2300).reason,
                         "mapped_requires_new_neutral")
        self.assertEqual(self.cursor.downs, 2)
        self.assertEqual(self.cursor.ups, 2)
        self.step("horns", 2600)
        self.assertEqual(self.cursor.downs, 2)

    def test_rearm_selection_starts_fresh_sequence(self):
        self.configure(repeats=1)
        self.second_down()
        self.step("horns", 2000)
        self.step("index_only", 2010)
        self.step("index_only", 2160)
        self.assertTrue(self.gate.ready)
        self.step("horns", 2200)
        self.assertEqual(self.step("horns", 2450).state, "holding")
        self.assertEqual(self.cursor.downs, 3)

    def test_drag_budget_blocks_repeat_before_down(self):
        self.gate._drag_budget.limit = 1
        self.first_up()
        self.assertEqual(self.step("horns", 1250).reason,
                         "mapped_drag_rate_limit")
        self.assertFalse(self.gate.pose_authorized)
        self.assertEqual((self.cursor.downs, self.cursor.ups), (1, 1))

    def test_button_budget_blocks_repeat_before_down(self):
        self.gate._button_budget.limit = 1
        self.first_up()
        self.assertEqual(self.step("horns", 1250).reason,
                         "mapped_action_rate_limit")
        self.assertFalse(self.gate.pose_authorized)
        self.assertEqual(self.cursor.downs, 1)

    def test_four_drag_starts_max_in_default_window(self):
        self.configure(repeats=5)
        self.first_up()
        for press_t, release_t in ((1500, 2000), (2550, 3050),
                                    (3600, 4100)):
            self.step("horns", press_t - 250)  # new rearm deadline
            self.assertEqual(self.step("horns", press_t).state, "holding")
            self.assertEqual(self.step("horns", release_t).reason,
                             "hold_safety_limit")
        self.assertEqual(self.gate.drags, 4)
        self.assertEqual(self.step("horns", 4400).reason,
                         "mapped_drag_rate_limit")
        self.assertEqual((self.cursor.downs, self.cursor.ups), (4, 4))

    def test_loss_of_hand_during_wait_cancels(self):
        self.first_up()
        self.step(None, 1000)
        self.assertEqual(self.step("horns", 1300).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.downs, 1)

    def test_open_palm_during_wait_cancels(self):
        self.first_up()
        self.step("open_palm", 1000)
        self.step("horns", 1200)
        self.assertEqual(self.cursor.downs, 1)

    def test_different_pose_during_wait_cancels(self):
        self.first_up()
        self.step("ily", 1010)
        self.step("horns", 1200)
        self.assertEqual(self.cursor.downs, 1)

    def test_f12_during_wait_stops_without_click(self):
        self.first_up()
        self.cursor.f12 = True
        self.assertEqual(self.step("horns", 1100).reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual((self.cursor.downs, self.cursor.ups), (1, 1))

    def test_f12_while_dragging_immediately_releases(self):
        self.first_down()
        self.cursor.f12 = True
        self.assertEqual(self.step("horns", 520).reason, "emergency_f12")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_tracking_gap_releases_and_cancels(self):
        self.first_down()
        self.assertEqual(self.step("horns", 1200).reason, "tracking_gap")
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)
        self.assertEqual(self.step("horns", 1240).reason,
                         "mapped_requires_neutral")

    def test_fail_release_never_rearms(self):
        self.first_down()
        self.cursor.fail_release = True
        self.assertEqual(self.step("horns", 950).reason,
                         "drag_release_failed")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.downs, 1)

    def test_stop_during_auto_wait_cancels(self):
        self.first_up()
        self.assertTrue(self.gate.stop())
        self.assertEqual(self.cursor.downs, 1)
        self.assertEqual(self.cursor.ups, 1)

    def test_physical_button_during_wait_cancels(self):
        self.first_up()
        self.cursor.physical_button = True
        self.assertEqual(self.step("horns", 1100).reason,
                         "mouse_button_held")
        self.assertEqual(self.cursor.downs, 1)

    def test_pose_change_while_down_releases_immediately(self):
        self.first_down()
        self.step("ily", 500)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_open_palm_while_down_releases_immediately(self):
        self.first_down()
        self.step("open_palm", 500)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_hand_loss_while_down_releases_immediately(self):
        self.first_down()
        self.step(None, 500)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)


if __name__ == "__main__":
    unittest.main()
