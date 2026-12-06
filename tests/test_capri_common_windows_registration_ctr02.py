"""CTR-02 regression tests for owner-approved common Windows desktop apps."""
import unittest

from satou.tools.ciae_application_preview_h41 import app_candidate, normalize_name
from satou.tools.ciae_launch_list import RESERVED, validated
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_registered_window import parse


_DIGEST = "a" * 64


class CapriCommonWindowsRegistrationCtr02Tests(unittest.TestCase):
    def test_common_windows_apps_are_not_reserved(self):
        for name in ("notepad", "calculator", "paint"):
            with self.subTest(name=name):
                self.assertNotIn(name, RESERVED)

    def test_registry_executable_aliases_normalize_to_supported_names(self):
        self.assertEqual(normalize_name("Notepad.exe"), "notepad")
        self.assertEqual(normalize_name("calc.exe"), "calculator")
        self.assertEqual(normalize_name("mspaint.exe"), "paint")
        self.assertEqual(app_candidate("mspaint.exe", r"C:\\Windows\\System32\\mspaint.exe", "hklm_app_paths").name, "paint")

    def test_owner_validated_launch_entries_accept_common_apps(self):
        cases = (
            ("notepad", r"C:\\Windows\\System32\\notepad.exe"),
            ("calculator", r"C:\\Windows\\System32\\calc.exe"),
            ("paint", r"C:\\Windows\\System32\\mspaint.exe"),
        )
        for name, executable in cases:
            with self.subTest(name=name):
                row = {
                    "name": name,
                    "kind": "app",
                    "target": executable,
                    "digest": "h41-explicit-v1:" + _DIGEST,
                    "windowTarget": executable,
                    "windowDigest": "h41-explicit-v1:" + _DIGEST,
                }
                self.assertEqual(validated(row).name, name)

    def test_window_commands_resolve_common_apps(self):
        self.assertEqual(parse("minimize Notepad"), ("minimize", "notepad"))
        self.assertEqual(parse("maximize kalkulator"), ("maximize", "calculator"))
        self.assertEqual(parse("restore Paint"), ("restore", "paint"))
        self.assertEqual(launch_target("Buka mspaint"), "paint")

    def test_protected_shell_targets_remain_denied(self):
        self.assertIsNone(parse("minimize File Explorer"))
        self.assertIsNone(parse("maximize Explorer"))
        self.assertIsNone(parse("restore cmd"))
        with self.assertRaises(ValueError):
            validated({
                "name": "explorer",
                "kind": "app",
                "target": r"C:\\Windows\\explorer.exe",
                "digest": "h41-explicit-v1:" + _DIGEST,
            })


if __name__ == "__main__":
    unittest.main()
