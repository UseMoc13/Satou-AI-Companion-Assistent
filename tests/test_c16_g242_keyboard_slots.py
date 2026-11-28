"""G24.2: offline-only five keyboard slot profiles, gate and Win32 packets.

Synthetic cursors & APIs only: no real keyboard, mouse, camera or app data.
"""
from __future__ import annotations

import ctypes
from dataclasses import replace
import unittest

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_keyboard_slots_g242 import (
    DEFAULT_SLOTS, KEYBOARD_ACTIONS, PRESETS, PROTECTED_VKS,
    MIN_ACTION_COOLDOWN_MS, keyboard_slot_index, keyboard_rule_allowed,
    shortcut_keys, valid_slots,
)
from satou.control.gesture_keyboard_sendinput_g242 import (
    _InputUnion, _KeybdInput, _WinInput, INPUT_KEYBOARD, KEYEVENTF_KEYUP,
    make_packet, send_keyboard_shortcut,
)
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import (
    MappingSnapshot, parse_mapping_snapshot,
)
from satou.control.gesture_tuning_g15 import GestureTuning
from satou.control.gesture_windows_input_g14 import _Input
from test_c16_g12_cvzone_finger_preview import hand
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g193_mapping_runtime_optin import document, encode, STATES


def slot_document(slot=1, preset="ctrl_c", pose="shaka"):
    doc = document(**{
        pose: {
            "ActionId": f"keyboard_slot_{slot}", "Enabled": True,
            "TriggerEnabled": True, "HoldEnabled": False,
            "MoveCursor": False,
        }
    })
    values = list(DEFAULT_SLOTS)
    values[slot - 1] = preset
    doc["KeyboardSlots"] = values
    return doc


def slot_profile(slot=1, preset="ctrl_c", pose="shaka"):
    result = parse_mapping_snapshot(encode(slot_document(slot, preset, pose)))
    if result is None:
        raise AssertionError("synthetic configured keyboard slot rejected")
    return result


class FakeKeyboardApi:
    def __init__(self, result="success", key_held=()):
        self.result = result
        self.held = set(key_held)
        self.calls = []
        self.events = []

    def GetAsyncKeyState(self, vk):
        return 0x8000 if vk in self.held else 0

    def SendInput(self, n, packet, size):
        assert size == ctypes.sizeof(_WinInput)
        data = ctypes.cast(packet, ctypes.POINTER(_WinInput))
        actions = tuple((data[i].type, data[i].data.ki.wVk,
                         data[i].data.ki.dwFlags) for i in range(n))
        self.calls.append(n)
        self.events.append(actions)
        if self.result == "partial" and len(self.calls) == 1:
            return 1
        if self.result == "refuse" and len(self.calls) == 1:
            return 0
        return n


class FakeKeyboardCursor(TestCursor):
    def __init__(self, api=None):
        super().__init__()
        self._api = api if api is not None else FakeKeyboardApi()
        self._held = False
        self._held_right = False
        self.foreground = 123
        self.keyboard_actions = []
        self.accept_keyboard = True

    def foreground_identity(self):
        return self.foreground

    def send_keyboard_shortcut(self, preset):
        self.keyboard_actions.append(preset)
        return self.accept_keyboard


def frame(gate, owner, lease, pose_name, ts):
    shape = hand()
    state = STATES[pose_name]
    pattern = FingerPattern(state, "SYNTHETIC", sum(state))
    return gate.tick(shape, pattern, ts, control=owner, lease=lease)


def make_gate(slot=1, preset="ctrl_c"):
    owner = ExclusiveControl()
    owner.request(ControlMode.GESTURE)
    lease = owner.acknowledge_started(ControlMode.GESTURE)
    cursor = FakeKeyboardCursor()
    gate = MappedGestureGate(
        cursor.bounds(), cursor, speed="balanced",
        tuning=GestureTuning(), mapping=slot_profile(slot, preset))
    return gate, cursor, owner, lease


class KeyboardSlotsTests(unittest.TestCase):
    def test_five_slot_names_exact(self):
        self.assertEqual(KEYBOARD_ACTIONS, {
            "keyboard_slot_1", "keyboard_slot_2", "keyboard_slot_3",
            "keyboard_slot_4", "keyboard_slot_5"
        })

    def test_fixed_slot_index(self):
        for i in range(1, 6):
            self.assertEqual(keyboard_slot_index(f"keyboard_slot_{i}"), i - 1)
        self.assertIsNone(keyboard_slot_index("keyboard_slot_6"))
        self.assertIsNone(keyboard_slot_index("capri_status_ping"))
        self.assertIsNone(keyboard_slot_index(True))

    def test_default_five_slots_inert(self):
        self.assertEqual(DEFAULT_SLOTS, ("none",) * 5)
        self.assertTrue(valid_slots(DEFAULT_SLOTS))

    def test_invalid_slot_lengths_and_types_block(self):
        for value in (None, ["none"] * 4, ["none"] * 6,
                      {"none": 5}, [0] * 5, ["none"] * 4 + [True]):
            self.assertFalse(valid_slots(value))

    def test_unknown_preset_rejected(self):
        self.assertIsNone(shortcut_keys("cmd.exe"))
        self.assertIsNone(shortcut_keys("F12"))
        self.assertIsNone(shortcut_keys("Win+R"))
        self.assertIsNone(shortcut_keys(None))

    def test_slot_without_preset_blocks_session_snapshot(self):
        doc = slot_document()
        doc["KeyboardSlots"][0] = "none"
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_legacy_mapping_no_keyboard_slots_remains_accepted(self):
        doc = document()
        mapping = parse_mapping_snapshot(encode(doc))
        self.assertIsNotNone(mapping)
        self.assertEqual(mapping.keyboard_slots, DEFAULT_SLOTS)

    def test_explicit_five_preset_slots_snapshot(self):
        doc = document()
        doc["KeyboardSlots"] = [
            "ctrl_c", "ctrl_v", "ctrl_z", "ctrl_s", "enter"]
        mapping = parse_mapping_snapshot(encode(doc))
        self.assertEqual(mapping.keyboard_slots, tuple(doc["KeyboardSlots"]))
        self.assertIsInstance(mapping, MappingSnapshot)

    def test_reject_extra_keyboard_slot_fields(self):
        doc = slot_document()
        doc["KeyboardMacro"] = "command"
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_reject_invalid_preset_in_snapshot(self):
        doc = slot_document()
        doc["KeyboardSlots"][2] = "alt_f4"
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_reject_keyboard_slot_hold(self):
        doc = slot_document()
        for item in doc["Poses"]:
            if item["PoseId"] == "shaka":
                item["HoldEnabled"] = True
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_reject_keyboard_slot_move_cursor(self):
        doc = slot_document()
        for item in doc["Poses"]:
            if item["PoseId"] == "shaka":
                item["MoveCursor"] = True
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_reject_keyboard_slot_without_trigger(self):
        doc = slot_document()
        for item in doc["Poses"]:
            if item["PoseId"] == "shaka":
                item["TriggerEnabled"] = False
                item["HoldEnabled"] = True
        self.assertIsNone(parse_mapping_snapshot(encode(doc)))

    def test_disabled_empty_keyboard_draft_allowed(self):
        doc = slot_document()
        for item in doc["Poses"]:
            if item["PoseId"] == "shaka":
                item["Enabled"] = False
        doc["KeyboardSlots"][0] = "none"
        self.assertIsNotNone(parse_mapping_snapshot(encode(doc)))

    def test_all_five_actions_validate_when_individually_mapped(self):
        for i in range(1, 6):
            with self.subTest(slot=i):
                mapping = slot_profile(i, "ctrl_z")
                rule = mapping.for_pose("shaka")
                self.assertTrue(keyboard_rule_allowed(
                    rule, mapping.keyboard_slots))

    def test_slots_frozen_for_session(self):
        mapping = slot_profile()
        with self.assertRaises(TypeError):
            mapping.keyboard_slots[0] = "ctrl_v"

    def test_fixed_chords_never_contain_system_modifiers(self):
        for name, chord in PRESETS.items():
            if name == "none":
                self.assertEqual(chord, ())
                continue
            self.assertTrue(1 <= len(chord) <= 3)
            self.assertNotIn(0x7B, chord)  # F12
            self.assertNotIn(0x12, chord)  # Alt
            self.assertNotIn(0x5B, chord)  # Win L
            self.assertNotIn(0x5C, chord)  # Win R
            self.assertNotIn(0x79, chord)  # F10

    def test_ctrl_shift_t_packet_down_reverse_up(self):
        pkt = make_packet("ctrl_shift_t")
        self.assertEqual(len(pkt), 6)
        self.assertEqual([x.type for x in pkt], [INPUT_KEYBOARD] * 6)
        self.assertEqual(
            [x.data.ki.wVk for x in pkt],
            [0x11, 0x10, 0x54, 0x54, 0x10, 0x11])
        self.assertEqual([x.data.ki.dwFlags for x in pkt],
                         [0, 0, 0, KEYEVENTF_KEYUP,
                          KEYEVENTF_KEYUP, KEYEVENTF_KEYUP])

    def test_packet_has_same_win32_input_size_as_mouse(self):
        self.assertEqual(ctypes.sizeof(_WinInput), ctypes.sizeof(_Input))

    def test_unknown_packet_no_key_events(self):
        self.assertIsNone(make_packet("none"))
        self.assertIsNone(make_packet("powershell -c calc"))

    def test_real_sender_synthetic_full_packet_once(self):
        cursor = FakeKeyboardCursor()
        from satou.control.gesture_windows_input_g14 import GestureWindowsCursor
        self.assertTrue(GestureWindowsCursor.send_keyboard_shortcut(
            cursor, "ctrl_c"))
        self.assertEqual(cursor._api.calls, [4])
        self.assertEqual(cursor._api.events[0][0],
                         (INPUT_KEYBOARD, 0x11, 0))
        self.assertTrue(all(x[0] == INPUT_KEYBOARD
                            for x in cursor._api.events[0]))

    def test_sender_rejects_physical_modifier(self):
        cursor = FakeKeyboardCursor(FakeKeyboardApi(key_held=(0x11,)))
        self.assertFalse(send_keyboard_shortcut(cursor, "ctrl_c"))
        self.assertEqual(cursor._api.calls, [])

    def test_sender_rejects_physical_alt_or_win(self):
        for vk in (0x12, 0x5B, 0x5C):
            cursor = FakeKeyboardCursor(FakeKeyboardApi(key_held=(vk,)))
            self.assertFalse(send_keyboard_shortcut(cursor, "tab"))
            self.assertEqual(cursor._api.calls, [])

    def test_sender_rejects_mouse_button(self):
        cursor = FakeKeyboardCursor()
        cursor.physical_button = True
        self.assertFalse(send_keyboard_shortcut(cursor, "ctrl_z"))
        self.assertEqual(cursor._api.calls, [])

    def test_sender_rejects_f12(self):
        cursor = FakeKeyboardCursor()
        cursor.f12 = True
        self.assertFalse(send_keyboard_shortcut(cursor, "ctrl_s"))
        self.assertEqual(cursor._api.calls, [])

    def test_sender_rejects_unknown_foreground(self):
        cursor = FakeKeyboardCursor()
        cursor.foreground = None
        self.assertFalse(send_keyboard_shortcut(cursor, "enter"))
        self.assertEqual(cursor._api.calls, [])

    def test_partial_send_only_retries_keyup(self):
        cursor = FakeKeyboardCursor(FakeKeyboardApi(result="partial"))
        self.assertFalse(send_keyboard_shortcut(cursor, "ctrl_c"))
        self.assertEqual(cursor._api.calls, [4, 1, 1])
        for group in cursor._api.events[1:]:
            self.assertTrue(all(x[2] == KEYEVENTF_KEYUP for x in group))

    def test_denied_send_never_retries_down(self):
        cursor = FakeKeyboardCursor(FakeKeyboardApi(result="refuse"))
        self.assertFalse(send_keyboard_shortcut(cursor, "ctrl_shift_t"))
        self.assertEqual(cursor._api.calls, [6, 1, 1, 1])
        for group in cursor._api.events[1:]:
            self.assertTrue(all(x[2] == KEYEVENTF_KEYUP for x in group))

    def test_requires_open_palm_dwell_to_start(self):
        gate, cursor, owner, lease = make_gate()
        for ts in (0, 200, 400, 800):
            frame(gate, owner, lease, "shaka", ts)
        self.assertEqual(cursor.keyboard_actions, [])

    def test_one_shot_keyboard_once_with_rearm(self):
        gate, cursor, owner, lease = make_gate()
        for ts in (0, 100, 200):
            frame(gate, owner, lease, "open_palm", ts)
        for ts in (300, 500, 610, 700, 850):
            frame(gate, owner, lease, "shaka", ts)
        self.assertEqual(cursor.keyboard_actions, ["ctrl_c"])
        self.assertEqual(gate.keyboards, 1)
        self.assertTrue(all(x is None for x in cursor.moves))

    def test_all_five_configured_slots_dispatch_one_preset(self):
        for slot in range(1, 6):
            with self.subTest(slot=slot):
                gate, cursor, owner, lease = make_gate(slot, "enter")
                for ts in (0, 100, 200):
                    frame(gate, owner, lease, "open_palm", ts)
                frame(gate, owner, lease, "shaka", 300)
                result = frame(gate, owner, lease, "shaka", 610)
                self.assertEqual(result.reason,
                                 f"mapped_keyboard_slot_{slot}")
                self.assertEqual(cursor.keyboard_actions, ["enter"])
                self.assertEqual(gate.keyboards, 1)

    def test_keyboard_f12_cannot_dispatch(self):
        gate, cursor, owner, lease = make_gate()
        for ts in (0, 100, 200):
            frame(gate, owner, lease, "open_palm", ts)
        frame(gate, owner, lease, "shaka", 300)
        cursor.f12 = True
        frame(gate, owner, lease, "shaka", 650)
        self.assertEqual(cursor.keyboard_actions, [])

    def test_backend_failed_stops_without_retries(self):
        gate, cursor, owner, lease = make_gate()
        cursor.accept_keyboard = False
        for ts in (0, 100, 200):
            frame(gate, owner, lease, "open_palm", ts)
        frame(gate, owner, lease, "shaka", 300)
        result = frame(gate, owner, lease, "shaka", 610)
        self.assertEqual(result.reason, "keyboard_injection_failed")
        self.assertEqual(cursor.keyboard_actions, ["ctrl_c"])
        self.assertEqual(gate.keyboards, 0)

    def test_cooldown_at_least_1200_ms(self):
        self.assertEqual(MIN_ACTION_COOLDOWN_MS, 1200)
        gate, cursor, owner, lease = make_gate()
        for ts in (0, 100, 200):
            frame(gate, owner, lease, "open_palm", ts)
        frame(gate, owner, lease, "shaka", 300)
        frame(gate, owner, lease, "shaka", 610)
        frame(gate, owner, lease, "open_palm", 710)
        frame(gate, owner, lease, "open_palm", 870)
        frame(gate, owner, lease, "shaka", 960)
        frame(gate, owner, lease, "shaka", 1300)
        self.assertEqual(cursor.keyboard_actions, ["ctrl_c"])
        frame(gate, owner, lease, "shaka", 1810)
        self.assertEqual(cursor.keyboard_actions, ["ctrl_c", "ctrl_c"])

    def test_presets_contain_no_function_keys(self):
        for chord in PRESETS.values():
            self.assertTrue(all(not 0x70 <= vk <= 0x87 for vk in chord))

    def test_frozen_rule_is_not_raw_keystroke_text(self):
        mapping = slot_profile(preset="ctrl_v")
        self.assertEqual(mapping.for_pose("shaka").action,
                         "keyboard_slot_1")
        self.assertEqual(mapping.keyboard_slots[0], "ctrl_v")


if __name__ == "__main__":
    unittest.main()
