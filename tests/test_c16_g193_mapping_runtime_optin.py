"""G19.3a: OFFLINE-only strict mapping parser + fake cursor safety.

No real camera, OS mouse/keyboard, microphone, user file, cloud or network.
"""
from __future__ import annotations

import base64
import io
import json
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_mapping_profile_g193 import (
    POSE_IDS, parse_mapping_snapshot,
)
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_runtime_g14 import main, run_g14
from satou.control.gesture_tuning_g15 import GestureTuning, CONSENT
from test_c16_g12_cvzone_finger_preview import hand
from test_c16_g14_three_gesture_desktop import TestCursor

STATES = {
    "open_palm": (True, True, True, True, True),
    "fist": (False, False, False, False, False),
    "shaka": (True, False, False, False, True),
    "ring_only": (False, False, False, True, False),
    "peace": (False, True, True, False, False),
    "cursor_only": (False, True, False, True, False),
}


def row(pose):
    protected = pose in ("neutral_none", "open_palm")
    cursor = pose == "cursor_only"
    return {
        "PoseId": pose,
        "ActionId": ("pause_release" if protected
                     else "cursor_move" if cursor else "none"),
        "Enabled": protected or cursor,
        "TriggerMs": 300, "HoldStartMs": 400, "MaxHoldMs": 3000,
        "CooldownMs": 500, "RepeatMs": 350,
        "MoveCursor": cursor,
        "TriggerEnabled": True, "HoldEnabled": False,
    }


def document(*, active=True, **updates):
    rows = [row(pose) for pose in sorted(POSE_IDS)]
    for entry in rows:
        if entry["PoseId"] in updates:
            entry.update(updates[entry["PoseId"]])
    return {"SchemaVersion": 1, "RuntimeEnabled": active, "Poses": rows}


def encode(document_value):
    raw = json.dumps(document_value, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def profile(**updates):
    result = parse_mapping_snapshot(encode(document(**updates)))
    if result is None:
        raise AssertionError("synthetic test profile must parse")
    return result


class G193ProfileValidationTests(unittest.TestCase):
    def test_fixed_registry_and_immutable_snapshot(self):
        parsed = profile()
        self.assertEqual(len(parsed.rules), 17)
        with self.assertRaises(TypeError):
            parsed.rules["fist"] = None
        with self.assertRaises(Exception):
            parsed.rules["fist"].action = "right_click"

    def test_default_off_cannot_launch_runtime(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(active=False))))

    def test_malformed_base64_and_oversize_rejected(self):
        self.assertIsNone(parse_mapping_snapshot("not@@base64"))
        self.assertIsNone(parse_mapping_snapshot("a" * 22001))
        self.assertIsNone(parse_mapping_snapshot(
            base64.b64encode(b"x" * 16385).decode("ascii")))

    def test_json_duplicate_properties_rejected(self):
        raw = json.dumps(document())
        raw = raw.replace('"SchemaVersion": 1',
                          '"SchemaVersion": 1, "SchemaVersion": 1', 1)
        self.assertIsNone(parse_mapping_snapshot(
            base64.b64encode(raw.encode()).decode()))

    def test_truncated_duplicate_pose_and_schema_fail_closed(self):
        value = document()
        value["SchemaVersion"] = 2
        self.assertIsNone(parse_mapping_snapshot(encode(value)))
        value["SchemaVersion"] = 1
        value["Poses"].pop()
        self.assertIsNone(parse_mapping_snapshot(encode(value)))
        value = document()
        value["Poses"][0]["PoseId"] = value["Poses"][1]["PoseId"]
        self.assertIsNone(parse_mapping_snapshot(encode(value)))

    def test_unsupported_action_enabled_blocked_but_disabled_allowed(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            shaka={"Enabled": True, "ActionId": "capri_mic_hold"}))))
        self.assertIsNotNone(parse_mapping_snapshot(encode(document(
            shaka={"Enabled": False, "ActionId": "capri_mic_hold"}))))

    def test_protected_no_hand_open_palm_are_unremappable(self):
        for pose_name, change in (
                ("open_palm", {"Enabled": False}),
                ("neutral_none", {"HoldEnabled": True}),
                ("open_palm", {"ActionId": "left_click"}),
                ("neutral_none", {"MoveCursor": True})):
            with self.subTest(pose=pose_name, change=change):
                self.assertIsNone(parse_mapping_snapshot(
                    encode(document(**{pose_name: change}))))

    def test_enabling_neither_trigger_nor_hold_rejected(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            shaka={"Enabled": True, "ActionId": "left_click",
                   "TriggerEnabled": False, "HoldEnabled": False}))))
        self.assertIsNotNone(parse_mapping_snapshot(encode(document(
            shaka={"Enabled": False, "TriggerEnabled": False,
                   "HoldEnabled": False}))))

    def test_unknown_fields_boolean_integers_and_timing_rejected(self):
        value = document()
        value["Poses"][3]["Enabled"] = 1
        self.assertIsNone(parse_mapping_snapshot(encode(value)))
        value = document()
        value["Poses"][3]["TriggerMs"] = 19
        self.assertIsNone(parse_mapping_snapshot(encode(value)))
        value = document()
        value["Poses"][3]["CommandLine"] = "calc.exe"
        self.assertIsNone(parse_mapping_snapshot(encode(value)))

    def test_scroll_never_moves_cursor_and_cursor_only_not_click(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            fist={"ActionId": "scroll_universal", "Enabled": True,
                  "MoveCursor": True}))))
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            cursor_only={"ActionId": "right_click"}))))

    def test_legacy_v1_flags_default_to_safe_trigger_only(self):
        value = document(shaka={"Enabled": True, "ActionId": "left_click"})
        for item in value["Poses"]:
            item.pop("TriggerEnabled")
            item.pop("HoldEnabled")
        parsed = parse_mapping_snapshot(encode(value))
        self.assertIsNotNone(parsed)
        self.assertTrue(parsed.for_pose("shaka").trigger)
        self.assertFalse(parsed.for_pose("shaka").hold)

    def test_valid_both_modes_and_hold_only(self):
        loaded = profile(
            shaka={"Enabled": True, "ActionId": "left_click",
                   "TriggerEnabled": True, "HoldEnabled": True},
            peace={"Enabled": True, "ActionId": "right_hold",
                   "TriggerEnabled": False, "HoldEnabled": True},
        )
        self.assertTrue(loaded.for_pose("shaka").hold)
        self.assertFalse(loaded.for_pose("peace").trigger)


class G193FakeInputGateTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(), mapping=profile(
                shaka={"Enabled": True, "ActionId": "left_click",
                       "TriggerEnabled": True, "HoldEnabled": False},
                peace={"Enabled": True, "ActionId": "right_hold",
                       "TriggerEnabled": False, "HoldEnabled": True},
                fist={"Enabled": True, "ActionId": "scroll_up",
                      "TriggerEnabled": True, "HoldEnabled": False},
            ))

    def step(self, pose_name, ms):
        if pose_name is None:
            shape, finger = None, UNKNOWN
        else:
            shape = hand()
            state = STATES[pose_name]
            finger = FingerPattern(state, "SYNTHETIC", sum(state))
        return self.gate.tick(
            shape, finger, ms, control=self.owner, lease=self.lease)

    def arm(self):
        for ms in (0, 100, 200):
            self.step("open_palm", ms)
        self.assertTrue(self.gate.ready)

    def test_never_triggers_without_neutral_rearm(self):
        for ms in (0, 200, 400, 600):
            self.step("shaka", ms)
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_trigger_only_clicks_once_until_new_release(self):
        self.arm()
        for ms in (300, 450, 600, 850, 1050):
            self.step("shaka", ms)
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertFalse(self.cursor.held)

    def test_hold_only_releases_on_missing_hand(self):
        self.arm()
        for ms in (300, 500, 700):
            self.step("peace", ms)
        self.assertTrue(self.cursor.right_held)
        self.step(None, 800)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_f12_stops_and_releases_right_hold(self):
        self.arm()
        for ms in (300, 500, 700):
            self.step("peace", ms)
        self.cursor.f12 = True
        result = self.step("peace", 800)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(self.gate.finished)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_scroll_up_trigger_stays_one_wheel_and_never_moves(self):
        self.arm()
        for ms in (300, 450, 600, 850, 1050):
            self.step("fist", ms)
        self.assertEqual(self.cursor.scroll_directions, ["up"])
        self.assertEqual(self.cursor.moves, [])

    def test_action_pose_switch_without_neutral_is_disarmed(self):
        self.arm()
        for ms in (300, 450, 600):
            self.step("shaka", ms)
        for ms in (750, 900, 1050, 1200):
            self.step("peace", ms)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_physical_takeover_before_action_fail_closed(self):
        self.arm()
        self.step("shaka", 300)
        self.cursor.physical_button = True
        result = self.step("shaka", 450)
        self.assertEqual(result.reason, "mouse_button_held")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_gap_releases_mouse_hold(self):
        self.arm()
        for ms in (300, 500, 700):
            self.step("peace", ms)
        result = self.step("peace", 1501)
        self.assertEqual(result.reason, "tracking_gap")
        self.assertFalse(self.cursor.right_held)

    def test_both_trigger_and_hold_run_sequentially_with_cooldown(self):
        self.gate = MappedGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced",
            tuning=GestureTuning(), mapping=profile(
                shaka={"Enabled": True, "ActionId": "left_click",
                       "TriggerEnabled": True, "HoldEnabled": True}))
        self.arm()
        for ms in range(300, 2401, 100):
            self.step("shaka", ms)
        self.assertEqual(self.cursor.left_clicks, 2)
        self.assertTrue(self.cursor.held)
        self.step("open_palm", 2500)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_disabled_or_unrecognized_pose_never_clicks(self):
        self.arm()
        for ms in (300, 450, 650):
            self.step("ring_only", ms)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_revoked_lease_releases_hold(self):
        self.arm()
        for ms in (300, 500, 700):
            self.step("peace", ms)
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.step("peace", 800)
        self.assertFalse(self.cursor.right_held)

    def test_approved_fake_g14_runtime_actually_selects_mapping_gate(self):
        # Prove the real run_g14 construction path uses the mapped gate,
        # not merely that an isolated class works. MediaPipe/OpenCV/cursor
        # are ALL the existing synthetic mock devices.
        import test_c16_g14_three_gesture_desktop as fake
        from test_c16_gesture_g6_3b_camera_cursor_bridge import Monotonic
        fixture = fake.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        # G19.3 verifies the mapped-gate selection in a SHOWN camera
        # session. G24.4 owns the real theme rendering assertions in its
        # dedicated suite. This old G14 fake has no cv2.resize/rectangle;
        # an identity renderer preserves the owner-loop/ESC lifecycle
        # without attributing a preview mock limitation to the input gate.
        with patch(
            "satou.control.gesture_runtime_g14.MappedGestureGate",
            wraps=MappedGestureGate
        ) as constructor, patch(
            "satou.control.gesture_preview_themes_g244.render_preview",
            side_effect=lambda _cv2, frame, **_kwargs: frame
        ) as renderer, redirect_stdout(io.StringIO()):
            result = run_g14(
                control=fixture.owner, lease=fixture.lease,
                approved=True, speed="balanced",
                tuning=GestureTuning(), mapping=profile(),
                model_path=fixture.model, cv2_module=fixture.cv,
                mp_module=fixture.mp, cursor_factory=lambda: fixture.cursor,
                clock=Monotonic())
        self.assertEqual(constructor.call_count, 1)
        self.assertGreater(renderer.call_count, 0)
        self.assertNotEqual(result.reason, "session_runtime_failed")
        self.assertTrue(fixture.cv.capture.released)

    def test_unapproved_run_g14_never_starts_device(self):
        self.assertEqual(run_g14(
            control=self.owner, lease=self.lease, approved=False,
            speed="balanced", tuning=GestureTuning(),
            mapping=profile()).reason, "explicit_approval_required")


class G193CliFailClosedTests(unittest.TestCase):
    def test_invalid_snapshot_rejected_before_consent_or_camera(self):
        args = ["--capri-gesture-g15", "balanced", "100",
                "balanced", "100", "240", "0", "0", "1",
                "100", "100", "--mapping-g193", "malformed"]
        with patch("builtins.input",
                   side_effect=AssertionError("no user consent should be asked")), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 2)
        lock.assert_not_called()

    def test_unknown_flag_after_legacy_settings_is_rejected(self):
        args = ["--capri-gesture-g15", "balanced", "100",
                "balanced", "100", "240", "0", "0", "1",
                "100", "100", "--shell", "unsafe"]
        with patch("builtins.input",
                   side_effect=AssertionError("must fail before consent")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 2)


if __name__ == "__main__":
    unittest.main()
