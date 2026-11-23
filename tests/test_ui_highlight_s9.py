"""S9 UIA v1.2: visual preview is consented, read-only and geometry-bounded."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.ui_accessibility import UIAccessibilityError, UIElement
from satou.tools.ui_highlight import (
    rank_ui_matches, visible_primary_boxes, find_and_highlight_ui,
)


class MatchingTests(unittest.TestCase):
    def test_exact_and_interactive_before_incidental_text(self):
        items = [
            UIElement("text", "Search Satou", (0, 0, 200, 40)),
            UIElement("listitem", "Satou", (0, 70, 200, 90)),
            UIElement("text", "Satou", (0, 100, 200, 120)),
            UIElement("button", "Satou Settings", (0, 130, 200, 150)),
        ]
        found = rank_ui_matches(items, "Satou")
        self.assertEqual([x.role for x in found],
                         ["listitem", "text", "button", "text"])

    def test_duplicates_removed_but_distinct_controls_preserved(self):
        a = UIElement("button", "Open", (10, 10, 100, 50))
        b = UIElement("button", "Open", (10, 60, 100, 100))
        self.assertEqual(rank_ui_matches([a, a, b], "Open"), [a, b])

    def test_clip_offscreen_rectangles_and_invalid_dimensions(self):
        a = UIElement("listitem", "Folder", (-40, -50, 30, 40))
        b = UIElement("listitem", "Other screen", (-300, 10, -10, 60))
        self.assertEqual(
            visible_primary_boxes([a, b], 500, 400),
            [UIElement("listitem", "Folder", (0, 0, 30, 40))]
        )
        with self.assertRaises(ValueError):
            visible_primary_boxes([a], 20000, 20000)

    def test_flags_prevent_any_inspection_or_capture(self):
        with patch("satou.tools.ui_highlight.inspect_ui_under_cursor") as scan:
            with self.assertRaises(UIAccessibilityError):
                find_and_highlight_ui("Folder", ui_enabled=False, capture_enabled=True)
            with self.assertRaises(UIAccessibilityError):
                find_and_highlight_ui("Folder", ui_enabled=True, capture_enabled=False)
            scan.assert_not_called()

    def test_approved_search_ranks_full_inventory_before_screenshot(self):
        # The relevant element is after the first 15 Explorer labels.
        items = [UIElement("text", f"unrelated {i}", (10, i + 2, 50, i + 20))
                 for i in range(25)]
        items.append(UIElement("listitem", "Target Folder", (20, 50, 160, 80)))
        sample = MagicMock()
        sample.width, sample.height = 1920, 1080
        sample.__enter__.return_value = sample
        stats = {"nodes": 140, "truncated": False}
        with patch("satou.tools.ui_highlight.sys.platform", "win32"), \
             patch("satou.tools.ui_highlight.inspect_ui_under_cursor",
                   return_value=(items, stats)) as scan, \
             patch("PIL.ImageGrab.grab", return_value=sample) as grab, \
             patch("satou.tools.ui_highlight.show_ui_preview") as preview:
            found, _ = find_and_highlight_ui(
                "Target", ui_enabled=True, capture_enabled=True
            )
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].name, "Target Folder")
        scan.assert_called_once_with(
            None, enabled=True, max_nodes=240, max_depth=7, max_results=240
        )
        grab.assert_called_once_with(all_screens=False)
        preview.assert_called_once()

    def test_no_matching_ui_never_takes_screenshot(self):
        with patch("satou.tools.ui_highlight.sys.platform", "win32"), \
             patch("satou.tools.ui_highlight.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 5, "truncated": False})), \
             patch("PIL.ImageGrab.grab") as grab:
            result, _ = find_and_highlight_ui(
                "Folder", ui_enabled=True, capture_enabled=True
            )
        self.assertEqual(result, [])
        grab.assert_not_called()

    def test_disabled_preview_does_not_capture_screen(self):
        items = [UIElement("button", "Save", (10, 20, 100, 50))]
        with patch("satou.tools.ui_highlight.sys.platform", "win32"), \
             patch("satou.tools.ui_highlight.inspect_ui_under_cursor",
                   return_value=(items, {"nodes": 3, "truncated": False})), \
             patch("PIL.ImageGrab.grab") as grab:
            found, _ = find_and_highlight_ui(
                "Save", ui_enabled=True, capture_enabled=True, preview=False
            )
        self.assertEqual(found, items)
        grab.assert_not_called()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            screen_capture_enabled=True, window_inspection_enabled=True
        ))

    def test_denial_prevents_ui_and_screenshot(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="ya"), \
             patch("satou.tools.ui_highlight.find_and_highlight_ui") as run:
            self.assertTrue(handle_command('/screen ui-highlight "Folder"', self.ai))
        run.assert_not_called()

    def test_flags_prevent_permission_prompt(self):
        from satou.cli import handle_command
        self.ai.settings.screen_capture_enabled = False
        with patch("builtins.input", side_effect=AssertionError("Unexpected prompt")), \
             patch("satou.tools.ui_highlight.find_and_highlight_ui") as run:
            self.assertTrue(handle_command('/screen ui-highlight "Folder"', self.ai))
        run.assert_not_called()

    def test_approved_search_only_once(self):
        from satou.cli import handle_command
        stats = {"nodes": 30, "truncated": False}
        matches = [UIElement("listitem", "Folder", (20, 40, 100, 70))]
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.ui_highlight.find_and_highlight_ui",
                   return_value=(matches, stats)) as run:
            self.assertTrue(handle_command('/screen ui-highlight "Folder"', self.ai))
        run.assert_called_once_with(
            "Folder", ui_enabled=True, capture_enabled=True
        )


if __name__ == "__main__":
    unittest.main()
