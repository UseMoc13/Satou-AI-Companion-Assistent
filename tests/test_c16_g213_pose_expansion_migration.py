"""C16-G21.3 synthetic 17-pose catalogue and safe legacy v1 migration.

Pure hand geometry, fake cursor and JSON snapshot only.
No physical webcam, OS mouse, microphone, user files or cloud.
"""
from __future__ import annotations

import unittest

import test_c16_g193_mapping_runtime_optin as legacy
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, classify_fingers
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_mapping_profile_g193 import (
    LEGACY_POSE_IDS, NEW_POSE_IDS, POSE_IDS, parse_mapping_snapshot,
)
from satou.control.gesture_pose_catalog_g18 import (
    POSE_LABELS, StablePoseRecognizer, recognize_pose,
)
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g12_cvzone_finger_preview import hand
from test_c16_g14_three_gesture_desktop import TestCursor

NEW_PATTERNS = {
    "middle_only": ((False, False, True, False, False),
                    dict(middle=True)),
    "pinky_only": ((False, False, False, False, True),
                   dict(pinky=True)),
    "thumb_index_middle": ((True, True, True, False, False),
                           dict(thumb=True, index=True, middle=True)),
    "index_middle_ring": ((False, True, True, True, False),
                          dict(index=True, middle=True, ring=True)),
}


def pattern(bits):
    return FingerPattern(bits, "SYNTHETIC", sum(bits))


def legacy_snapshot():
    value = legacy.document()
    value["Poses"] = [
        item for item in value["Poses"]
        if item["PoseId"] in LEGACY_POSE_IDS
    ]
    return value


class G213PoseExpansionTests(unittest.TestCase):
    def test_four_disjoint_new_ids_and_fixed_seventeen_registry(self):
        self.assertEqual(set(NEW_PATTERNS), NEW_POSE_IDS)
        self.assertEqual(len(POSE_IDS), 17)
        self.assertEqual(len(LEGACY_POSE_IDS), 13)
        self.assertFalse(LEGACY_POSE_IDS & NEW_POSE_IDS)
        self.assertEqual(set(POSE_LABELS), POSE_IDS)

    def test_middle_finger_only_has_exact_pose_id(self):
        bits, kwargs = NEW_PATTERNS["middle_only"]
        self.assertEqual(recognize_pose(hand(**kwargs), pattern(bits)),
                         "middle_only")

    def test_pinky_finger_only_has_exact_pose_id(self):
        bits, kwargs = NEW_PATTERNS["pinky_only"]
        self.assertEqual(recognize_pose(hand(**kwargs), pattern(bits)),
                         "pinky_only")

    def test_thumb_index_middle_three_finger_has_exact_pose_id(self):
        bits, kwargs = NEW_PATTERNS["thumb_index_middle"]
        self.assertEqual(recognize_pose(hand(**kwargs), pattern(bits)),
                         "thumb_index_middle")

    def test_index_middle_ring_three_finger_has_exact_pose_id(self):
        bits, kwargs = NEW_PATTERNS["index_middle_ring"]
        self.assertEqual(recognize_pose(hand(**kwargs), pattern(bits)),
                         "index_middle_ring")

    def test_real_finger_classifier_produces_four_new_pose_signatures(self):
        for name, (bits, kwargs) in NEW_PATTERNS.items():
            with self.subTest(name=name):
                classified = classify_fingers(hand(**kwargs))
                self.assertEqual(classified.states, bits)
                self.assertEqual(recognize_pose(
                    hand(**kwargs), classified), name)

    def test_existing_historic_pose_patterns_unchanged(self):
        for bits, old in (
            ((False, False, False, False, False), "fist"),
            ((False, True, True, False, False), "peace"),
            ((True, True, False, False, False), "thumb_index"),
            ((False, False, False, True, False), "ring_only"),
            ((True, False, False, False, True), "shaka"),
            ((True, True, True, True, True), "open_palm"),
        ):
            with self.subTest(pose=old):
                self.assertEqual(recognize_pose(hand(), pattern(bits)), old)

    def test_unknown_three_finger_combination_remains_cursor_only(self):
        bits = (True, False, True, True, False)
        self.assertEqual(recognize_pose(hand(), pattern(bits)),
                         "cursor_only")

    def test_new_pose_requires_150ms_stable_detection(self):
        gate = StablePoseRecognizer()
        bits, kwargs = NEW_PATTERNS["pinky_only"]
        points = hand(**kwargs)
        self.assertEqual(gate.observe(points, pattern(bits), 0),
                         "neutral_none")
        self.assertEqual(gate.observe(points, pattern(bits), 100),
                         "neutral_none")
        self.assertEqual(gate.observe(points, pattern(bits), 150),
                         "pinky_only")

    def test_lost_hand_releases_new_pose_immediately(self):
        gate = StablePoseRecognizer()
        bits, kwargs = NEW_PATTERNS["middle_only"]
        gate.observe(hand(**kwargs), pattern(bits), 0)
        self.assertEqual(gate.observe(hand(**kwargs), pattern(bits), 150),
                         "middle_only")
        self.assertEqual(gate.observe(None, pattern(bits), 160),
                         "neutral_none")

    def test_snapshot_new_seventeen_rows_are_all_present(self):
        parsed = legacy.profile()
        self.assertEqual(set(parsed.rules), POSE_IDS)
        for name in NEW_POSE_IDS:
            self.assertFalse(parsed.for_pose(name).enabled)

    def test_exact_old_thirteen_row_snapshot_migrates_without_actions(self):
        old = legacy_snapshot()
        item = next(x for x in old["Poses"] if x["PoseId"] == "shaka")
        item.update(Enabled=True, ActionId="left_click",
                    TriggerMs=650, CooldownMs=700)
        parsed = parse_mapping_snapshot(legacy.encode(old))
        self.assertIsNotNone(parsed)
        self.assertEqual(set(parsed.rules), POSE_IDS)
        self.assertEqual(parsed.for_pose("shaka").action, "left_click")
        self.assertEqual(parsed.for_pose("shaka").trigger_ms, 650)
        self.assertEqual(parsed.for_pose("shaka").cooldown_ms, 700)
        for name in NEW_POSE_IDS:
            row = parsed.for_pose(name)
            self.assertEqual(row.action, "none")
            self.assertFalse(row.enabled)
            self.assertFalse(row.move_cursor)
            self.assertFalse(row.hold)

    def test_legacy_snapshot_is_never_mutated_during_migration(self):
        old = legacy_snapshot()
        before = legacy.encode(old)
        self.assertIsNotNone(parse_mapping_snapshot(before))
        self.assertEqual(legacy.encode(old), before)
        self.assertEqual(len(old["Poses"]), 13)

    def test_partial_sixteen_row_snapshot_is_rejected(self):
        value = legacy.document()
        value["Poses"].pop()
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(value)))

    def test_incomplete_twelve_row_legacy_snapshot_is_rejected(self):
        value = legacy_snapshot()
        value["Poses"].pop()
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(value)))

    def test_wrong_thirteen_row_subset_never_gets_migrated(self):
        value = legacy.document()
        value["Poses"] = [
            row for row in value["Poses"]
            if row["PoseId"] != "shaka"
        ][:13]
        self.assertEqual(len(value["Poses"]), 13)
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(value)))

    def test_duplicate_or_arbitrary_action_on_new_pose_rejected(self):
        wrong = legacy.document()
        for row in wrong["Poses"]:
            if row["PoseId"] == "middle_only":
                row.update(ActionId="shell.exe", Enabled=True)
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(wrong)))
        wrong = legacy.document()
        wrong["Poses"][0]["PoseId"] = wrong["Poses"][1]["PoseId"]
        self.assertIsNone(parse_mapping_snapshot(legacy.encode(wrong)))

    def test_new_poses_can_map_valid_local_click_with_neutral_rearm(self):
        for pose_name, (bits, kwargs) in NEW_PATTERNS.items():
            with self.subTest(pose=pose_name):
                ctrl = ExclusiveControl()
                ctrl.request(ControlMode.GESTURE)
                lease = ctrl.acknowledge_started(ControlMode.GESTURE)
                cursor = TestCursor()
                snapshot = legacy.profile(**{
                    pose_name: dict(
                        Enabled=True, ActionId="left_click",
                        TriggerEnabled=True, HoldEnabled=False,
                        MoveCursor=False)
                })
                gate = MappedGestureGate(
                    cursor.bounds(), cursor, speed="balanced",
                    tuning=GestureTuning(), mapping=snapshot)
                open_hand = hand(thumb=True, index=True, middle=True,
                                 ring=True, pinky=True)
                open_bits = pattern((True, True, True, True, True))
                try:
                    for ms in (0, 100, 200):
                        gate.tick(open_hand, open_bits, ms,
                                  control=ctrl, lease=lease)
                    for ms in (300, 500, 700):
                        gate.tick(hand(**kwargs), pattern(bits), ms,
                                  control=ctrl, lease=lease)
                    self.assertEqual(cursor.left_clicks, 1)
                finally:
                    gate.stop()


if __name__ == "__main__":
    unittest.main()
