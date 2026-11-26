"""Synthetic benchmarking contract, no webcam or cursor access."""
import io
import math
import unittest
from contextlib import redirect_stdout

from satou.control.gesture_motion_benchmark_g8 import (
    benchmark_synthetic, main,
)


class SyntheticBenchmarkTests(unittest.TestCase):
    def test_deterministic_report(self):
        self.assertEqual(benchmark_synthetic(), benchmark_synthetic())

    def test_noise_reduction_measured(self):
        report = benchmark_synthetic()
        self.assertEqual(report.samples, 180)
        self.assertLess(report.smooth_still_rms_px,
                        report.raw_still_rms_px)

    def test_motion_lag_is_bounded_on_synthetic_trace(self):
        report = benchmark_synthetic()
        self.assertTrue(math.isfinite(report.motion_final_lag_px))
        self.assertGreaterEqual(report.motion_final_lag_px, 0)
        self.assertLess(report.motion_final_lag_px, 200)

    def test_cli_requires_exact_synthetic_flag(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--live"]), 2)
        self.assertIn("Camera OFF", output.getvalue())

    def test_cli_output_sanitized_and_move_free(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--synthetic"]), 0)
        value = output.getvalue()
        self.assertIn("synthetic_only", value)
        self.assertIn("cursor_moves=0", value)
        self.assertIn("camera=OFF", value)
        self.assertNotIn("cursor_location=", value)


if __name__ == "__main__":
    unittest.main()
