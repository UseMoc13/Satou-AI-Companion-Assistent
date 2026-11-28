"""G23.3z offline tests: never open webcam or touch the OS mouse."""
import unittest

from satou.control.gesture_handoff_diagnostic_g233z import (
    handoff_pulse, readback_relation, safe_clip_state,
)


class FakeCursor:
    def __init__(self, pos=(100, 100), clip="free"):
        self.pos = pos
        self.clip = clip

    def position(self):
        return self.pos

    def clip_state(self):
        return self.clip


class FailureCursor:
    def position(self):
        raise OSError("private path should not escape")

    def clip_state(self):
        raise OSError("private HWND should not escape")


class HandoffDiagnosticTests(unittest.TestCase):
    def test_movement_within_exact_six_pixel_limit(self):
        self.assertEqual(
            readback_relation(FakeCursor((106, 100)), (100, 100)),
            "match")

    def test_movement_beyond_six_pixel_limit(self):
        self.assertEqual(
            readback_relation(FakeCursor((107, 100)), (100, 100)),
            "diverged")

    def test_diagonal_limit_matches_gate_distance(self):
        self.assertEqual(
            readback_relation(FakeCursor((105, 105)), (100, 100)),
            "diverged")

    def test_missing_expected_origin_never_leaks_positions(self):
        self.assertEqual(readback_relation(FakeCursor(), None), "unknown")

    def test_malformed_position_fails_as_unknown(self):
        self.assertEqual(
            readback_relation(FakeCursor(("100", 100)), (100, 100)),
            "unknown")

    def test_untrusted_clip_state_is_not_forwarded(self):
        self.assertEqual(safe_clip_state(FakeCursor(clip="private-app")),
                         "unknown")

    def test_missing_clip_capability_is_unknown(self):
        self.assertEqual(safe_clip_state(object()), "unknown")

    def test_os_diagnostic_exceptions_not_forwarded(self):
        line = handoff_pulse("pointer_displacement", FailureCursor(),
                             (100, 100))
        self.assertEqual(line,
            "[C16-G23Z] reason=pointer_displacement clip=unknown "
            "readback=unknown")

    def test_valid_output_constrained_event_and_clip(self):
        self.assertEqual(handoff_pulse(
            "output_constrained", FakeCursor((125, 100), "limited"),
            (100, 100)),
            "[C16-G23Z] reason=output_constrained clip=limited "
            "readback=diverged")

    def test_reason_allowlist_protects_private_input(self):
        secret = "Discord private channel\\n token"
        line = handoff_pulse(secret, FakeCursor((100, 100)), (100, 100))
        self.assertEqual(line,
            "[C16-G23Z] reason=gate_handoff clip=free readback=match")
        self.assertNotIn(secret, line)


if __name__ == "__main__":
    unittest.main()
