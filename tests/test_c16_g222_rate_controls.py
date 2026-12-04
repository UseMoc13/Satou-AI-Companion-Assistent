"""C16-G22.2 — bounded configurable action rate regression (fake-only).

No camera, live mouse, keyboard, Mic, cloud, private files or OS input.
Existing legacy 30s direct Python entry remains source-compatible.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from test_c16_g221_bounded_foreground_navigation import FakeNavCursor
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from satou.control.gesture_three_modes_g14 import (
    MAX_ACTIONS, MAX_DRAGS, SCROLL_MAX_PER_SESSION,
)
from test_c16_g12_cvzone_finger_preview import hand


def argv14():
    return ["--capri-gesture-g20", "balanced", "100", "balanced",
            "100", "240", "0", "0", "1", "100", "100", "10", "1", "8"]


class G222RateControlsTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeNavCursor()
        self.gate = self.make_gate()

    def make_gate(self, action="left_click", *, seconds=10, clicks=12,
                  drags=4, scrolls=100, pose="shaka"):
        row = {
            "Enabled": True, "ActionId": action,
            "TriggerEnabled": True, "HoldEnabled": False,
            "TriggerMs": 20, "HoldStartMs": 20,
            "CooldownMs": 20, "MoveCursor": False,
        }
        if action == "drag":
            row.update(TriggerEnabled=False, HoldEnabled=True,
                       MoveCursor=True)
        return MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(
                action_rate_window_seconds=seconds,
                button_action_limit=clicks,
                drag_action_limit=drags,
                scroll_action_limit=scrolls),
            mapping=legacy.profile(**{pose: row}))

    def step(self, pose, t):
        if pose is None:
            points, pattern = None, UNKNOWN
        else:
            state = legacy.STATES[pose]
            points = hand()
            pattern = FingerPattern(state, "SYNTHETIC", sum(state))
        return self.gate.tick(
            points, pattern, t, control=self.owner, lease=self.lease)

    def arm(self):
        for ts in (0, 80, 160):
            self.step("open_palm", ts)
        self.assertTrue(self.gate.ready)

    def test_defaults_preserve_direct_cli_legacy_30sec_counts(self):
        tune = GestureTuning()
        self.assertEqual((tune.action_rate_window_seconds,
                          tune.button_action_limit,
                          tune.drag_action_limit,
                          tune.scroll_action_limit), (30, 12, 4, 100))
        old = parse_capri_args(argv14())
        self.assertEqual((old.action_rate_window_seconds,
                          old.button_action_limit,
                          old.drag_action_limit,
                          old.scroll_action_limit), (30, 12, 4, 100))

    def test_bounded_period_5_10_15_30_all_accepted(self):
        for seconds in (5, 10, 15, 30):
            with self.subTest(seconds=seconds):
                self.assertEqual(self.make_gate(seconds=seconds)
                                 ._button_budget.window_ms, seconds * 1000)

    def test_bounded_click_limits_6_12_20_30_all_accepted(self):
        for n in (6, 12, 20, 30):
            with self.subTest(n=n):
                self.assertEqual(self.make_gate(clicks=n)
                                 ._button_budget.limit, n)

    def test_drag_limits_2_4_6_all_accepted(self):
        for n in (2, 4, 6):
            with self.subTest(n=n):
                self.assertEqual(self.make_gate(drags=n)
                                 ._drag_budget.limit, n)

    def test_scroll_limits_50_100_150_all_accepted(self):
        for n in (50, 100, 150):
            with self.subTest(n=n):
                self.assertEqual(self.make_gate(scrolls=n)
                                 ._scroll_budget.limit, n)

    def test_invalid_limits_and_off_are_rejected(self):
        cases = (
            {"action_rate_window_seconds": 0},
            {"action_rate_window_seconds": 60},
            {"button_action_limit": 0},
            {"button_action_limit": 999},
            {"drag_action_limit": 0},
            {"drag_action_limit": 8},
            {"scroll_action_limit": 0},
            {"scroll_action_limit": 500},
            {"button_action_limit": True},
            {"scroll_action_limit": "100"},
        )
        for opts in cases:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                GestureTuning(**opts)

    def test_new_eighteen_field_cli_roundtrip(self):
        base = argv14()
        for vals in (("5", "30", "6", "150"),
                     ("10", "12", "4", "100"),
                     ("15", "20", "2", "50"),
                     ("30", "6", "4", "100")):
            with self.subTest(vals=vals):
                p = parse_capri_args(base + list(vals))
                self.assertIsNotNone(p)
                self.assertEqual((p.action_rate_window_seconds,
                                  p.button_action_limit,
                                  p.drag_action_limit,
                                  p.scroll_action_limit),
                                 tuple(int(x) for x in vals))

    def test_intermediate_cli_lengths_fail_closed(self):
        base = argv14()
        for vals in (("10", "12"), ("10", "12", "4")):
            self.assertIsNone(parse_capri_args(base + list(vals)))

    def test_cli_bogus_and_shell_style_values_rejected(self):
        base = argv14()
        for val in ("OFF", "0", "999", "30;calc", "-5", "True"):
            with self.subTest(val=val):
                self.assertIsNone(parse_capri_args(
                    base + [val, "12", "4", "100"]))

    def test_click_limit_exact_boundary_then_refills_after_5s(self):
        self.gate = self.make_gate(seconds=5, clicks=6)
        budget = self.gate._button_budget
        for ts in range(100, 106):
            self.assertTrue(budget.record(ts))
        self.assertFalse(budget.available(5100 - 1))
        self.assertTrue(budget.available(5100))

    def test_sustained_trigger_one_shot_never_becomes_false_rate_limit(self):
        self.gate = self.make_gate(seconds=5, clicks=6)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason, "mapped_left_click")
        for ts in range(226, 231):
            self.gate._button_budget.record(ts)
        self.assertEqual(self.gate._button_budget.in_window, 6)
        result = self.step("shaka", 280)
        self.assertEqual(result.reason, "mapped_requires_new_neutral")
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertEqual(self.gate.rate_status(280, "shaka"),
                         "CLICK DONE | OPEN PALM / CURSOR MOVE")

    def test_actual_quota_blocks_fresh_click_not_just_pose_detection(self):
        self.gate = self.make_gate(seconds=5, clicks=6)
        for ts in range(100, 106):
            self.gate._button_budget.record(ts)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason,
                         "mapped_action_rate_limit")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertFalse(self.gate.pose_authorized)
        self.assertIn("CLICK RATE 6/5s wait",
                      self.gate.rate_status(225, "shaka"))

    def test_nav_inherits_same_configurable_click_budget(self):
        self.gate = self.make_gate(action="backward", seconds=10, clicks=20)
        self.assertEqual(self.gate._button_budget.limit, 20)
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason,
                         "mapped_navigation_backward")
        self.assertIn("NAV DONE", self.gate.rate_status(225, "shaka"))

    def test_navigating_after_quota_refill_still_requires_open_palm(self):
        self.gate = self.make_gate(action="forward", seconds=5, clicks=6)
        for ts in range(100, 106):
            self.gate._button_budget.record(ts)
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        for ts in range(325, 5500, 500):
            self.step("shaka", ts)
        self.assertEqual(self.cursor.navs, [])
        self.assertFalse(self.gate.pose_authorized)

    def test_drag_has_independent_fixed_thirty_second_window(self):
        self.gate = self.make_gate(action="drag", drags=6, clicks=30)
        self.assertEqual((self.gate._drag_budget.limit,
                          self.gate._drag_budget.window_ms), (6, 30000))

    def test_scroll_has_independent_fixed_sixty_second_window(self):
        self.gate = self.make_gate(scrolls=150)
        self.assertEqual((self.gate._scroll_budget.limit,
                          self.gate._scroll_budget.window_ms), (150, 60000))

    def test_ready_status_uses_selected_numbers_no_false_wait(self):
        self.gate = self.make_gate(clicks=30, seconds=5)
        self.assertEqual(self.gate.rate_status(200, "shaka"),
                         "CLICK READY 0/30 (5s)")

    def test_rearm_diagnostic_is_not_rate_exhaustion(self):
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        result = self.step("shaka", 250)
        self.assertEqual(result.reason, "mapped_requires_new_neutral")
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertEqual(self.gate._button_budget.in_window, 1)
        self.assertIn("NOT a rate limit",
                      self.gate.action_hint(result.reason, 250))
        self.assertIn("OPEN PALM",
                      self.gate.action_hint("mapped_navigation_rearm", 250))

    def test_f12_stops_even_under_configured_quota(self):
        self.gate = self.make_gate(clicks=30, seconds=5)
        self.arm()
        self.step("shaka", 200)
        self.cursor.f12 = True
        self.assertEqual(self.step("shaka", 225).reason,
                         "emergency_f12")
        self.assertEqual(self.cursor.left_clicks, 0)


if __name__ == "__main__":
    unittest.main()
