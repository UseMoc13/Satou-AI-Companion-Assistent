"""C16 G18.1 fixed pose catalog/hysteresis, strictly OFFLINE synthetic hands.

Nothing starts a real camera, microphone, mouse, keyboard or cloud client.
"""
from __future__ import annotations

import math
import unittest

from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_pose_catalog_g18 import (
    POSE_LABELS, StablePoseRecognizer, recognize_pose,
)
from test_c16_g12_cvzone_finger_preview import hand, rotated


def p(*states):
    return FingerPattern(tuple(states), "SYNTHETIC", sum(states))


def touching_ok():
    points = hand(middle=True, ring=True, pinky=True)
    points[4] = points[8]  # thumb and bent index tips meet
    return points


class G181ExtendedPoseCatalogTests(unittest.TestCase):
    def test_fixed_registry_includes_all_roadmapped_pose_ids(self):
        self.assertEqual(set(POSE_LABELS), {
            "neutral_none", "cursor_only", "fist", "thumb_index", "peace",
            "open_palm", "index_only", "thumb_only", "ring_only",
            "shaka", "ok", "horns", "ily",
            "middle_only", "pinky_only", "thumb_index_middle",
            "index_middle_ring",
        })
        with self.assertRaises(TypeError):
            POSE_LABELS["arbitrary_command"] = "unsafe"

    def test_existing_patterns_keep_their_canonical_ids(self):
        examples = [
            ((False, False, False, False, False), "fist"),
            ((True, True, False, False, False), "thumb_index"),
            ((False, True, True, False, False), "peace"),
            ((True, True, True, True, True), "open_palm"),
            ((False, True, False, False, False), "index_only"),
            ((True, False, False, False, False), "thumb_only"),
        ]
        for states, name in examples:
            with self.subTest(name=name):
                self.assertEqual(recognize_pose(hand(), p(*states)), name)

    def test_new_ring_shaka_horns_ily_are_distinct(self):
        examples = [
            ((False, False, False, True, False), "ring_only"),
            ((True, False, False, False, True), "shaka"),
            ((False, True, False, False, True), "horns"),
            ((True, True, False, False, True), "ily"),
        ]
        for states, name in examples:
            with self.subTest(name=name):
                self.assertEqual(recognize_pose(hand(), p(*states)), name)

    def test_other_valid_pattern_is_candidate_only(self):
        self.assertEqual(recognize_pose(
            hand(), p(False, False, True, False, True)), "cursor_only")

    def test_ok_requires_bent_contact_and_three_extended_fingers(self):
        self.assertEqual(recognize_pose(
            touching_ok(), p(False, False, True, True, True)), "ok")

    def test_ok_without_contact_is_not_recognized(self):
        self.assertEqual(recognize_pose(
            hand(middle=True, ring=True, pinky=True),
            p(False, False, True, True, True)), "cursor_only")

    def test_contact_overrides_thumb_index_as_ambiguous_in_new_catalog(self):
        points = hand(thumb=True, index=True)
        points[4] = points[8]
        self.assertEqual(recognize_pose(
            points, p(True, True, False, False, False)), "neutral_none")

    def test_contact_without_three_extended_fingers_cannot_be_ok(self):
        points = hand()
        points[4] = points[8]
        self.assertNotEqual(recognize_pose(
            points, p(False, False, False, False, False)), "ok")

    def test_lost_malformed_or_nan_hand_fails_closed(self):
        states = p(False, False, False, True, False)
        self.assertEqual(recognize_pose(None, states), "neutral_none")
        self.assertEqual(recognize_pose(hand()[:-1], states), "neutral_none")
        points = hand()
        points[4] = NormalizedPoint(math.nan, 0.5)
        self.assertEqual(recognize_pose(points, states), "neutral_none")

    def test_ambiguous_fingers_or_inconsistent_count_fail_closed(self):
        points = hand()
        ambiguous = FingerPattern((None, True, False, False, False),
                                  "UNSURE", None)
        self.assertEqual(recognize_pose(points, ambiguous), "neutral_none")
        bogus = FingerPattern((False, False, False, True, False),
                              "RING", 0)
        self.assertEqual(recognize_pose(points, bogus), "neutral_none")

    def test_ok_tip_contact_is_rotation_and_mirror_invariant(self):
        base = touching_ok()
        mirrors = (base, [NormalizedPoint(1 - q.x, q.y) for q in base])
        for pose in mirrors:
            for degrees in (-45, 0, 35, 90):
                with self.subTest(degrees=degrees):
                    self.assertEqual(recognize_pose(
                        rotated(pose, degrees),
                        p(False, False, True, True, True)), "ok")

    def test_candidate_requires_two_frames_and_150ms_dwell(self):
        gate = StablePoseRecognizer()
        pose = p(False, False, False, True, False)
        self.assertEqual(gate.observe(hand(), pose, 0), "neutral_none")
        self.assertEqual(gate.observe(hand(), pose, 100), "neutral_none")
        self.assertEqual(gate.observe(hand(), pose, 150), "ring_only")
        self.assertEqual(gate.observe(hand(), pose, 180), "ring_only")

    def test_open_palm_is_immediate_protected_release_and_rearms(self):
        gate = StablePoseRecognizer()
        ring = p(False, False, False, True, False)
        open_hand = p(True, True, True, True, True)
        gate.observe(hand(), ring, 0)
        self.assertEqual(gate.observe(hand(), ring, 150), "ring_only")
        self.assertEqual(gate.observe(hand(), open_hand, 170), "open_palm")
        self.assertEqual(gate.observe(hand(), ring, 190), "neutral_none")
        self.assertEqual(gate.observe(hand(), ring, 340), "ring_only")

    def test_missing_hand_immediately_clears_stability(self):
        gate = StablePoseRecognizer()
        ring = p(False, False, False, True, False)
        gate.observe(hand(), ring, 0)
        self.assertEqual(gate.observe(hand(), ring, 150), "ring_only")
        self.assertEqual(gate.observe(None, ring, 160), "neutral_none")
        self.assertEqual(gate.observe(hand(), ring, 180), "neutral_none")

    def test_backward_time_and_large_frame_gap_rearm_safely(self):
        gate = StablePoseRecognizer()
        ring = p(False, False, False, True, False)
        gate.observe(hand(), ring, 0)
        self.assertEqual(gate.observe(hand(), ring, 150), "ring_only")
        self.assertEqual(gate.observe(hand(), ring, 100), "neutral_none")
        self.assertEqual(gate.observe(hand(), ring, 500), "neutral_none")
        self.assertEqual(gate.observe(hand(), ring, 650), "ring_only")
        self.assertEqual(gate.observe(hand(), ring, -1), "neutral_none")

    def test_pose_change_disarms_until_new_stability(self):
        gate = StablePoseRecognizer()
        ring = p(False, False, False, True, False)
        horns = p(False, True, False, False, True)
        gate.observe(hand(), ring, 0)
        gate.observe(hand(), ring, 150)
        self.assertEqual(gate.observe(hand(), horns, 180), "neutral_none")
        self.assertEqual(gate.observe(hand(), horns, 330), "horns")


if __name__ == "__main__":
    unittest.main()
