"""G21.1 synthetic allowlisted dispatcher and original G19 action gate QA.

No native mouse, camera, keyboard, microphone, screen, user files or cloud.
"""
from __future__ import annotations

import unittest

from satou.control.gesture_mouse_dispatch_g211 import (
    BUTTON_ROUTES, SCROLL_ROUTES, button_route, scroll_route, guarded_dispatch,
)
import test_c16_g193_mapping_runtime_optin as g193_fixtures


class FakeInput:
    def __init__(self, result=True, fails=False):
        self.calls = []
        self.result = result
        self.fails = fails

    def click_left(self):
        self.calls.append("click_left")
        if self.fails:
            raise OSError("synthetic")
        return self.result

    def click_middle(self):
        self.calls.append("click_middle")
        return self.result


class G211DispatcherTests(unittest.TestCase):
    def test_six_routes_are_fixed_and_no_keyboard_or_shell(self):
        self.assertEqual(set(BUTTON_ROUTES), {
            "left_click", "right_click", "middle_click",
            "left_hold", "right_hold", "drag",
        })
        # G21.2 authorizes only bounded LEFT drag using existing
        # press_left/release_left; the fixed table still excludes other
        # OS capabilities.
        self.assertEqual(
            button_route("drag", trigger=False, hold=True).press_method,
            "press_left")
        self.assertNotIn("forward", BUTTON_ROUTES)
        self.assertNotIn("keyboard_slot_1", BUTTON_ROUTES)

    def test_all_button_methods_are_explicit_and_bounded(self):
        for action, method in (
                ("left_click", "click_left"),
                ("right_click", "click_right"),
                ("middle_click", "click_middle"),
                ("left_hold", "click_left"),
                ("right_hold", "click_right")):
            with self.subTest(action=action):
                route = button_route(action, trigger=True, hold=False)
                self.assertIsNotNone(route)
                self.assertEqual(route.click_method, method)

    def test_left_right_trigger_hold_preserve_legacy_mapping(self):
        for action, method in (
                ("left_click", "press_left"),
                ("right_click", "press_right"),
                ("left_hold", "press_left"),
                ("right_hold", "press_right")):
            route = button_route(action, trigger=True, hold=True)
            self.assertEqual(route.press_method, method)
            self.assertIsNotNone(route.release_method)

    def test_middle_wheel_click_is_single_tap_only(self):
        self.assertIsNone(button_route("middle_click", trigger=False, hold=True))
        self.assertIsNone(button_route("middle_click", trigger=True, hold=True))
        self.assertIsNotNone(button_route(
            "middle_click", trigger=True, hold=False))

    def test_unknown_action_malformed_flags_and_empty_modes_fail_closed(self):
        for action, trigger, hold in (
                ("__import__", True, False),
                ("click_left", True, False),
                ("drag", True, True),
                ("forward", True, False),
                ("drag", True, False),
                ("drag", True, True),
                ("drag", False, False),
                ("left_click", 1, False),
                ("right_click", True, 1),
                ("left_click", False, False)):
            with self.subTest(action=action, trigger=trigger, hold=hold):
                self.assertIsNone(button_route(
                    action, trigger=trigger, hold=hold))

    def test_scroll_routes_never_request_cursor_motion(self):
        self.assertEqual(SCROLL_ROUTES, {
            "scroll_universal", "scroll_up", "scroll_down"})
        for action in SCROLL_ROUTES:
            self.assertEqual(scroll_route(action, move_cursor=False), action)
            self.assertIsNone(scroll_route(action, move_cursor=True))
        self.assertIsNone(scroll_route("scroll_left", move_cursor=False))
        self.assertIsNone(scroll_route("scroll_up", move_cursor=0))

    def test_guard_denial_blocks_input_without_calls(self):
        fake = FakeInput()
        self.assertEqual(guarded_dispatch(
            fake, "click_left", lambda: "emergency_f12"), "emergency_f12")
        self.assertEqual(guarded_dispatch(
            fake, "click_left", lambda: "manual_pointer_takeover"),
            "manual_pointer_takeover")
        self.assertEqual(fake.calls, [])

    def test_no_safety_guard_or_unlisted_method_is_ever_executed(self):
        fake = FakeInput()
        self.assertEqual(guarded_dispatch(
            fake, "__class__", lambda: None), "invalid_mapping_action")
        self.assertEqual(guarded_dispatch(
            fake, "click_left", None), "gesture_input_failed")
        self.assertEqual(fake.calls, [])

    def test_allowed_dispatch_calls_exactly_once(self):
        fake = FakeInput()
        self.assertIsNone(guarded_dispatch(fake, "click_middle", lambda: None))
        self.assertEqual(fake.calls, ["click_middle"])

    def test_failed_or_throwing_backend_never_retries_click(self):
        fake = FakeInput(result=False)
        self.assertEqual(guarded_dispatch(
            fake, "click_left", lambda: None), "gesture_input_failed")
        self.assertEqual(fake.calls, ["click_left"])
        fake = FakeInput(fails=True)
        self.assertEqual(guarded_dispatch(
            fake, "click_left", lambda: None), "gesture_input_failed")
        self.assertEqual(fake.calls, ["click_left"])

    def test_integrated_g193_click_is_once_per_neutral_rearm(self):
        fixture = g193_fixtures.G193FakeInputGateTests()
        fixture.setUp()
        fixture.arm()
        for timestamp in (300, 450, 600, 850, 1050, 1300):
            fixture.step("shaka", timestamp)
        self.assertEqual(fixture.cursor.left_clicks, 1)
        for timestamp in (1550, 1700, 1850):
            fixture.step("open_palm", timestamp)
        for timestamp in (2000, 2150, 2400, 2600, 2850):
            fixture.step("shaka", timestamp)
        self.assertEqual(fixture.cursor.left_clicks, 2)

    def test_integrated_mapped_right_hold_releases_when_hand_lost(self):
        fixture = g193_fixtures.G193FakeInputGateTests()
        fixture.setUp()
        fixture.arm()
        for timestamp in (300, 500, 750, 950):
            fixture.step("peace", timestamp)
        self.assertEqual(fixture.gate.hold_button, "RIGHT")
        result = fixture.step(None, 1000)
        self.assertEqual(result.state, "paused")
        self.assertIsNone(fixture.gate.hold_button)
        self.assertTrue(fixture.gate.stop())

    def test_integrated_scroll_keeps_cursor_fixed(self):
        fixture = g193_fixtures.G193FakeInputGateTests()
        fixture.setUp()
        fixture.arm()
        before = fixture.cursor.position()
        for timestamp in (300, 500, 750, 1000):
            fixture.step("fist", timestamp)
        self.assertEqual(fixture.cursor.position(), before)
        self.assertGreaterEqual(fixture.gate.scrolls, 1)

if __name__ == "__main__":
    unittest.main()
