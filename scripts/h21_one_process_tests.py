"""Discover H14 through H21 fast tests in one unittest process."""
from __future__ import annotations

import unittest

from scripts.h20_one_process_tests import assemble_suite


def main() -> int:
    h21 = unittest.defaultTestLoader.discover("tests", pattern="test_h21_*.py")
    suite = unittest.TestSuite((assemble_suite(), h21))
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
