"""G19.3c: pure/fake regression for recovering action quotas.

No real OS mouse, camera, mic, network, user files or cloud. The G14
legacy policy is intentionally unchanged by the new mapped-only budgets.
"""
from __future__ import annotations

import unittest

from satou.control.gesture_mapping_gate_g193 import (
    MappedGestureGate, BUTTON_WINDOW_MS, SCROLL_WINDOW_MS,
)
from satou.control.gesture_rate_budget_g193 import SlidingActionBudget
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, MAX_ACTIONS, MAX_SESSION_MS,
    SCROLL_MAX_PER_SESSION,
)
import test_c16_g193_mapping_runtime_optin as g193_fixture
from test_c16_g14_three_gesture_desktop import TestCursor


class G193cPureBudgetTests(unittest.TestCase):
    def test_fixed_limit_blocks_until_exact_window_boundary(self):
        b = SlidingActionBudget(limit=2, window_ms=30_000)
        self.assertTrue(b.record(100))
        self.assertTrue(b.record(1_000))
        self.assertFalse(b.available(29_999))
        self.assertEqual(b.retry_after_ms(29_999), 101)
        self.assertFalse(b.record(29_999))
        self.assertTrue(b.available(30_100))
        self.assertEqual(b.retry_after_ms(30_100), 0)
        self.assertTrue(b.record(30_100))

    def test_reject_negative_float_bool_or_rewinding_timestamp(self):
        b = SlidingActionBudget(limit=2, window_ms=30_000)
        self.assertTrue(b.record(1_000))
        self.assertFalse(b.record(999))
        self.assertFalse(b.available(True))
        self.assertFalse(b.record(1.0))
        self.assertFalse(b.available(-1))
        self.assertEqual(b.in_window, 1)

    def test_invalid_budget_configuration_is_rejected(self):
        for limit, window in ((0, 30_000), (True, 30_000),
                              (2, 0), (2, False), (1001, 30_000)):
            with self.subTest(limit=limit, window=window):
                with self.assertRaises(ValueError):
                    SlidingActionBudget(limit=limit, window_ms=window)

    def test_bounded_memory_even_after_long_running_stream(self):
        b = SlidingActionBudget(limit=4, window_ms=1_000)
        for ts in range(0, 500_000, 100):
            b.record(ts)
            self.assertLessEqual(b.in_window, 4)
        self.assertTrue(b.available(501_000))

    def test_retry_after_exact_and_recoverable_without_reset(self):
        b = SlidingActionBudget(limit=1, window_ms=60_000)
        self.assertTrue(b.record(300))
        self.assertEqual(b.retry_after_ms(59_999), 301)
        self.assertFalse(b.available(60_000))
        self.assertTrue(b.available(60_300))
        self.assertTrue(b.record(60_300))


class G193cMappedRuntimeQuotaTests(unittest.TestCase):
    def setUp(self):
        self.fixture = g193_fixture.G193FakeInputGateTests()
        self.fixture.setUp()
        self.gate = self.fixture.gate
        self.cursor = self.fixture.cursor

    def _step(self, pose, ms):
        return self.fixture.step(pose, ms)

    def _trigger(self, base_ms):
        # Keep the fake video stream continuous (<700ms between frames);
        # otherwise a tracking-gap safety reset would invalidate the test.
        if base_ms > 0:
            self._step("open_palm", base_ms - 500)
        self._step("open_palm", base_ms)
        self._step("open_palm", base_ms + 200)
        self._step("shaka", base_ms + 300)
        return self._step("shaka", base_ms + 650)

    def _fill_click_window(self):
        for i in range(MAX_ACTIONS):
            result = self._trigger(i * 1_700)
            self.assertEqual(result.reason, "mapped_left_click")
        self.assertEqual(self.cursor.left_clicks, MAX_ACTIONS)
        self.assertEqual(self.gate._button_budget.in_window, MAX_ACTIONS)

    def test_clicks_throttle_at_12_and_resume_without_restart(self):
        self._fill_click_window()
        capped = self._trigger(MAX_ACTIONS * 1_700)
        self.assertEqual(capped.reason, "mapped_action_rate_limit")
        self.assertEqual(self.cursor.left_clicks, MAX_ACTIONS)
        self.assertFalse(self.gate.finished)
        self.assertIn("CLICK RATE", self.gate.rate_status(21_050))
        result = self._trigger(30_600)
        self.assertEqual(result.reason, "mapped_left_click")
        self.assertEqual(self.cursor.left_clicks, MAX_ACTIONS + 1)
        self.assertFalse(self.gate.finished)

    def test_rate_refill_does_not_autoclick_while_action_pose_held(self):
        self._fill_click_window()
        self.assertEqual(
            self._trigger(MAX_ACTIONS * 1_700).reason,
            "mapped_action_rate_limit")
        self.assertFalse(self.gate.pose_authorized)
        # Stream remains continuous across expiry. Even once oldest
        # click leaves the 30s window, staying in Shaka never re-arms.
        last = None
        for ts in range(21_550, 32_051, 500):
            last = self._step("shaka", ts)
        self.assertEqual(last.reason, "mapped_requires_neutral")
        self.assertEqual(self.cursor.left_clicks, MAX_ACTIONS)
        self.assertTrue(self.gate._button_budget.available(32_050))
        self.assertFalse(self.gate.finished)

    def test_cursor_pose_remains_available_during_button_rate_limit(self):
        self._fill_click_window()
        self.assertEqual(
            self._trigger(MAX_ACTIONS * 1_700).reason,
            "mapped_action_rate_limit")
        state = self._step("cursor_only", 21_200)
        self.assertEqual(state.reason, "mapped_cursor_only")
        self.assertFalse(self.gate.finished)
        self.assertEqual(self.cursor.left_clicks, MAX_ACTIONS)

    def test_f12_stop_still_works_when_click_budget_exhausted(self):
        self._fill_click_window()
        self.assertEqual(
            self._trigger(MAX_ACTIONS * 1_700).reason,
            "mapped_action_rate_limit")
        self.cursor.f12 = True
        stopped = self._step("shaka", 21_150)
        self.assertEqual(stopped.reason, "emergency_f12")
        self.assertTrue(self.gate.finished)

    def test_directional_scroll_throttles_and_refills_without_pointer_moves(self):
        rule = self.gate.mapping.for_pose("fist")
        self.assertEqual(rule.action, "scroll_up")
        self.assertEqual(SCROLL_MAX_PER_SESSION, 100)
        for i in range(SCROLL_MAX_PER_SESSION):
            ts = 350 + i * 350
            if i % 8 == 0:
                # A 3-second MaxHold is tighter than the 15-second
                # global failsafe. Simulate fresh re-armed scroll bursts
                # BEFORE that per-pose cap, without changing native limits.
                self.gate.scroll_started_ms = ts
            self.assertEqual(
                self.gate._scroll_once(rule, (.5, .5), ts), "up")
        self.assertEqual(self.gate.scrolls, 100)
        self.assertEqual(self.gate._scroll_budget.in_window, 100)
        self.assertEqual(
            self.gate._scroll_once(rule, (.5, .5), 35_350),
            "mapped_scroll_rate_limit")
        self.assertEqual(self.gate.scrolls, 100)
        self.gate.scroll_started_ms = 60_600
        self.assertEqual(
            self.gate._scroll_once(rule, (.5, .5), 60_600), "up")
        self.assertEqual(self.gate.scrolls, 101)
        self.assertEqual(self.cursor.moves, [])

    def test_universal_scroll_uses_same_budget_hook_not_lifetime_counter(self):
        self.gate.scroll_anchor = (.5, .5)
        self.gate.scroll_started_ms = 0
        self.assertEqual(self.gate._scroll((.5, .45), 200), "up")
        self.assertEqual(self.gate._scroll_budget.in_window, 1)
        self.gate.scrolls = SCROLL_MAX_PER_SESSION
        # A previously accumulated 100 scrolls are NOT a permanent
        # lockout. Only the recent rolling budget matters.
        self.assertEqual(self.gate._scroll((.5, .44), 350), "up")
        self.assertEqual(self.gate._scroll_budget.in_window, 2)

    def test_legacy_g14_retains_original_session_scroll_limit(self):
        cursor = TestCursor()
        legacy = ThreeGestureGate(cursor.bounds(), cursor, speed="balanced")
        legacy.scrolls = SCROLL_MAX_PER_SESSION
        self.assertFalse(legacy._scroll_capacity_available(0))
        self.assertEqual(legacy._scroll_limit_reason(), "scroll_session_cap")

    def test_maximum_session_duration_still_terminates_mapped_gate(self):
        self._step("open_palm", 0)
        stopped = self._step("open_palm", MAX_SESSION_MS)
        self.assertTrue(self.gate.finished)
        self.assertEqual(stopped.reason, "session_limit")

    def test_denied_directional_scroll_is_not_charged_to_rate_budget(self):
        rule = self.gate.mapping.for_pose("fist")
        self.gate.scroll_started_ms = 0
        self.cursor.scroll_wheel = lambda direction: False
        self.assertEqual(self.gate._scroll_once(rule, (.5, .5), 350),
                         "scroll_injection_failed")
        self.assertEqual(self.gate.scrolls, 0)
        self.assertEqual(self.gate._scroll_budget.in_window, 0)


if __name__ == "__main__":
    unittest.main()
