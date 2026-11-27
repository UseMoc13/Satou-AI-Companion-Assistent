"""G23.3t: SetCursorPos rejection pauses ONLY native, consented Capri.

Offline synthetic gates: no OS cursor, camera, mic or cloud requests.
"""
import unittest
from unittest.mock import patch


class CursorOutputPauseTests(unittest.TestCase):
    def mapped_case(self, enabled):
        from test_c16_g193_mapping_runtime_optin import G193FakeInputGateTests
        case = G193FakeInputGateTests(
            "test_never_triggers_without_neutral_rearm")
        case.setUp()
        case.gate.external_handoff_enabled = enabled
        return case

    def legacy_case(self, enabled):
        from test_c16_g14_three_gesture_desktop import ThreeGesturePolicyTests
        case = ThreeGesturePolicyTests(
            "test_other_visible_poses_move_cursor_but_no_button_actions")
        case.setUp()
        case.gate.external_handoff_enabled = enabled
        return case

    def test_mapped_cursor_only_rejected_move_pauses_native(self):
        case = self.mapped_case(True)
        with patch.object(case.gate, "_move",
                          return_value="cursor_move_failed"):
            result = case.step("cursor_only", 100)
        self.assertEqual((result.state, result.reason),
                         ("paused", "cursor_output_blocked"))
        self.assertFalse(case.gate.finished)
        self.assertEqual(case.cursor.left_clicks, 0)

    def test_mapped_cursor_only_rejected_move_stops_legacy(self):
        case = self.mapped_case(False)
        with patch.object(case.gate, "_move",
                          return_value="cursor_move_failed"):
            result = case.step("cursor_only", 100)
        self.assertEqual(result.reason, "cursor_move_failed")
        self.assertTrue(case.gate.finished)

    def test_mapped_action_cursor_rejection_pauses_native(self):
        case = self.mapped_case(True)
        case.arm()
        # Shaka synthetic test is only a generic mapped desktop action,
        # NOT a claim that physical Shaka Hold-to-Talk works.
        with patch.object(case.gate, "_move",
                          return_value="cursor_move_failed"):
            result = case.step("shaka", 300)
        self.assertIn(result.reason,
                      ("mapped_requires_neutral", "cursor_output_blocked"))
        self.assertFalse(case.gate.finished)

    def test_legacy_movement_rejection_pauses_native(self):
        case = self.legacy_case(True)
        with patch.object(case.gate, "_move",
                          return_value="cursor_move_failed"):
            result = case.step("OTHER", 100)
        self.assertEqual((result.state, result.reason),
                         ("paused", "cursor_output_blocked"))
        self.assertFalse(case.gate.finished)

    def test_legacy_movement_rejection_stops_old_mode(self):
        case = self.legacy_case(False)
        with patch.object(case.gate, "_move",
                          return_value="cursor_move_failed"):
            result = case.step("OTHER", 100)
        self.assertEqual(result.reason, "cursor_move_failed")
        self.assertTrue(case.gate.finished)

    def test_f12_still_terminates_native(self):
        case = self.mapped_case(True)
        case.cursor.f12 = True
        result = case.step("cursor_only", 100)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(case.gate.finished)


if __name__ == "__main__":
    unittest.main()
