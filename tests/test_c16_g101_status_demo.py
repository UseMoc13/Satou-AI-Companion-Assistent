"""G10.1 synthetic UI contract demo; all data generated in memory."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import unittest

from satou.control.gesture_status_demo_g101 import synthetic_statuses, main


class G101SyntheticStatusDemoTests(unittest.TestCase):
    def test_sequence_matches_expected_lifecycle(self):
        items = [json.loads(item) for item in synthetic_statuses()]
        self.assertEqual([x["phase"] for x in items],
                         ["prearm", "waiting_hand", "armed", "moving",
                          "paused", "armed", "stopped", "off"])

    def test_f12_then_cleanup_does_not_fake_early_camera_off(self):
        items = [json.loads(item) for item in synthetic_statuses()]
        self.assertEqual(items[-2]["reason"], "emergency_f12")
        self.assertTrue(items[-2]["camera_may_be_active"])
        self.assertFalse(items[-1]["camera_may_be_active"])

    def test_only_whitelisted_five_fields(self):
        allowed = {"phase", "reason", "ready_for_gesture",
                   "camera_may_be_active", "cursor_can_move_after_new_frame"}
        self.assertTrue(all(set(json.loads(item)) == allowed
                            for item in synthetic_statuses()))

    def test_sequence_is_deterministic_and_no_private_data(self):
        one, two = synthetic_statuses(), synthetic_statuses()
        self.assertEqual(one, two)
        self.assertNotIn("path", "".join(one))
        self.assertNotIn("landmark", "".join(one))
        self.assertNotIn("window_title", "".join(one))

    def test_cli_refuses_unknown_args(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--camera"]), 2)
        self.assertIn("Camera OFF", output.getvalue())

    def test_cli_emits_only_local_json_and_safe_summary(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--synthetic"]), 0)
        text = output.getvalue()
        self.assertIn('"phase":"moving"', text)
        self.assertIn('"phase":"off"', text)
        self.assertIn("cursor_moves=0; cloud=OFF", text)


if __name__ == "__main__":
    unittest.main()
