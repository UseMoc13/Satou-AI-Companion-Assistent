"""S9.3-A: window inventory and terminal privacy gates; no real Windows scan."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.window_inventory import (
    WindowEntry, WindowInventoryError, enumerate_desktop_windows, format_window_report,
)


class WindowInventoryTests(unittest.TestCase):
    def test_disabled_never_imports_win32(self):
        with patch("satou.tools.window_inventory.sys.platform", "win32"):
            with self.assertRaisesRegex(WindowInventoryError, "nonaktif"):
                enumerate_desktop_windows(enabled=False)

    def test_unsupported_os_fails_closed(self):
        with patch("satou.tools.window_inventory.sys.platform", "linux"):
            with self.assertRaisesRegex(WindowInventoryError, "Windows"):
                enumerate_desktop_windows(enabled=True)

    def test_invalid_limit_fails_before_native_calls(self):
        with patch("satou.tools.window_inventory.sys.platform", "win32"):
            with self.assertRaisesRegex(ValueError, "1..80"):
                enumerate_desktop_windows(enabled=True, max_windows=0)

    def test_titles_hidden_by_default_even_if_supplied(self):
        example = [WindowEntry(process="firefox.exe", focused=True,
                               minimized=False, title_present=True,
                               title="Private banking account")]
        output = format_window_report(example)
        self.assertEqual(output, ["firefox.exe [foreground]"])
        self.assertNotIn("Private", str(output))

    def test_titles_only_shown_when_explicit(self):
        example = [WindowEntry(process="powershell.exe", focused=False,
                               minimized=True, title_present=True, title="Local debug")]
        self.assertEqual(format_window_report(example, include_titles=True),
                         ["powershell.exe [minimized] | title: Local debug"])

    def test_report_is_bounded(self):
        many = [WindowEntry(process="demo.exe", focused=False,
                            minimized=False, title_present=True) for _ in range(100)]
        self.assertEqual(len(format_window_report(many)), 80)


class WindowCliTests(unittest.TestCase):
    def test_disabled_does_not_prompt_or_enumerate(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(window_inspection_enabled=False))
        with patch("builtins.input", side_effect=AssertionError("No prompt")):
            with patch("satou.tools.window_inventory.enumerate_desktop_windows") as backend:
                self.assertTrue(handle_command("/screen windows", ai))
        backend.assert_not_called()

    def test_denial_and_lowercase_never_enumerate(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(window_inspection_enabled=True))
        for value in ("tidak", "ya", ""):
            with self.subTest(value=value):
                with patch("builtins.input", return_value=value):
                    with patch("satou.tools.window_inventory.enumerate_desktop_windows") as backend:
                        self.assertTrue(handle_command("/screen windows titles", ai))
                backend.assert_not_called()

    def test_default_approved_scan_has_no_titles(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(window_inspection_enabled=True))
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.window_inventory.enumerate_desktop_windows", return_value=[]) as backend:
                self.assertTrue(handle_command("/screen windows", ai))
        backend.assert_called_once_with(enabled=True, include_titles=False)

    def test_title_scan_requires_distinct_explicit_command_and_approval(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(window_inspection_enabled=True))
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.window_inventory.enumerate_desktop_windows", return_value=[]) as backend:
                self.assertTrue(handle_command("/screen windows titles", ai))
        backend.assert_called_once_with(enabled=True, include_titles=True)


if __name__ == "__main__":
    unittest.main()
