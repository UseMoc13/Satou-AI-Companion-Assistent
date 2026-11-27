"""G23.3s synthetic status breadcrumb safety checks (no Windows/camera)."""
import unittest
from satou.control.gesture_failure_breadcrumb_g233s import failure_breadcrumb


class DiscordExitAuditTests(unittest.TestCase):
    def test_input_gate_runtime_error(self):
        self.assertEqual(failure_breadcrumb("input_gate", RuntimeError("secret")),
                         "[C16-G23S] failure phase=input_gate kind=runtime")

    def test_preview_io_error(self):
        self.assertEqual(failure_breadcrumb("preview", OSError("private path")),
                         "[C16-G23S] failure phase=preview kind=io")

    def test_inference_type_error(self):
        self.assertEqual(failure_breadcrumb("inference", TypeError("raw frame")),
                         "[C16-G23S] failure phase=inference kind=value")

    def test_untrusted_phase_fails_to_fixed_label(self):
        self.assertEqual(failure_breadcrumb("Discord\nsecret", Exception("x")),
                         "[C16-G23S] failure phase=preparing kind=other")

    def test_nonstring_stage_fails_closed(self):
        self.assertEqual(failure_breadcrumb(None, ValueError("frames")),
                         "[C16-G23S] failure phase=preparing kind=value")

    def test_never_reports_exception_text(self):
        secret = "NOT_FOR_LOGGING"
        for err in (RuntimeError(secret), OSError(secret),
                    TypeError(secret), PermissionError(secret),
                    Exception(secret)):
            self.assertNotIn(secret, failure_breadcrumb("owner_loop", err))


if __name__ == "__main__":
    unittest.main()
