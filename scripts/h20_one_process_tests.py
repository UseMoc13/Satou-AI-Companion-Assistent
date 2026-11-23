"""H20: discover H14–H19 and H20 tests in ONE unittest process.

fnmatch does not support alternation for two-digit H20 and
H14–H19 patterns in one glob. Build a single TestSuite instead
of running both selections as separate subprocesses.
"""
from __future__ import annotations

import sys
import unittest


def assemble_suite() -> unittest.TestSuite:
    loader = unittest.TestLoader()
    earlier = loader.discover("tests", pattern="test_h1[456789]_*.py")
    current = loader.discover("tests", pattern="test_h20_*.py")
    return unittest.TestSuite((earlier, current))


def main():
    result = unittest.TextTestRunner(verbosity=1).run(assemble_suite())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
