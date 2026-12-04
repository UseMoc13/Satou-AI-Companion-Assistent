"""Synthetic CUI dual-purpose bridge and pose tests. No real devices."""
import json
import unittest
from satou.desktop_bridge.gesture_session_g233i import (
    validate_managed_gesture_lifecycle, validate_managed_gesture_mic_signal,
    ManagedGestureSessionGuard,
)
from satou.control.gesture_dual_mic_edges_cui import DualMicPoseEdges

S = "a" * 32
R = "gmic-" + "b" * 32


def lifecycle(**changes):
    payload = dict(action="start", session_id=S, character="capri",
                   mic_allowed=True, hold_pose="pinky_only",
                   dictation_pose="ring_only", dictation_review=False)
    payload.update(changes)
    return json.dumps(dict(version=2, type="gesture.session", request_id=R, payload=payload))


class DualPurposeTests(unittest.TestCase):
    def test_dual_session_and_distinct_poses(self):
        event = validate_managed_gesture_lifecycle(lifecycle())
        self.assertEqual(event.hold_pose, "pinky_only")
        self.assertEqual(event.dictation_pose, "ring_only")
        guard = ManagedGestureSessionGuard()
        self.assertEqual(guard.handle(event), "start")
        self.assertEqual(guard.dictation_pose, "ring_only")

    def test_collision_and_unknown_pose_rejected(self):
        for pose in ("pinky_only", "open_palm", "unknown", True):
            self.assertIsNone(validate_managed_gesture_lifecycle(lifecycle(dictation_pose=pose)))

    def test_review_without_pose_rejected(self):
        self.assertIsNone(validate_managed_gesture_lifecycle(lifecycle(dictation_pose="", dictation_review=True)))

    def test_v1_cannot_grant_dictation(self):
        obj = json.loads(lifecycle())
        obj["version"] = 1
        self.assertIsNone(validate_managed_gesture_lifecycle(json.dumps(obj)))

    def test_exit_cannot_grant_dictation(self):
        self.assertIsNone(validate_managed_gesture_lifecycle(lifecycle(action="exit", mic_allowed=False, hold_pose="")))

    def test_signal_purpose_strict(self):
        obj = dict(version=2, type="gesture.mic.signal", request_id=R,
                   payload=dict(action="hold", session_id=S, character="capri", purpose="dictation"))
        self.assertEqual(validate_managed_gesture_mic_signal(json.dumps(obj)).purpose, "dictation")
        obj["payload"]["purpose"] = "shell"
        self.assertIsNone(validate_managed_gesture_mic_signal(json.dumps(obj)))
        obj["payload"]["purpose"] = "dictation"
        obj["version"] = 1
        self.assertIsNone(validate_managed_gesture_mic_signal(json.dumps(obj)))
        del obj["payload"]["purpose"]
        self.assertEqual(validate_managed_gesture_mic_signal(json.dumps(obj)).purpose, "assistant")

    def test_neutral_rearm_and_two_poses(self):
        m = DualMicPoseEdges("pinky_only", "ring_only")
        self.assertIsNone(m.observe("ring_only", 0))
        self.assertIsNone(m.observe("ring_only", 500))
        m.observe("open_palm", 600)
        m.observe("ring_only", 700)
        self.assertEqual(m.observe("ring_only", 1000), ("dictation", "hold"))
        m.observe("open_palm", 1600)
        self.assertEqual(m.observe("open_palm", 1720), ("dictation", "release"))
        m.observe("open_palm", 1800)
        m.observe("pinky_only", 1900)
        self.assertEqual(m.observe("pinky_only", 2200), ("assistant", "hold"))

    def test_switching_directly_cancels_not_submits(self):
        m = DualMicPoseEdges("pinky_only", "ring_only")
        m.observe("open_palm", 0)
        m.observe("ring_only", 100)
        self.assertEqual(m.observe("ring_only", 400), ("dictation", "hold"))
        self.assertEqual(m.observe("pinky_only", 500), ("dictation", "cancel"))
        self.assertIsNone(m.observe("pinky_only", 1000))

    def test_busy_owner_and_buttons(self):
        m = DualMicPoseEdges("pinky_only", "ring_only")
        m.observe("open_palm", 0)
        m.observe("ring_only", 100, owner_busy=True)
        self.assertIsNone(m.observe("ring_only", 500))
        m.observe("open_palm", 600)
        m.observe("ring_only", 700)
        m.observe("ring_only", 1000)
        self.assertEqual(m.observe("ring_only", 1100, buttons_held=True), ("dictation", "cancel"))

    def test_collision_constructor(self):
        with self.assertRaises(ValueError):
            DualMicPoseEdges("ring_only", "ring_only")


if __name__ == "__main__":
    unittest.main()


class ExpandedPoseTests(unittest.TestCase):
    def test_full_catalog_and_distinct_purposes(self):
        from satou.control.gesture_mic_pose_edges_g233k import POSES
        from satou.control.gesture_dual_mic_edges_cui import DualMicPoseEdges
        self.assertEqual(len(POSES), 14)
        for pose in POSES:
            other = "shaka" if pose != "shaka" else "ring_only"
            m = DualMicPoseEdges(other, pose)
            m.observe("open_palm", 0)
            m.observe(pose, 100)
            self.assertEqual(m.observe(pose, 400), ("dictation", "hold"))

    def test_raw_pose_priority_and_ambiguity(self):
        from satou.control.gesture_dual_mic_edges_cui import resolve_dual_pose
        self.assertEqual(resolve_dual_pose("shaka", "pinky_only", {"shaka", "pinky_only"}), "shaka")
        self.assertEqual(resolve_dual_pose("ily", "horns", {"ily", "horns"}), "ily")
        self.assertEqual(resolve_dual_pose("peace", "fist", {"peace", "fist"}), "neutral_none")
        self.assertEqual(resolve_dual_pose("ok", "ok", {"ok", "fist"}), "ok")
        self.assertEqual(resolve_dual_pose("shaka", "pinky_only", {"pinky_only"}), "neutral_none")
