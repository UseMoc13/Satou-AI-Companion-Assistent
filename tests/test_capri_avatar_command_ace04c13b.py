import unittest
from satou.voice.capri_local_tool_routing_h36c7b import result_feedback
from satou.tools.ciae_action_feedback import app_phrases, CACHEABLE


class UnifiedFeedbackTests(unittest.TestCase):
    def test_same_acknowledgement(self):
        message = app_phrases("Notepad", "verified")[0]
        self.assertEqual(result_feedback("agent_desktop_launch", message, reason="verified"),
                         (message, message))

    def test_private_detail(self):
        detail = "private text fixture"
        display, spoken = result_feedback("agent_desktop_read_notepad", detail, reason="verified")
        self.assertEqual(display, spoken + "\n\n" + detail)
        self.assertNotIn(detail, spoken)

    def test_failure(self):
        display, spoken = result_feedback("agent_desktop_registered_launch", "target unavailable", ok=False, reason="timeout")
        self.assertIn("belum berhasil", spoken)
        self.assertTrue(display.startswith(spoken))
        self.assertIn(spoken, CACHEABLE)

    def test_unverified(self):
        display, spoken = result_feedback("agent_desktop_launch", "Permintaan sudah terkirim.", reason="unverified")
        self.assertIn("belum bisa kupastikan", spoken)
        self.assertTrue(display.startswith(spoken))

    def test_sequence(self):
        display, spoken = result_feedback("agent_desktop_task_plan", "step details", reason="verified")
        self.assertEqual(spoken, "Semua langkah sudah terverifikasi.")
        self.assertEqual(display, spoken + "\n\nstep details")
