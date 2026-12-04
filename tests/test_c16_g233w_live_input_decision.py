"""G23.3w offline tests for live gate decisions and safe labels."""
import unittest
from satou.control.gesture_live_gate_pulse_g233w import (
    gate_outcome, mapping_mode, gate_pulse,
)
from test_c16_g193_mapping_runtime_optin import profile


class LiveInputAuditTests(unittest.TestCase):
    def setUp(self):
        self.mapping = profile(
            index_only={"Enabled": True, "ActionId": "cursor_move",
                        "MoveCursor": True},
            middle_only={"Enabled": False, "ActionId": "none"})

    def test_cursor_move_mapping_shown(self):
        self.assertEqual(mapping_mode(self.mapping, "index_only"), "move")

    def test_disabled_mapping_shown(self):
        self.assertEqual(mapping_mode(self.mapping, "middle_only"), "off")

    def test_open_palm_is_not_cursor_move(self):
        self.assertEqual(mapping_mode(self.mapping, "open_palm"), "pause")

    def test_legacy_label_when_unmapped(self):
        self.assertEqual(mapping_mode(None, "index_only"), "legacy")

    def test_unarmed_mapping_is_distinguishable(self):
        self.assertEqual(gate_outcome("mapped_requires_neutral", "paused"),
                         "rearm")

    def test_no_hand_is_distinguishable(self):
        self.assertEqual(gate_outcome("no_hand_no_interaction", "paused"),
                         "no_hand")

    def test_cursor_rejection_is_distinguishable(self):
        self.assertEqual(gate_outcome("cursor_output_constrained", "paused"),
                         "blocked")

    def test_gap_is_distinguishable_from_mapping_disabled(self):
        self.assertEqual(gate_outcome("tracking_gap", "paused"), "tracking")
        self.assertEqual(gate_outcome("mapping_pose_disabled", "paused"),
                         "disabled")

    def test_pulse_fixed_schema_and_count(self):
        result = gate_pulse("index_only", "mapped_cursor_only", "moving",
                            True, False, 123, self.mapping)
        self.assertEqual(result,
            "[C16-G23W] pose=index_only mode=move gate=moving "
            "ready=1 rearm=0 moves=123")

    def test_rearm_suppression_shows_observed_cursor_pose(self):
        # Gate receives no hand for safety; camera still sees index_only.
        line = gate_pulse(
            "neutral_none", "no_hand_no_interaction", "paused",
            False, True, 374, self.mapping,
            observed_pose="index_only", handoff_suppressed=True)
        self.assertEqual(line,
            "[C16-G23W] pose=index_only mode=move gate=handoff "
            "ready=0 rearm=1 moves=374")

    def test_handoff_label_requires_real_rearm(self):
        # An unrelated suppressed pose cannot forge a handoff status.
        line = gate_pulse(
            "neutral_none", "no_hand_no_interaction", "paused",
            False, False, 11, self.mapping,
            observed_pose="index_only", handoff_suppressed=True)
        self.assertEqual(line,
            "[C16-G23W] pose=neutral_none mode=pause gate=no_hand "
            "ready=0 rearm=0 moves=11")

    def test_untrusted_observed_pose_never_leaks(self):
        secret = "Discord/private\\n<window>"
        line = gate_pulse(
            "neutral_none", "no_hand_no_interaction", "paused",
            False, True, 8, self.mapping,
            observed_pose=secret, handoff_suppressed=True)
        self.assertEqual(line,
            "[C16-G23W] pose=neutral_none mode=pause gate=handoff "
            "ready=0 rearm=1 moves=8")
        self.assertNotIn(secret, line)

    def test_pulse_does_not_emit_invalid_sensitive_strings(self):
        private = "Discord:private-window\nsecret"
        result = gate_pulse(private, private, private,
                            "yes", 1, -100, self.mapping)
        self.assertEqual(result,
            "[C16-G23W] pose=neutral_none mode=pause gate=other "
            "ready=0 rearm=0 moves=0")
        self.assertNotIn(private, result)


if __name__ == "__main__":
    unittest.main()
