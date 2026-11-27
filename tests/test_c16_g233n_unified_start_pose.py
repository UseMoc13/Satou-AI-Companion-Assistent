"""G23.3n: one Start consent, exact thumb-safe mic pose matching tests."""
import unittest
from satou.control.gesture_mic_pose_match_g233n import resolve_mic_pose


class ExactMicPoseTests(unittest.TestCase):
    def test_pinky_and_ring_keep_exact_labels(self):
        self.assertEqual(resolve_mic_pose("pinky_only", "pinky_only",
                                          "pinky_only"), "pinky_only")
        self.assertEqual(resolve_mic_pose("ring_only", "ring_only",
                                          "ring_only"), "ring_only")

    def test_shaka_thumb_deadzone_can_match_raw_five_fingers(self):
        self.assertEqual(resolve_mic_pose("shaka", "pinky_only", "shaka"),
                         "shaka")

    def test_thumb_index_folded_to_index_is_accepted(self):
        self.assertEqual(resolve_mic_pose("thumb_index", "index_only",
                                          "thumb_index"), "thumb_index")

    def test_ily_folded_to_horns_is_accepted(self):
        self.assertEqual(resolve_mic_pose("ily", "horns", "ily"), "ily")

    def test_nonmatching_pose_cannot_force_mic_start(self):
        self.assertEqual(resolve_mic_pose("shaka", "index_only", "shaka"),
                         "index_only")
        self.assertEqual(resolve_mic_pose("shaka", "pinky_only", "horns"),
                         "pinky_only")

    def test_other_selected_pose_is_not_borrowed(self):
        self.assertEqual(resolve_mic_pose("ring_only", "middle_only",
                                          "ring_only"), "middle_only")

    def test_untrusted_values_fail_closed(self):
        self.assertEqual(resolve_mic_pose(None, "pinky_only", "shaka"),
                         "neutral_none")
        self.assertEqual(resolve_mic_pose("shaka", None, "shaka"),
                         "neutral_none")


if __name__ == "__main__":
    unittest.main()
