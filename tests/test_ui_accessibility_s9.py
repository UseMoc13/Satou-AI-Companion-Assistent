"""S9 UI Accessibility: exact consent gates, validation and read-only results."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.ui_accessibility import (
    UIElement, UIAccessibilityError, inspect_ui_under_cursor,
    validate_ui_query, _match,
)


class UISearchTests(unittest.TestCase):
    def test_ui_module_source_compiles_without_literal_escape_errors(self):
        # Regression: a literal backslash-n used in the bounds condition
        # caused SyntaxError and prevented both CLI and tests from loading.
        import ast
        from pathlib import Path
        source = Path(__file__).resolve().parents[1] / "satou" / "tools" / "ui_accessibility.py"
        ast.parse(source.read_text(encoding="utf-8"), filename=str(source))

    def test_query_bounds(self):
        for query in ("", "x", "a" * 81, "bad\x00query"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                validate_ui_query(query)

    def test_disabled_does_not_access_mouse_or_windows(self):
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle") as target:
            with self.assertRaises(UIAccessibilityError):
                inspect_ui_under_cursor("Save", enabled=False)
            target.assert_not_called()

    def test_other_operating_system_is_rejected(self):
        with patch("satou.tools.ui_accessibility.sys.platform", "linux"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle") as target:
            with self.assertRaises(UIAccessibilityError):
                inspect_ui_under_cursor("Save", enabled=True)
            target.assert_not_called()

    def test_search_case_insensitive_with_bounded_output(self):
        elements = [
            UIElement("button", "Save As", (10, 20, 90, 44)),
            UIElement("text", "Saving", (10, 60, 90, 90)),
            UIElement("button", "Save", (10, 100, 90, 140)),
        ]
        found = _match(elements, "save", max_results=1)
        self.assertEqual(found, [elements[0]])

    def test_uia_traversal_never_reads_edit_value_or_invokes_controls(self):
        import sys
        from unittest.mock import MagicMock
        from satou.tools.ui_accessibility import inspect_ui_under_cursor

        def node(role, name, children=()):
            obj = MagicMock()
            obj.element_info.control_type = role
            obj.element_info.name = name
            obj.children.return_value = list(children)
            obj.rectangle.return_value = SimpleNamespace(
                left=10, top=20, right=80, bottom=50
            )
            return obj

        edit = node("Edit", "private typed content")
        button = node("Button", "Save")
        root = node("Window", "Example", [edit, button])
        fake = MagicMock()
        fake.Desktop.return_value.window.return_value.wrapper_object.return_value = root
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle", return_value=123), \
             patch.dict(sys.modules, {"pywinauto": fake}):
            matches, stats = inspect_ui_under_cursor("Save", enabled=True)
        self.assertEqual([m.name for m in matches], ["Save"])
        self.assertEqual(stats["nodes"], 3)
        self.assertNotIn("private", str(matches))
        edit.get_value.assert_not_called()
        button.click_input.assert_not_called()
        button.invoke.assert_not_called()

    def test_pinned_handle_never_resamples_cursor(self):
        import sys
        from unittest.mock import MagicMock
        node = MagicMock()
        node.element_info.control_type = "Button"
        node.element_info.name = "Save"
        node.children.return_value = []
        node.rectangle.return_value = SimpleNamespace(
            left=10, top=20, right=100, bottom=50
        )
        fake = MagicMock()
        fake.Desktop.return_value.window.return_value.wrapper_object.return_value = node
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle") as cursor, \
             patch.dict(sys.modules, {"pywinauto": fake}):
            found, stats = inspect_ui_under_cursor(
                "Save", enabled=True, root_handle=987
            )
        cursor.assert_not_called()
        fake.Desktop.return_value.window.assert_called_once_with(handle=987)
        self.assertEqual(len(found), 1)

    def test_invalid_pinned_handle_fails_without_any_cursor_read(self):
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle") as cursor:
            for bad in (0, -12, True, "123"):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    inspect_ui_under_cursor("Save", enabled=True, root_handle=bad)
        cursor.assert_not_called()

    def test_inspect_searchless_returns_bounded_labels(self):
        import sys
        from unittest.mock import MagicMock
        root = MagicMock()
        root.element_info.control_type = "ListItem"
        root.element_info.name = "Project Folder"
        root.children.return_value = []
        root.rectangle.return_value = SimpleNamespace(
            left=10, top=20, right=90, bottom=60
        )
        fake = MagicMock()
        fake.Desktop.return_value.window.return_value.wrapper_object.return_value = root
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle", return_value=123), \
             patch.dict(sys.modules, {"pywinauto": fake}):
            found, stats = inspect_ui_under_cursor(None, enabled=True)
        self.assertEqual([x.name for x in found], ["Project Folder"])
        self.assertEqual(stats["labeled"], 1)

    def test_invalid_limits_do_not_inspect_target(self):
        with patch("satou.tools.ui_accessibility.sys.platform", "win32"), \
             patch("satou.tools.ui_accessibility._cursor_root_handle") as target:
            with self.assertRaises(ValueError):
                inspect_ui_under_cursor("Save", enabled=True, max_nodes=9999)
            target.assert_not_called()


class UICliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(window_inspection_enabled=True))

    def test_disabled_skips_approval_and_scanning(self):
        from satou.cli import handle_command
        self.ai.settings.window_inspection_enabled = False
        with patch("builtins.input", side_effect=AssertionError("no prompt")), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor") as scan:
            self.assertTrue(handle_command('/screen ui-find "Save"', self.ai))
            scan.assert_not_called()

    def test_denials_never_scan(self):
        from satou.cli import handle_command
        for answer in ("", "ya", "tidak"):
            with self.subTest(answer=answer), \
                 patch("builtins.input", return_value=answer), \
                 patch("satou.tools.ui_accessibility.inspect_ui_under_cursor") as scan:
                self.assertTrue(handle_command("/screen ui-find Save", self.ai))
                scan.assert_not_called()

    def test_invalid_term_never_requests_approval(self):
        from satou.cli import handle_command
        with patch("builtins.input", side_effect=AssertionError("no prompt")), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor") as scan:
            self.assertTrue(handle_command("/screen ui-find x", self.ai))
            scan.assert_not_called()

    def test_inspect_denied_never_reads_ui(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor") as scan:
            self.assertTrue(handle_command("/screen ui-inspect", self.ai))
            scan.assert_not_called()

    def test_inspect_disabled_never_prompts(self):
        from satou.cli import handle_command
        self.ai.settings.window_inspection_enabled = False
        with patch("builtins.input", side_effect=AssertionError("no prompt")), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor") as scan:
            self.assertTrue(handle_command("/screen ui-inspect", self.ai))
            scan.assert_not_called()

    def test_inspect_authorized_reads_labels_once(self):
        from satou.cli import handle_command
        elements = [UIElement("listitem", "Satou-AI-Companion-Assistent", (5, 5, 90, 30))]
        stats = {"nodes": 30, "labeled": 15, "truncated": False, "elapsed": 0.1}
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor",
                   return_value=(elements, stats)) as scan:
            self.assertTrue(handle_command("/screen ui-inspect", self.ai))
            scan.assert_called_once_with(None, enabled=True)

    def test_approved_scan_only_once(self):
        from satou.cli import handle_command
        results = [UIElement("button", "Save", (10, 20, 90, 44))]
        stats = {"nodes": 12, "results": 1, "truncated": False, "elapsed": 0.2}
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.ui_accessibility.inspect_ui_under_cursor",
                   return_value=(results, stats)) as scan:
            self.assertTrue(handle_command('/screen ui-find "Save"', self.ai))
            scan.assert_called_once_with("Save", enabled=True)


if __name__ == "__main__":
    unittest.main()
