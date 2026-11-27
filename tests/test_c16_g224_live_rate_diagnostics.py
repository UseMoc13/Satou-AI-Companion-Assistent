"""C16-G22.4: real-denial-vs-neutral + configurable rolling-window QA.

Fake-only: no camera, native mouse, process start, keyboard, Mic,
cloud, private files, screen coordinates or network connections.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from test_c16_g222_rate_controls import G222RateControlsTests, argv14
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from satou.control.gesture_three_modes_g14 import (
    BUTTON_WINDOW_MS, SCROLL_WINDOW_MS, MAX_DRAGS, SCROLL_MAX_PER_SESSION,
)


class G224RateDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.fixture = G222RateControlsTests()
        self.fixture.setUp()
        self.cursor = self.fixture.cursor
        self.gate = self.fixture.gate

    def tuned(self, *, clicks=12, period=10, drags=4,
              drag_period=30, scrolls=100, scroll_period=60,
              action="left_click", pose="shaka"):
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(
                action_rate_window_seconds=period,
                button_action_limit=clicks,
                drag_action_limit=drags,
                drag_rate_window_seconds=drag_period,
                scroll_action_limit=scrolls,
                scroll_rate_window_seconds=scroll_period),
            mapping=legacy.profile(**{pose: {
                "Enabled": True, "ActionId": action,
                "TriggerEnabled": True, "HoldEnabled": False,
                "TriggerMs": 20, "CooldownMs": 20,
                "MoveCursor": False
            }}))
        return self.gate

    def test_default_legacy_windows_are_unchanged(self):
        tune = GestureTuning()
        self.assertEqual(tune.drag_rate_window_seconds, 30)
        self.assertEqual(tune.scroll_rate_window_seconds, 60)
        self.assertEqual(parse_capri_args(argv14()).drag_rate_window_seconds, 30)
        self.assertEqual(parse_capri_args(argv14()).scroll_rate_window_seconds, 60)

    def test_all_drag_windows_are_allowed(self):
        for seconds in (10, 20, 30):
            with self.subTest(seconds=seconds):
                gate = self.tuned(drag_period=seconds)
                self.assertEqual(gate._drag_budget.window_ms, seconds * 1000)

    def test_all_scroll_windows_are_allowed(self):
        for seconds in (15, 30, 60):
            with self.subTest(seconds=seconds):
                gate = self.tuned(scroll_period=seconds)
                self.assertEqual(gate._scroll_budget.window_ms, seconds * 1000)

    def test_window_limits_refuse_unlimited_or_unknown_values(self):
        for key in ("drag_rate_window_seconds", "scroll_rate_window_seconds"):
            for bad in (0, -1, 5, 999, True, "30", None):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    GestureTuning(**{key: bad})

    def test_new_twentyone_field_cli_roundtrip(self):
        args19 = argv14() + ["5", "30", "6", "100", "index_only"]
        for drag_window, scroll_window in (("10", "15"), ("20", "30"),
                                           ("30", "60")):
            with self.subTest(drag=drag_window, scroll=scroll_window):
                tune = parse_capri_args(args19 + [
                    drag_window, scroll_window])
                self.assertIsNotNone(tune)
                self.assertEqual(tune.drag_rate_window_seconds,
                                 int(drag_window))
                self.assertEqual(tune.scroll_rate_window_seconds,
                                 int(scroll_window))
                self.assertEqual(tune.neutral_rearm_pose, "index_only")
                self.assertEqual(tune.button_action_limit, 30)

    def test_new_cli_intermediate_or_extra_length_fails_closed(self):
        args19 = argv14() + ["5", "30", "6", "100", "index_only"]
        self.assertIsNone(parse_capri_args(args19 + ["10"]))
        self.assertIsNone(parse_capri_args(args19 + ["10", "15", "X"]))

    def test_new_cli_invalid_period_never_accepted(self):
        args19 = argv14() + ["5", "30", "6", "100", "index_only"]
        for bad in ("OFF", "-1", "999", "20;calc", "True"):
            self.assertIsNone(parse_capri_args(args19 + [bad, "15"]))
            self.assertIsNone(parse_capri_args(args19 + ["10", bad]))

    def test_old_nineteen_field_cli_preserves_windows(self):
        args19 = argv14() + ["10", "12", "4", "100", "index_only"]
        tune = parse_capri_args(args19)
        self.assertEqual((tune.drag_rate_window_seconds,
                          tune.scroll_rate_window_seconds), (30, 60))
        self.assertEqual(tune.neutral_rearm_pose, "index_only")

    def test_active_profile_shows_actual_selected_values(self):
        gate = self.tuned(clicks=30, period=5, drags=6,
                          drag_period=10, scrolls=150, scroll_period=15)
        self.assertEqual(gate.active_rate_profile(),
                         "CLICK/NAV 30/5s | DRAG 6/10s | "
                         "SCROLL 150/15s | NEUTRAL cursor_move")

    def test_active_rate_summary_counts_exact_budgets(self):
        gate = self.tuned(clicks=6, period=5, drags=2,
                          drag_period=10, scrolls=50, scroll_period=15)
        self.assertTrue(gate._button_budget.record(100))
        self.assertTrue(gate._drag_budget.record(100))
        self.assertTrue(gate._scroll_budget.record(100))
        self.assertEqual(gate.live_rate_summary(200),
                         "ACTIVE QUOTA C 1/6@5s D 1/2@10s S 1/50@15s")

    def test_live_actual_click_denial_says_blocked(self):
        gate = self.tuned(clicks=6, period=5)
        for t in range(100, 106):
            self.assertTrue(gate._button_budget.record(t))
        status = gate.live_rate_status(200, "shaka",
                                      "mapped_action_rate_limit")
        self.assertIn("BLOCKED CLICK/NAV 6/6", status)
        self.assertIn("wait 5s", status)

    def test_live_full_quota_before_an_action_is_not_false_denial(self):
        gate = self.tuned(clicks=6, period=5)
        for t in range(100, 106):
            gate._button_budget.record(t)
        status = gate.live_rate_status(200, "shaka", "mapped_scroll_idle")
        self.assertIn("CLICK QUOTA FULL", status)
        self.assertNotIn("BLOCKED", status)
        self.assertIn("refill 5s", status)

    def test_live_neutral_warning_not_rate_limit(self):
        gate = self.tuned()
        text = gate.live_rate_status(200, "shaka", "mapped_requires_neutral")
        self.assertEqual(text, "REARM NEEDED (NOT RATE)")
        self.assertNotIn("BLOCKED", text)

    def test_live_new_neutral_after_fired_action_is_not_rate_limit(self):
        gate = self.tuned()
        self.assertEqual(gate.live_rate_status(
            200, "shaka", "mapped_requires_new_neutral"),
            "REARM NEEDED (NOT RATE)")

    def test_live_dwell_is_not_automatically_denied(self):
        gate = self.tuned()
        self.assertEqual(gate.live_rate_status(
            200, "shaka", "mapped_action_dwell"),
            "WAIT: POSE / STABILITY (NOT RATE)")

    def test_live_cooldown_calculates_wait_and_does_not_say_rate(self):
        gate = self.tuned()
        gate.last_action_ts = 100
        status = gate.live_rate_status(200, "shaka", "mapped_cooldown")
        self.assertIn("COOLDOWN wait", status)
        self.assertIn("(NOT RATE)", status)
        self.assertNotIn("BLOCKED", status)

    def test_live_unrecognized_nav_target_is_not_rate(self):
        gate = self.tuned(action="backward")
        self.assertEqual(gate.live_rate_status(
            200, "shaka", "mapped_navigation_target_unavailable"),
            "NAV TARGET unavailable (NOT RATE)")

    def test_live_true_drag_denial_has_chosen_window(self):
        gate = self.tuned(drags=2, drag_period=10)
        for t in (100, 101):
            gate._drag_budget.record(t)
        status = gate.live_rate_status(200, "shaka",
                                      "mapped_drag_rate_limit")
        self.assertIn("BLOCKED DRAG 2/2 wait 10s", status)

    def test_live_true_scroll_denial_has_chosen_window(self):
        gate = self.tuned(scrolls=50, scroll_period=15)
        for t in range(100, 150):
            gate._scroll_budget.record(t)
        status = gate.live_rate_status(200, "shaka",
                                      "mapped_scroll_rate_limit")
        self.assertIn("BLOCKED SCROLL 50/50 wait 15s", status)

    def test_mapped_universal_scroll_idle_does_not_block_when_full(self):
        gate = self.tuned(scrolls=50, scroll_period=15,
                          action="scroll_universal", pose="fist")
        gate.scroll_anchor = (0.5, 0.5)
        gate.scroll_started_ms = 100
        gate.pose_authorized = True
        for t in range(100, 150):
            gate._scroll_budget.record(t)
        rule = gate.mapping.for_pose("fist")
        self.assertIsNone(gate._scroll_once(rule, (0.5, 0.5), 200))
        self.assertTrue(gate.pose_authorized)
        self.assertEqual(gate.scrolls, 0)

    def test_mapped_universal_scroll_genuinely_denied_at_displacement(self):
        gate = self.tuned(scrolls=50, scroll_period=15,
                          action="scroll_universal", pose="fist")
        gate.scroll_anchor = (0.5, 0.5)
        gate.scroll_started_ms = 100
        gate.pose_authorized = True
        for t in range(100, 150):
            gate._scroll_budget.record(t)
        rule = gate.mapping.for_pose("fist")
        out = gate._scroll_once(rule, (0.5, 0.45), 200)
        self.assertEqual(out, "mapped_scroll_rate_limit")
        self.assertFalse(gate.pose_authorized)
        self.assertEqual(gate.scrolls, 0)

    def test_directional_scroll_repeat_wait_not_quota_denial(self):
        gate = self.tuned(scrolls=50, scroll_period=15,
                          action="scroll_up", pose="fist")
        gate.scroll_started_ms = 100
        gate.scroll_last_ms = 180
        gate.pose_authorized = True
        for t in range(100, 150):
            gate._scroll_budget.record(t)
        rule = gate.mapping.for_pose("fist")
        self.assertIsNone(gate._scroll_once(rule, (0.5, 0.5), 200))
        self.assertTrue(gate.pose_authorized)
        self.assertEqual(gate.scrolls, 0)
        self.assertEqual(gate._scroll_once(rule, (0.5, 0.5), 600),
                         "mapped_scroll_rate_limit")

    def test_empty_legacy_rate_status_contract_unchanged(self):
        gate = self.tuned()
        self.assertEqual(gate.rate_status(200, "shaka"),
                         "CLICK READY 0/12 (10s)")
        self.assertEqual(gate.rate_status(200),
                         "CLICK/SCROLL READY")

    def test_disabled_pose_not_injected_by_rate_diagnostics(self):
        gate = self.tuned()
        gate.live_rate_status(200, "open_palm", "open_palm_cursor_frozen")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(gate._button_budget.in_window, 0)

    def test_strict_f12_lease_and_safety_not_mutated_by_readonly_summary(self):
        gate = self.tuned()
        self.cursor.f12 = True
        gate.live_rate_summary(200)
        gate.live_rate_status(200, "shaka", "mapped_action_rate_limit")
        self.assertTrue(self.cursor.f12)
        self.assertFalse(gate.finished)
        # read-only diagnostics cannot start or halt the session
        self.assertEqual(gate.navs, 0)


if __name__ == "__main__":
    unittest.main()
