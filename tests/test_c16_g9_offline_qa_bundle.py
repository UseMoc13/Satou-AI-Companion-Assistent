"""G9 allowlisted offline QA runner contract; never starts a camera."""
import io
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
import unittest

from satou.control.gesture_qa_bundle_g9 import (
    OFFLINE_SUITES, EXPECTED_TOTAL, main,
)


class OfflineQATests(unittest.TestCase):
    def test_counts_are_fixed_and_consistent(self):
        actual = sum(n for _, n in OFFLINE_SUITES)
        self.assertEqual(EXPECTED_TOTAL, 1228,
                         f"QA runner total differs: EXPECTED_TOTAL={EXPECTED_TOTAL}; expected=1228")
        self.assertEqual(actual, 1228,
                         f"QA suite sum differs: actual={actual}; expected=1228")
        self.assertEqual(EXPECTED_TOTAL, actual)

    def test_suite_names_are_unique_exact_python_files(self):
        names = [name for name, _ in OFFLINE_SUITES]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(name.startswith("test_c16_")
                            and name.endswith(".py")
                            and "/" not in name and "\\" not in name
                            for name in names))

    def test_wrong_flag_never_attempts_discovery(self):
        output = io.StringIO()
        with patch("unittest.TestLoader.discover",
                   side_effect=AssertionError("discovery called")), \
             redirect_stdout(output):
            self.assertEqual(main(["--live"]), 2)
        self.assertIn("No camera or native input", output.getvalue())

    def test_missing_test_directory_fails_closed(self):
        output = io.StringIO()
        with patch.object(Path, "is_dir", return_value=False), \
             patch("unittest.TestLoader.discover",
                   side_effect=AssertionError("discovery called")), \
             redirect_stdout(output):
            self.assertEqual(main(["--offline"]), 1)
        self.assertIn("tests_directory_missing", output.getvalue())


if __name__ == "__main__":
    unittest.main()
