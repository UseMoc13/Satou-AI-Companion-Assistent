"""G24.1: no-camera local Capri action edge, mapping safety and fake gate.

No native Win32 input, clipboard, microphone, cloud, app/window operations.
"""
from dataclasses import replace
import unittest

from satou.control.gesture_capri_action_edge_g241 import (
    CapriLocalActionEdge, LOCAL_EVENT, MAX_ACTIONS,
    is_local_action_rule,
)
from satou.control.gesture_mapping_profile_g193 import PoseRule
from test_c16_g193_mapping_runtime_optin import document, encode, profile
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_live_gate_pulse_g233w import gate_pulse
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from satou.control.gesture_finger_states_g12 import FingerPattern
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g12_cvzone_finger_preview import hand


def local_rule(**changes):
    return replace(PoseRule(
        pose="shaka", action="capri_status_ping", enabled=True,
        trigger=True, hold=False, move_cursor=False, trigger_ms=300,
        hold_start_ms=400, max_hold_ms=3000, cooldown_ms=500,
        repeat_ms=350), **changes)


def arm(edge, at=0):
    edge.observe("open_palm", None, at, consented=True,
                 f12=False, buttons_held=False)
    edge.observe("open_palm", None, at + 150, consented=True,
                 f12=False, buttons_held=False)


def check(edge, pose, time, rule=None, **kwargs):
    opts = dict(consented=True, f12=False, buttons_held=False)
    opts.update(kwargs)
    return edge.observe(pose, local_rule() if rule is None else rule, time,
                        **opts)


class CapriLocalActionTests(unittest.TestCase):
    def test_rule_is_trigger_only(self):
        self.assertTrue(is_local_action_rule(local_rule()))

    def test_invalid_rule_actions_rejected(self):
        for rule in (None, "capri_status_ping",
                     local_rule(action="left_click"),
                     local_rule(enabled=False)):
            self.assertFalse(is_local_action_rule(rule))

    def test_mouse_move_never_authorized(self):
        self.assertFalse(is_local_action_rule(local_rule(move_cursor=True)))

    def test_hold_never_authorized(self):
        self.assertFalse(is_local_action_rule(local_rule(hold=True)))

    def test_trigger_must_be_explicit(self):
        self.assertFalse(is_local_action_rule(local_rule(trigger=False)))

    def test_protected_pose_cannot_be_an_action(self):
        self.assertFalse(is_local_action_rule(local_rule(pose="open_palm")))
        self.assertFalse(is_local_action_rule(local_rule(pose="neutral_none")))

    def test_requires_stable_open_palm(self):
        edge = CapriLocalActionEdge()
        check(edge, "open_palm", 0)
        self.assertIsNone(check(edge, "shaka", 200))
        self.assertIsNone(check(edge, "shaka", 600))
        self.assertEqual(edge.count, 0)

    def test_requires_full_trigger_dwell(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 200))
        self.assertIsNone(check(edge, "shaka", 499))
        self.assertEqual(check(edge, "shaka", 500), LOCAL_EVENT)

    def test_no_retrigger_while_held(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "shaka", 200)
        self.assertEqual(check(edge, "shaka", 500), LOCAL_EVENT)
        for at in (650, 1200, 1800):
            self.assertIsNone(check(edge, "shaka", at))
        self.assertEqual(edge.count, 1)

    def test_rearm_needed_between_local_actions(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "shaka", 200)
        check(edge, "shaka", 500)
        # Simulate ordinary live camera frames so a long gap cannot
        # silently preserve earlier authorization.
        check(edge, "shaka", 950)
        check(edge, "shaka", 1350)
        check(edge, "open_palm", 1700)
        check(edge, "open_palm", 1850)
        check(edge, "shaka", 1900)
        self.assertEqual(check(edge, "shaka", 2200), LOCAL_EVENT)
        self.assertEqual(edge.count, 2)

    def test_cooldown_applies_after_new_rearm(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "shaka", 200)
        self.assertEqual(check(edge, "shaka", 500), LOCAL_EVENT)
        check(edge, "open_palm", 600)
        check(edge, "open_palm", 750)
        check(edge, "shaka", 800)
        self.assertIsNone(check(edge, "shaka", 1100))
        self.assertEqual(check(edge, "shaka", 1700), LOCAL_EVENT)

    def test_f12_clears_authorization(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 200, f12=True))
        self.assertIsNone(check(edge, "shaka", 500))
        self.assertEqual(edge.count, 0)

    def test_physical_mouse_clears_authorization(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 200,
                                buttons_held=True))
        self.assertIsNone(check(edge, "shaka", 800))

    def test_unapproved_session_never_emits(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 200, consented=False))
        self.assertIsNone(check(edge, "shaka", 1000))

    def test_tracking_loss_clears_authorization(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "shaka", 200, tracking_ok=False)
        self.assertIsNone(check(edge, "shaka", 1000))

    def test_no_hand_clears_authorization(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "neutral_none", 200)
        self.assertIsNone(check(edge, "shaka", 1000))

    def test_nonmonotonic_time_fails_closed(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 150))
        self.assertIsNone(check(edge, "shaka", 999, consented=False))
        self.assertIsNone(check(edge, "shaka", 1000))
        self.assertEqual(edge.count, 0)

    def test_session_cap_is_enforced(self):
        edge = CapriLocalActionEdge()
        for i in range(MAX_ACTIONS + 1):
            base = i * 1700
            if i:
                # Heartbeat frames keep a simulated active camera session
                # under the strict 700ms no-tracking-gap policy.
                check(edge, "shaka", base - 700)
            arm(edge, base)
            self.assertIsNone(check(edge, "shaka", base + 200))
            event = check(edge, "shaka", base + 500)
            self.assertEqual(event, LOCAL_EVENT if i < MAX_ACTIONS else None)
        self.assertEqual(edge.count, MAX_ACTIONS)

    def test_python_snapshot_accepts_only_local_action_shape(self):
        parsed = profile(shaka={"ActionId": "capri_status_ping",
                                "Enabled": True, "TriggerEnabled": True,
                                "HoldEnabled": False, "MoveCursor": False})
        self.assertTrue(is_local_action_rule(parsed.for_pose("shaka")))
        for invalid in ({"MoveCursor": True}, {"HoldEnabled": True},
                        {"TriggerEnabled": False, "HoldEnabled": True}):
            opts = {"ActionId": "capri_status_ping", "Enabled": True}
            opts.update(invalid)
            self.assertIsNone(parse_mapping_snapshot(
                encode(document(shaka=opts))))

    def test_switch_through_other_pose_cannot_borrow_palm(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "peace", 200))
        self.assertIsNone(check(edge, "shaka", 250))
        self.assertIsNone(check(edge, "shaka", 650))
        self.assertEqual(edge.count, 0)

    def test_duplicate_frame_timestamp_revokes_palm_arm(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        self.assertIsNone(check(edge, "shaka", 150))
        self.assertIsNone(check(edge, "shaka", 600))
        self.assertEqual(edge.count, 0)

    def test_blank_and_foreign_pose_cannot_emit(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "peace", 200)
        self.assertIsNone(check(edge, "peace", 700))
        self.assertEqual(edge.count, 0)

    def test_direct_mapping_gate_never_injects_for_local_action(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = TestCursor()
        gate = MappedGestureGate(
            cursor.bounds(), cursor, speed="balanced",
            tuning=GestureTuning(), mapping=profile(
                shaka={"ActionId": "capri_status_ping", "Enabled": True,
                       "TriggerEnabled": True, "HoldEnabled": False,
                       "MoveCursor": False}))
        shape = hand()
        pattern = FingerPattern(
            (True, False, False, False, True), "SYNTHETIC", 2)
        for ts in (0, 200, 400, 650):
            decision = gate.tick(shape, pattern, ts,
                                 control=owner, lease=lease)
            self.assertEqual(decision.reason,
                             "mapped_capri_action_reserved")
        self.assertEqual(cursor.moves, [])
        self.assertEqual(cursor.left_clicks, 0)
        self.assertEqual(cursor.right_clicks, 0)
        self.assertEqual(cursor.scroll_directions, [])

    def test_camera_gap_cannot_reuse_previous_palm_authorization(self):
        edge = CapriLocalActionEdge()
        arm(edge, 0)
        self.assertIsNone(check(edge, "shaka", 1000))
        self.assertIsNone(check(edge, "shaka", 1300))
        self.assertEqual(edge.count, 0)

    def test_live_status_reports_real_local_pose_not_fake_no_hand(self):
        mapping = profile(shaka={
            "ActionId": "capri_status_ping", "Enabled": True,
            "TriggerEnabled": True, "HoldEnabled": False,
            "MoveCursor": False,
        })
        pulse = gate_pulse(
            "neutral_none", "no_hand_no_interaction", "paused", False,
            False, 0, mapping, observed_pose="shaka",
            local_suppressed=True)
        self.assertEqual(
            pulse,
            "[C16-G23W] pose=shaka mode=local gate=local ready=0 "
            "rearm=0 moves=0")

    def test_fixed_output_never_includes_camera_or_file_data(self):
        edge = CapriLocalActionEdge()
        arm(edge)
        check(edge, "shaka", 200)
        actual = check(edge, "shaka", 500)
        self.assertEqual(actual, "[C16-G24] action=capri_status_ping")
        self.assertNotIn("path", actual)
        self.assertNotIn("token", actual)


if __name__ == "__main__":
    unittest.main()
