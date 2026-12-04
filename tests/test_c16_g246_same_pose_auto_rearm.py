"""G24.6: explicit bounded same-pose auto rearm, synthetic-only input.

No real camera, mouse, keyboard, microphone, HWND or cloud.
Auto rearm is OFF in old configs; active hold always releases BEFORE
any possible repeat. The gate still owns F12, rate quotas and consent.
"""
import unittest
import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor


STATES = {
    "horns": (False, True, False, False, True),
    "ily": (True, True, False, False, True),
    "index_only": (False, True, False, False, False),
    "open_palm": (True, True, True, True, True),
}


class G246SamePoseAutoRearmTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.make_gate()

    def make_gate(self, action="right_hold", *, enabled=True,
                  delay=300, repeats=2, trigger=False, hold=True,
                  hold_ms=250, max_hold_ms=500, cooldown=20):
        row = {
            "Enabled": True,
            "ActionId": action,
            "TriggerEnabled": trigger,
            "HoldEnabled": hold,
            "HoldStartMs": hold_ms,
            "TriggerMs": 20,
            "MaxHoldMs": max_hold_ms,
            "CooldownMs": cooldown,
            "MoveCursor": False,
            "AutoRearmEnabled": enabled,
            "AutoRearmDelayMs": delay,
            "AutoRearmMaxRepeats": repeats,
        }
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(neutral_rearm_pose="index_only"),
            mapping=legacy.profile(
                horns=row,
                index_only={"Enabled": True, "ActionId": "cursor_move",
                            "MoveCursor": False}))

    def step(self, pose, ms):
        if pose is None:
            hand, finger = None, UNKNOWN
        else:
            hand = legacy.hand()
            vals = STATES[pose]
            finger = FingerPattern(vals, "SYNTHETIC", sum(vals))
        return self.gate.tick(
            hand, finger, ms, control=self.owner, lease=self.lease)

    def arm(self, start=0):
        for dt in (0, 80, 160):
            self.step("index_only", start + dt)
        self.assertTrue(self.gate.ready)

    def first_right_hold(self):
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 450).state, "holding")
        self.assertTrue(self.cursor.right_held)

    def test_old_row_missing_auto_fields_is_off(self):
        rule = legacy.profile(
            horns={"Enabled": True, "ActionId": "right_hold",
                   "TriggerEnabled": False, "HoldEnabled": True}
        ).for_pose("horns")
        self.assertFalse(rule.auto_rearm_enabled)
        self.assertEqual((rule.auto_rearm_delay_ms,
                          rule.auto_rearm_max_repeats), (800, 2))

    def test_parser_accepts_supported_optin(self):
        rule = self.gate.mapping.for_pose("horns")
        self.assertTrue(rule.auto_rearm_enabled)
        self.assertEqual((rule.auto_rearm_delay_ms,
                          rule.auto_rearm_max_repeats), (300, 2))

    def test_disabled_auto_rearm_never_repeats_hold(self):
        self.make_gate(enabled=False)
        self.first_right_hold()
        self.assertEqual(self.step("horns", 950).reason, "hold_safety_limit")
        # Still render valid continuous camera ticks after release:
        # OFF must not repeat even when more than delay+HoldStart elapsed.
        for ms in (1200, 1500, 1800, 2000):
            self.step("horns", ms)
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_hold_autorearm_never_press_before_release(self):
        self.first_right_hold()
        self.assertEqual(self.step("horns", 949).state, "holding")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 0)
        self.assertEqual(self.step("horns", 950).reason, "hold_safety_limit")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertFalse(self.cursor.right_held)

    def test_same_horns_stays_in_rearm_until_due(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.assertEqual(self.step("horns", 1249).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.step("horns", 1250).reason,
                         "mapped_auto_rearm_wait")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_repeat_obeys_second_hold_start(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.step("horns", 1250)
        self.assertEqual(self.step("horns", 1499).reason,
                         "mapped_action_dwell")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.step("horns", 1500).state, "holding")
        self.assertEqual(self.cursor.right_downs, 2)

    def test_repeat_count_is_additional_not_total(self):
        self.make_gate(repeats=1)
        self.first_right_hold()
        self.step("horns", 950)
        self.step("horns", 1250)
        self.step("horns", 1500)
        self.assertEqual(self.cursor.right_downs, 2)
        self.assertEqual(self.step("horns", 2000).reason, "hold_safety_limit")
        self.assertEqual(self.step("horns", 2001).reason,
                         "mapped_requires_new_neutral")
        self.step("horns", 4000)
        self.assertEqual(self.cursor.right_downs, 2)
        self.assertEqual(self.cursor.right_ups, 2)

    def test_new_neutral_resets_repeat_count(self):
        self.make_gate(repeats=1)
        self.first_right_hold()
        self.step("horns", 950)
        self.step("horns", 1250)
        self.step("horns", 1500)
        self.step("horns", 2000)
        self.step("index_only", 2010)
        self.step("index_only", 2160)
        self.assertTrue(self.gate.ready)
        self.assertEqual(self.step("horns", 2200).reason, "mapped_pose_dwell")
        self.assertEqual(self.step("horns", 2450).state, "holding")
        self.assertEqual(self.cursor.right_downs, 3)

    def test_right_hold_without_initial_neutral_cannot_repeat(self):
        self.step("horns", 100)
        self.step("horns", 600)
        self.step("horns", 1500)
        self.assertFalse(self.gate.pose_authorized)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_open_palm_during_auto_wait_cancels_repeat(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.step("open_palm", 1000)
        self.assertEqual(self.cursor.right_downs, 1)
        self.step("horns", 1320)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_missing_hand_during_auto_wait_cancels_repeat(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.step(None, 1000)
        self.step("horns", 1310)
        self.step("horns", 1500)
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertFalse(self.cursor.right_held)

    def test_changed_pose_during_wait_cancels_repeat(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.step("ily", 1050)
        self.step("horns", 1300)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_f12_cancels_rearm(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.cursor.f12 = True
        self.assertEqual(self.step("horns", 1100).reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.right_downs, 1)

    def test_while_button_held_no_rearm_even_after_delay(self):
        self.make_gate(max_hold_ms=5000, delay=300)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 450)
        # Keep every simulated camera frame gap <= MAX_FRAME_GAP_MS
        # (700ms), otherwise the real gate must release on tracking_gap.
        for ms in (800, 1200, 1600, 2000, 2400, 2800, 3100):
            self.assertEqual(self.step("horns", ms).state, "holding")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 0)

    def test_physical_mouse_takeover_blocks_future_repeat(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.cursor.physical_button = True
        self.assertEqual(self.step("horns", 1100).reason,
                         "mouse_button_held")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_trigger_only_click_can_repeat_twice(self):
        self.make_gate(action="right_click", trigger=True, hold=False,
                       delay=300, repeats=2)
        self.arm()
        self.step("horns", 200)
        self.assertEqual(self.step("horns", 225).reason,
                         "mapped_right_click")
        self.assertEqual(self.cursor.right_clicks, 1)
        self.assertEqual(self.step("horns", 524).reason,
                         "mapped_auto_rearm_wait")
        self.step("horns", 525)
        self.assertEqual(self.step("horns", 546).reason,
                         "mapped_right_click")
        self.step("horns", 846)
        self.assertEqual(self.step("horns", 867).reason,
                         "mapped_right_click")
        self.assertEqual(self.cursor.right_clicks, 3)
        self.assertEqual(self.step("horns", 1400).reason,
                         "mapped_requires_new_neutral")

    def test_left_click_repeat_keeps_quota(self):
        self.make_gate(action="left_click", trigger=True, hold=False,
                       repeats=1)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 225)
        self.step("horns", 525)
        self.step("horns", 546)
        self.assertEqual(self.cursor.left_clicks, 2)
        self.assertEqual(self.gate._button_budget.in_window, 2)

    def test_quota_exhaustion_never_retries_after_refill(self):
        self.make_gate(action="right_click", trigger=True, hold=False,
                       repeats=2)
        self.gate._button_budget.limit = 1
        self.arm()
        self.step("horns", 200)
        self.step("horns", 225)
        self.assertEqual(self.step("horns", 525).reason,
                         "mapped_action_rate_limit")
        self.assertFalse(self.gate.pose_authorized)
        self.step("horns", 5000)
        self.assertEqual(self.cursor.right_clicks, 1)

    def test_off_mode_always_requires_normal_rearm_for_click(self):
        self.make_gate(action="right_click", trigger=True, hold=False,
                       enabled=False)
        self.arm()
        self.step("horns", 200)
        self.step("horns", 225)
        # A previous synthetic 225->1200 gap (975ms) correctly
        # produced tracking_gap, which is a different safety rule.
        self.assertEqual(self.step("horns", 700).reason,
                         "mapped_requires_new_neutral")
        self.assertEqual(self.step("horns", 1200).reason,
                         "mapped_requires_new_neutral")
        self.assertEqual(self.cursor.right_clicks, 1)

    def test_left_hold_with_move_cursor_on_requires_explicit_auto_drag_optin(self):
        # G24.6b: user's explicit drag-like LEFT Hold mode is supported,
        # but legacy OFF is still never silently converted into repeats.
        row = {
            "Enabled": True, "ActionId": "left_hold",
            "TriggerEnabled": False, "HoldEnabled": True,
            "MoveCursor": True, "AutoRearmEnabled": True,
        }
        snapshot = parse_mapping_snapshot(
            legacy.encode(legacy.document(horns=row)))
        self.assertIsNotNone(snapshot)
        self.assertTrue(snapshot.for_pose("horns").auto_rearm_enabled)
        row["AutoRearmEnabled"] = False
        old = parse_mapping_snapshot(
            legacy.encode(legacy.document(horns=row)))
        self.assertIsNotNone(old)
        self.assertFalse(old.for_pose("horns").auto_rearm_enabled)
        row["AutoRearmEnabled"] = True
        row["ActionId"] = "right_hold"
        self.assertIsNone(parse_mapping_snapshot(
            legacy.encode(legacy.document(horns=row))))

    def test_tracking_gap_releases_held_button_and_cancels_repeat(self):
        self.first_right_hold()
        # 450->1200 = 750ms, exceeding the existing 700ms camera gap.
        self.assertEqual(self.step("horns", 1200).reason, "tracking_gap")
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)
        self.assertEqual(self.step("horns", 1250).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 1)

    def test_tracking_gap_during_auto_wait_cancels_repeat(self):
        self.first_right_hold()
        self.assertEqual(self.step("horns", 950).reason,
                         "hold_safety_limit")
        # The gate must not treat a missing 710ms of frames as a valid
        # uninterrupted Horns pose even though the Auto Rearm deadline
        # would have elapsed.
        self.assertEqual(self.step("horns", 1660).reason, "tracking_gap")
        self.assertEqual(self.step("horns", 1700).reason,
                         "mapped_requires_neutral")
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_parser_blocks_zero_delay_and_max_repeat(self):
        def bad(**kw):
            return parse_mapping_snapshot(legacy.encode(
                legacy.document(horns={
                    "Enabled": True, "ActionId": "right_hold",
                    "TriggerEnabled": False, "HoldEnabled": True,
                    "AutoRearmEnabled": True, **kw
                })))
        self.assertIsNone(bad(AutoRearmDelayMs=299))
        self.assertIsNone(bad(AutoRearmDelayMs=5001))
        self.assertIsNone(bad(AutoRearmMaxRepeats=0))
        self.assertIsNone(bad(AutoRearmMaxRepeats=6))
        self.assertIsNone(bad(AutoRearmEnabled="yes"))

    def test_parser_blocks_auto_on_non_mouse_actions(self):
        for action, props in [
            ("keyboard_slot_1", {"TriggerEnabled": True,
                                 "HoldEnabled": False}),
            ("forward", {"TriggerEnabled": True, "HoldEnabled": False}),
            ("middle_click", {"TriggerEnabled": True, "HoldEnabled": False}),
            ("drag", {"TriggerEnabled": False, "HoldEnabled": True,
                      "MoveCursor": True}),
            ("scroll_up", {"TriggerEnabled": True, "HoldEnabled": False}),
        ]:
            with self.subTest(action=action):
                data = legacy.document(horns={
                    "Enabled": True, "ActionId": action,
                    "AutoRearmEnabled": True, **props
                })
                self.assertIsNone(
                    parse_mapping_snapshot(legacy.encode(data)))

    def test_parser_blocks_trigger_plus_hold_autorearm(self):
        data = legacy.document(horns={
            "Enabled": True, "ActionId": "right_hold",
            "TriggerEnabled": True, "HoldEnabled": True,
            "AutoRearmEnabled": True,
        })
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(data)))

    def test_parser_blocks_disabling_pose_with_auto_on(self):
        data = legacy.document(horns={
            "Enabled": False, "ActionId": "right_hold",
            "TriggerEnabled": False, "HoldEnabled": True,
            "AutoRearmEnabled": True,
        })
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(data)))

    def test_stop_while_waiting_never_presses(self):
        self.first_right_hold()
        self.step("horns", 950)
        self.assertTrue(self.gate.stop())
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.right_downs, 1)


if __name__ == "__main__":
    unittest.main()
