"""Offline mock tests for opt-in read-only cursor sampling; no device access."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from satou.control.gesture_cursor_drift_g6_3b42 import (
    DriftSummary, SAMPLES, run_readonly, summarize_positions, main,
)


class FakeReader:
    def __init__(self, positions):
        self.positions = iter(positions)
        self.count = 0

    def position(self):
        self.count += 1
        return next(self.positions)


class ReadOnlyDriftTests(unittest.TestCase):
    def test_static_samples_below_threshold(self):
        r = summarize_positions([(500, 400)] * 25)
        self.assertEqual(r, DriftSummary("ok", "0-2px", False, 25))

    def test_six_px_and_over_threshold_are_distinct(self):
        self.assertEqual(summarize_positions([(500, 400), (506, 400)]).bucket,
                         "3-6px")
        r = summarize_positions([(500, 400), (507, 400)])
        self.assertEqual(r.bucket, "7-15px")
        self.assertTrue(r.crossed_six_px)

    def test_large_startup_drift_reports_bucket_not_coordinates(self):
        r = summarize_positions([(500, 400), (520, 420)])
        self.assertEqual(r.bucket, "over-15px")
        self.assertNotIn("500", str(r))
        self.assertNotIn("520", str(r))

    def test_bad_position_fails_closed(self):
        self.assertEqual(summarize_positions([(1, 2), (True, 0)]).status,
                         "invalid")
        self.assertEqual(summarize_positions([]).status, "invalid")

    def test_denial_never_constructs_reader(self):
        def deny_reader():
            raise AssertionError("read must never occur")
        self.assertEqual(run_readonly(approved=False,
                                     reader_factory=deny_reader).status,
                         "denied")

    def test_authorized_reader_is_read_only_and_bounded(self):
        reader = FakeReader([(500, 400)] * SAMPLES)
        result = run_readonly(approved=True, reader_factory=lambda: reader,
                              sleeper=lambda _: None)
        self.assertEqual(result.status, "ok")
        self.assertEqual(reader.count, SAMPLES)
        self.assertEqual(result.sample_count, SAMPLES)
        self.assertFalse(hasattr(reader, "move"))

    def test_reader_failure_is_sanitized(self):
        class Broken:
            def position(self):
                raise OSError("PRIVATE CURSOR DATA")
        result = run_readonly(approved=True, reader_factory=Broken,
                              sleeper=lambda _: None)
        self.assertEqual(result.status, "unavailable")
        self.assertNotIn("PRIVATE", str(result))

    def test_cli_rejects_wrong_flags_without_reader(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["--unknown"])
        self.assertEqual(code, 2)
        self.assertIn("No cursor or camera accessed", output.getvalue())

    def test_cli_wrong_consent_never_reads_device(self):
        out = io.StringIO()
        with patch("builtins.input", return_value="NO"), redirect_stdout(out):
            self.assertEqual(main(["--inspect-cursor"]), 1)
        self.assertIn("Cancelled", out.getvalue())

    def test_cli_exact_consent_runs_once_with_sanitized_summary(self):
        out = io.StringIO()
        fake = DriftSummary("ok", "7-15px", True, SAMPLES)
        with patch("builtins.input", return_value="IZINKAN DIAGNOSTIK KURSOR READ ONLY"), \
             patch("satou.control.gesture_cursor_drift_g6_3b42.run_readonly",
                   return_value=fake) as runner, redirect_stdout(out):
            self.assertEqual(main(["--inspect-cursor"]), 0)
        runner.assert_called_once_with(approved=True)
        self.assertIn("drift=7-15px", out.getvalue())
        self.assertIn("moves=0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
