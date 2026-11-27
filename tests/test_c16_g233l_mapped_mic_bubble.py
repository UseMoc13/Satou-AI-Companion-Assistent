"""G23.3l mapped Capri mic consent, Shaka pose and OS-input isolation.

Pure synthetic tests. Never opens camera, microphone or desktop input.
"""
import unittest

from satou.control.gesture_mapping_profile_g193 import (
    parse_mapping_snapshot,
)
from satou.control.gesture_mic_pose_edges_g233k import (
    HoldToTalkPoseEdges, POSES,
)
from test_c16_g193_mapping_runtime_optin import document, encode


MIC_SH = dict(Enabled=True, ActionId="capri_mic_hold",
              TriggerEnabled=False, HoldEnabled=True, MoveCursor=False)


class MappedMicConsentTests(unittest.TestCase):
    def test_shaka_not_activated_without_mic_consent(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH))))

    def test_matching_authorized_shaka_is_safe_non_input_rule(self):
        snapshot = parse_mapping_snapshot(
            encode(document(shaka=MIC_SH)), permitted_mic_pose="shaka")
        self.assertIsNotNone(snapshot)
        rule = snapshot.for_pose("shaka")
        self.assertEqual(rule.action, "none")
        self.assertFalse(rule.enabled)
        self.assertFalse(rule.move_cursor)

    def test_wrong_authorized_pose_rejected(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH)),
            permitted_mic_pose="pinky_only"))

    def test_mic_trigger_forbidden(self):
        row = dict(MIC_SH, TriggerEnabled=True)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_mic_cursor_move_forbidden(self):
        row = dict(MIC_SH, MoveCursor=True)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_mic_hold_required(self):
        row = dict(MIC_SH, HoldEnabled=False)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_two_mic_poses_disallowed_even_with_permission(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH, pinky_only=MIC_SH)),
            permitted_mic_pose="shaka"))

    def test_approved_mic_pose_cannot_authorize_keyboard(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            shaka=MIC_SH, ring_only=dict(
                Enabled=True, ActionId="keyboard_slot_1",
                TriggerEnabled=True, HoldEnabled=False))),
            permitted_mic_pose="shaka"))

    def test_shaka_hold_edge_is_stable_then_releases(self):
        self.assertIn("shaka", POSES)
        edge = HoldToTalkPoseEdges("shaka")
        self.assertIsNone(edge.observe("shaka", 10))
        self.assertIsNone(edge.observe("shaka", 299))
        self.assertEqual(edge.observe("shaka", 310), "hold")
        self.assertIsNone(edge.observe("open_palm", 800))
        self.assertEqual(edge.observe("open_palm", 920), "release")


if __name__ == "__main__":
    unittest.main()
