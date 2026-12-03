"""CUI camera-owner ACK policy, synthetic only."""
import unittest
from satou.control.gesture_camera_dictation_cui import CameraDictationGate, MAX_PENDING_MS

class CameraDictationTests(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.gate = CameraDictationGate("pinky_only", "ring_only", self.lines.append)

    def hold(self):
        self.gate.observe("open_palm", 0)
        self.gate.observe("ring_only", 100)
        self.gate.observe("ring_only", 400)
        self.assertEqual(self.lines, ["[CUI-DICTATION] hold 1"])

    def test_release_pauses_until_matching_receipt(self):
        self.hold()
        self.gate.observe("open_palm", 1000)
        self.gate.observe("open_palm", 1120)
        self.assertEqual(self.lines[-1], "[CUI-DICTATION] release 1")
        self.assertTrue(self.gate.freeze)
        self.assertFalse(self.gate.acknowledge(2))
        self.gate.observe("pinky_only", 1400)
        self.assertTrue(self.gate.freeze)
        self.assertTrue(self.gate.acknowledge(1))
        self.assertFalse(self.gate.freeze)
        self.gate.observe("ring_only", 2000)
        self.assertEqual(len(self.lines), 2)

    def test_abort_after_release_sends_single_cancel(self):
        self.hold()
        self.gate.observe("open_palm", 1000)
        self.gate.observe("open_palm", 1120)
        self.gate.abort()
        self.gate.abort()
        self.assertEqual(self.lines.count("[CUI-DICTATION] cancel 1"), 1)
        self.assertTrue(self.gate.freeze)

    def test_early_denial_rearms_without_release(self):
        self.hold()
        self.assertTrue(self.gate.acknowledge(1))
        self.gate.observe("ring_only", 1000)
        self.assertEqual(len(self.lines), 1)

    def test_timeout_and_stale_ack(self):
        self.hold()
        self.assertTrue(self.gate.expired(400 + MAX_PENDING_MS))
        self.gate.acknowledge(1)
        self.gate.observe("open_palm", 100000)
        self.gate.observe("ring_only", 100100)
        self.gate.observe("ring_only", 100400)
        self.assertEqual(self.lines[-1], "[CUI-DICTATION] hold 2")
        self.assertFalse(self.gate.acknowledge(1))
        self.assertTrue(self.gate.freeze)

    def test_assistant_keeps_legacy_marker(self):
        self.gate.observe("open_palm", 0)
        self.gate.observe("pinky_only", 100)
        self.gate.observe("pinky_only", 400)
        self.assertEqual(self.lines, ["[C16-G23MIC] hold"])
        self.gate.abort()
        self.assertEqual(self.lines[-1], "[C16-G23MIC] cancel")

if __name__ == "__main__":
    unittest.main()
