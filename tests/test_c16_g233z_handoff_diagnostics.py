"""G23.3z offline-only tests: strictly bounded Win32 status categories."""
import unittest

from satou.control.gesture_handoff_diagnostics_g233z import (
    CAUSES, CLIP_STATES, classify_clip_rect, handoff_pulse,
)


class HandoffDiagnosticTests(unittest.TestCase):
    def test_full_virtual_desktop(self):
        self.assertEqual(
            classify_clip_rect((0, 0, 1920, 1080),
                               (0, 0, 1920, 1080)), "full")

    def test_virtual_desktop_contained_in_larger_clip(self):
        self.assertEqual(
            classify_clip_rect((-2000, -2000, 3000, 3000),
                               (-1920, 0, 1920, 1080)), "full")

    def test_restricted_clip(self):
        self.assertEqual(
            classify_clip_rect((50, 50, 800, 600),
                               (0, 0, 1920, 1080)), "restricted")

    def test_multimonitor_negative_origin(self):
        self.assertEqual(
            classify_clip_rect((-1920, 0, 1920, 1080),
                               (-1920, 0, 3840, 1080)), "restricted")

    def test_invalid_clip_and_virtual_metrics_unknown(self):
        self.assertEqual(classify_clip_rect((1, 2, 1, 3),
                                            (0, 0, 1920, 1080)), "unknown")
        self.assertEqual(classify_clip_rect((0, 0, 1920, 1080),
                                            (0, 0, 0, 1080)), "unknown")

    def test_rejects_non_builtin_int_and_wrong_shapes(self):
        self.assertEqual(classify_clip_rect((True, 0, 20, 20),
                                            (0, 0, 20, 20)), "unknown")
        self.assertEqual(classify_clip_rect([0, 0, 20, 20],
                                            (0, 0, 20, 20)), "unknown")

    def test_physical_button_pulse(self):
        self.assertEqual(
            handoff_pulse("physical_button", "full", 1),
            "[C16-G23Z] cause=physical_button clip=full count=1")

    def test_restricted_output_pulse(self):
        self.assertEqual(
            handoff_pulse("output_constrained", "restricted", 24),
            "[C16-G23Z] cause=output_constrained clip=restricted count=24")

    def test_all_causes_are_allowlisted(self):
        for cause in CAUSES:
            self.assertIsNotNone(handoff_pulse(cause, "unknown", 1))
        self.assertEqual(CLIP_STATES, frozenset(("full", "restricted", "unknown")))

    def test_refuses_sensitive_string_instead_of_echoing_it(self):
        secret = "Discord private chat\\nHWND:12345"
        self.assertIsNone(handoff_pulse(secret, "full", 1))
        self.assertIsNone(handoff_pulse("physical_button", secret, 1))
        self.assertIsNone(handoff_pulse("physical_button", "unknown", True))

    def test_count_bounds(self):
        self.assertIsNone(handoff_pulse("gate_handoff", "full", 0))
        self.assertIsNone(handoff_pulse("gate_handoff", "full", 1000000))
        self.assertIsNotNone(handoff_pulse("gate_handoff", "full", 999999))


if __name__ == "__main__":
    unittest.main()
