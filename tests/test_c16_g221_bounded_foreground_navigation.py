"""C16-G22.1: synthetic-only scoped foreground Forward/Backward QA.

No live camera, OS input, keyboard, Mic, cloud or private data. Native
XBUTTON send/recovery tests inject a fake SendInput function, never Win32.
"""
from __future__ import annotations

import ctypes
from types import SimpleNamespace
import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mouse_dispatch_g211 import (
    BUTTON_ROUTES, NAVIGATION_ROUTES, guarded_dispatch, navigation_route,
)
from satou.control.gesture_navigation_policy_g221 import (
    navigation_xbutton, trusted_navigation_context,
)
from satou.control.gesture_tuning_g15 import GestureTuning
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor, _Input
from test_c16_g12_cvzone_finger_preview import hand
from test_c16_g14_three_gesture_desktop import TestCursor


class FakeNavCursor(TestCursor):
    def __init__(self):
        super().__init__()
        self.nav_allowed = True
        self.nav_success = True
        self.navs = []
        self.checks = 0

    def navigation_target_allowed(self):
        self.checks += 1
        return self.nav_allowed

    def navigate_backward(self):
        self.navs.append("backward")
        return self.nav_success

    def navigate_forward(self):
        self.navs.append("forward")
        return self.nav_success


class FakeSendInput:
    def __init__(self, *, accept_pair=True, pressed_key=None):
        self.accept_pair = accept_pair
        self.pressed_key = pressed_key
        self.calls = []

    def GetAsyncKeyState(self, key):
        return 0x8000 if key == self.pressed_key else 0

    def SendInput(self, count, events, size):
        if count == 2:
            seq = [(events[i].mi.dwFlags, events[i].mi.mouseData)
                   for i in range(2)]
        else:
            event = ctypes.cast(events, ctypes.POINTER(_Input))[0]
            seq = [(event.mi.dwFlags, event.mi.mouseData)]
        self.calls.append((count, seq))
        return count if (count == 1 or self.accept_pair) else 1


class G221NavigationTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeNavCursor()
        self.gate = self.make_gate()

    def make_gate(self, action="backward", pose="shaka", **overrides):
        rule = {
            "Enabled": True, "ActionId": action,
            "TriggerEnabled": True, "HoldEnabled": False,
            "TriggerMs": 20, "CooldownMs": 20, "MoveCursor": False,
        }
        rule.update(overrides)
        return MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(),
            mapping=legacy.profile(**{pose: rule}))

    def step(self, pose, now):
        states = dict(legacy.STATES)
        states.update({
            "thumb_index_middle": (True, True, True, False, False),
            "index_middle_ring": (False, True, True, True, False),
        })
        if pose is None:
            points, pattern = None, UNKNOWN
        else:
            pts = states[pose]
            points, pattern = hand(), FingerPattern(
                pts, "SYNTHETIC", sum(pts))
        return self.gate.tick(
            points, pattern, now, control=self.owner, lease=self.lease)

    def arm(self, base=0):
        for dt in (0, 80, 160):
            self.step("open_palm", base + dt)
        self.assertTrue(self.gate.ready)

    def test_fixed_navigation_action_ids_and_methods(self):
        self.assertEqual(NAVIGATION_ROUTES, {
            "backward": "navigate_backward", "forward": "navigate_forward"})

    def test_six_original_button_routes_unchanged(self):
        self.assertEqual(set(BUTTON_ROUTES), {
            "left_click", "right_click", "middle_click",
            "left_hold", "right_hold", "drag",
        })

    def test_both_trigger_only_navigation_routes_allowed(self):
        for action in ("forward", "backward"):
            self.assertEqual(navigation_route(
                action, trigger=True, hold=False, move_cursor=False),
                "navigate_" + action)

    def test_navigation_hold_always_denied(self):
        for action in ("forward", "backward"):
            self.assertIsNone(navigation_route(
                action, trigger=True, hold=True, move_cursor=False))

    def test_navigation_without_trigger_denied(self):
        self.assertIsNone(navigation_route(
            "forward", trigger=False, hold=False, move_cursor=False))

    def test_navigation_with_cursor_motion_denied(self):
        self.assertIsNone(navigation_route(
            "backward", trigger=True, hold=False, move_cursor=True))

    def test_nav_route_rejects_nonbool_flags_and_unknown_action(self):
        # True is an explicitly valid Trigger flag, not a malformed value.
        # The previous test incorrectly included True among invalid inputs.
        self.assertEqual(navigation_route(
            "forward", trigger=True, hold=False, move_cursor=False),
            "navigate_forward")
        for x in (1, 0, None, 1.0, "true", "__import__", "forward.exe"):
            if type(x) is str:
                self.assertIsNone(navigation_route(
                    x, trigger=True, hold=False, move_cursor=False))
            else:
                self.assertIsNone(navigation_route(
                    "forward", trigger=x, hold=False, move_cursor=False))

    def test_fixed_xbutton1_back_and_xbutton2_forward(self):
        self.assertEqual(navigation_xbutton("backward"), 1)
        self.assertEqual(navigation_xbutton("forward"), 2)

    def test_xbutton_policy_rejects_unlisted_or_malformed_action(self):
        for bad in ("shell.exe", "back", "forward ", 1, None, False):
            self.assertIsNone(navigation_xbutton(bad))

    def test_known_browser_foreground_and_hover_window_allowed(self):
        cases = [
            ("chrome.exe", "Chrome_WidgetWin_1"),
            ("msedge.exe", "Chrome_WidgetWin_1"),
            ("firefox.exe", "MozillaWindowClass"),
            ("explorer.exe", "CabinetWClass"),
            ("explorer.exe", "ExploreWClass"),
        ]
        for process, cls in cases:
            self.assertTrue(trusted_navigation_context(
                process, cls, 101, 101))

    def test_foreground_window_must_match_root_under_cursor(self):
        self.assertFalse(trusted_navigation_context(
            "firefox.exe", "MozillaWindowClass", 101, 102))
        self.assertFalse(trusted_navigation_context(
            "chrome.exe", "Chrome_WidgetWin_1", 101, 0))

    def test_process_and_class_mismatch_never_allowed(self):
        for process, cls in (
            ("chrome.exe", "MozillaWindowClass"),
            ("explorer.exe", "Progman"), ("explorer.exe", "WorkerW"),
            ("powershell.exe", "Chrome_WidgetWin_1"),
            ("notepad.exe", "Notepad"),
            ("chrome.exe evil", "Chrome_WidgetWin_1")):
            self.assertFalse(trusted_navigation_context(
                process, cls, 101, 101))

    def test_malformed_hwnd_and_types_fail_closed(self):
        for process, cls, hwnd, hover in (
            ("chrome.exe", "Chrome_WidgetWin_1", True, True),
            ("chrome.exe", "Chrome_WidgetWin_1", -1, -1),
            ("chrome.exe", "Chrome_WidgetWin_1", 0, 0),
            ("chrome.exe", "Chrome_WidgetWin_1", "101", "101"),
            (None, "Chrome_WidgetWin_1", 101, 101),
            ("chrome.exe", None, 101, 101)):
            self.assertFalse(trusted_navigation_context(
                process, cls, hwnd, hover))

    def test_parser_accepts_explicit_trigger_only_forward(self):
        snap = legacy.profile(shaka={
            "Enabled": True, "ActionId": "forward", "TriggerMs": 20})
        self.assertEqual(snap.for_pose("shaka").action, "forward")

    def test_parser_accepts_explicit_trigger_only_backward(self):
        snap = legacy.profile(shaka={
            "Enabled": True, "ActionId": "backward", "CooldownMs": 20})
        self.assertFalse(snap.for_pose("shaka").hold)

    def test_parser_rejects_enabled_navigation_hold(self):
        doc = legacy.document(shaka={
            "ActionId": "forward", "Enabled": True, "HoldEnabled": True})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_parser_rejects_navigation_with_cursor(self):
        doc = legacy.document(shaka={
            "ActionId": "backward", "Enabled": True, "MoveCursor": True})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_parser_rejects_no_trigger_navigation(self):
        doc = legacy.document(shaka={
            "ActionId": "forward", "Enabled": True,
            "TriggerEnabled": False, "HoldEnabled": True})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_disabled_legacy_navigation_draft_remains_editable(self):
        doc = legacy.document(shaka={
            "ActionId": "forward", "Enabled": False,
            "TriggerEnabled": False, "HoldEnabled": True})
        self.assertIsNotNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_protected_open_palm_cannot_be_navigation(self):
        doc = legacy.document(open_palm={
            "Enabled": True, "ActionId": "backward"})
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(doc)))

    def test_backward_fires_once_after_open_palm_dwell(self):
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 221).reason,
                         "mapped_navigation_backward")
        self.assertEqual(self.cursor.navs, ["backward"])
        self.assertEqual(self.gate.navs, 1)

    def test_forward_fires_once_after_open_palm_dwell(self):
        self.gate = self.make_gate(action="forward")
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 235).reason,
                         "mapped_navigation_forward")
        self.assertEqual(self.cursor.navs, ["forward"])

    def test_sustained_pose_never_repeats_navigation(self):
        self.arm()
        self.step("shaka", 200)
        for t in (235, 300, 350, 400, 500, 600):
            self.step("shaka", t)
        self.assertEqual(self.cursor.navs, ["backward"])
        self.assertEqual(self.gate._button_budget.in_window, 1)

    def test_second_navigation_requires_fresh_open_palm(self):
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        self.step("open_palm", 300)
        self.step("open_palm", 480)
        self.step("shaka", 520)
        result = self.step("shaka", 545)
        self.assertEqual(result.reason, "mapped_navigation_backward")
        self.assertEqual(self.cursor.navs, ["backward", "backward"])

    def test_unrecognized_window_blocks_without_navigation(self):
        self.cursor.nav_allowed = False
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason,
                         "mapped_navigation_target_unavailable")
        self.assertEqual(self.cursor.navs, [])
        self.assertFalse(self.gate.pose_authorized)
        self.assertFalse(self.gate.finished)

    def test_context_change_does_not_autonavigate_on_same_pose(self):
        self.cursor.nav_allowed = False
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        self.cursor.nav_allowed = True
        for t in (250, 300, 450, 600):
            self.step("shaka", t)
        self.assertEqual(self.cursor.navs, [])
        self.step("open_palm", 650)
        self.step("open_palm", 850)
        self.step("shaka", 900)
        self.step("shaka", 930)
        self.assertEqual(self.cursor.navs, ["backward"])

    def test_f12_stops_before_xbutton(self):
        self.arm()
        self.step("shaka", 200)
        self.cursor.f12 = True
        self.assertEqual(self.step("shaka", 225).reason, "emergency_f12")
        self.assertEqual(self.cursor.navs, [])

    def test_physical_mouse_takeover_stops_before_xbutton(self):
        self.arm()
        self.step("shaka", 200)
        self.cursor.physical_button = True
        self.assertEqual(self.step("shaka", 225).reason, "mouse_button_held")
        self.assertEqual(self.cursor.navs, [])

    def test_navigation_never_holds_or_moves_cursor(self):
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.ups, 0)
        self.assertIsNone(self.gate.hold_button)

    def test_unknown_native_method_backend_fails_closed(self):
        self.cursor.nav_success = False
        self.arm()
        self.step("shaka", 200)
        result = self.step("shaka", 225)
        self.assertEqual(result.reason, "gesture_input_failed")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.gate._button_budget.in_window, 0)

    def test_shared_button_rate_budget_blocks_navigation(self):
        for t in range(100, 112):
            self.assertTrue(self.gate._button_budget.record(t))
        self.arm()
        self.step("shaka", 200)
        self.assertEqual(self.step("shaka", 225).reason,
                         "mapped_action_rate_limit")
        self.assertEqual(self.gate.navs, 0)
        self.assertFalse(self.gate.pose_authorized)
        self.assertIn("NAV RATE", self.gate.rate_status(225, "shaka"))

    def test_rate_refill_without_rearm_never_autonavigates(self):
        for t in range(100, 112):
            self.gate._button_budget.record(t)
        self.arm()
        self.step("shaka", 200)
        self.step("shaka", 225)
        for t in range(525, 30600, 500):
            self.step("shaka", t)
        self.assertEqual(self.cursor.navs, [])
        self.assertFalse(self.gate.pose_authorized)

    def test_backward_nav_requires_only_one_native_dispatch(self):
        out = guarded_dispatch(
            self.cursor, "navigate_backward", lambda: None)
        self.assertIsNone(out)
        self.assertEqual(self.cursor.navs, ["backward"])

    def test_navigation_dispatch_safety_guard_stops_before_input(self):
        out = guarded_dispatch(
            self.cursor, "navigate_forward", lambda: "emergency_f12")
        self.assertEqual(out, "emergency_f12")
        self.assertEqual(self.cursor.navs, [])

    def test_mic_and_keyboard_remain_unavailable_in_mapping(self):
        for action in ("capri_mic_hold", "keyboard_slot_1"):
            self.assertIsNone(parse_mapping_snapshot(legacy.encode(
                legacy.document(shaka={
                    "Enabled": True, "ActionId": action}))))

    def test_both_three_finger_poses_can_trigger_nav_explicitly(self):
        for pose in ("thumb_index_middle", "index_middle_ring"):
            self.cursor = FakeNavCursor()
            self.gate = self.make_gate(pose=pose)
            self.arm()
            self.step(pose, 200)
            self.assertEqual(self.step(pose, 235).state, "triggered")
            self.assertEqual(self.cursor.navs, ["backward"])

    def test_native_adapter_without_win32_context_fails_closed(self):
        adapter = GestureWindowsCursor.__new__(GestureWindowsCursor)
        self.assertFalse(adapter.navigation_target_allowed())

    def test_native_fake_sendinput_xbutton_down_up_exactly_once(self):
        adapter = GestureWindowsCursor.__new__(GestureWindowsCursor)
        fake = FakeSendInput()
        adapter._api = fake
        adapter._held = adapter._held_right = False
        adapter.navigation_target_allowed = lambda: True
        self.assertTrue(adapter.navigate_forward())
        self.assertEqual(fake.calls, [
            (2, [(0x0080, 2), (0x0100, 2)])])

    def test_native_partial_delivery_only_retries_xbutton_up(self):
        adapter = GestureWindowsCursor.__new__(GestureWindowsCursor)
        fake = FakeSendInput(accept_pair=False)
        adapter._api = fake
        adapter._held = adapter._held_right = False
        adapter.navigation_target_allowed = lambda: True
        self.assertFalse(adapter.navigate_backward())
        self.assertEqual(fake.calls, [
            (2, [(0x0080, 1), (0x0100, 1)]),
            (1, [(0x0100, 1)])])

    def test_native_physical_xbutton_takeover_blocks_navigation(self):
        adapter = GestureWindowsCursor.__new__(GestureWindowsCursor)
        fake = FakeSendInput(pressed_key=0x05)
        adapter._api = fake
        adapter._held = adapter._held_right = False
        adapter.navigation_target_allowed = lambda: True
        self.assertFalse(adapter.navigate_forward())
        self.assertEqual(fake.calls, [])

    def test_native_context_denied_never_calls_sendinput(self):
        adapter = GestureWindowsCursor.__new__(GestureWindowsCursor)
        fake = FakeSendInput()
        adapter._api = fake
        adapter._held = adapter._held_right = False
        adapter.navigation_target_allowed = lambda: False
        self.assertFalse(adapter.navigate_backward())
        self.assertEqual(fake.calls, [])


if __name__ == "__main__":
    unittest.main()
