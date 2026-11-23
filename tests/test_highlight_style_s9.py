"""S9 preview styling regression: safe .env colors and visible numbered badges."""
import unittest
from unittest.mock import MagicMock, patch

from satou.tools.highlight_style import (
    HighlightStyle, draw_numbered_highlight, load_highlight_style,
)


class HighlightStyleTests(unittest.TestCase):
    def test_defaults_without_env(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(load_highlight_style(), HighlightStyle())

    def test_custom_hex_colors_and_width(self):
        values = {
            "SATOU_SCREEN_HIGHLIGHT_COLOR": "#ff8800",
            "SATOU_SCREEN_HIGHLIGHT_BADGE_BG": "#112233",
            "SATOU_SCREEN_HIGHLIGHT_BADGE_TEXT": "#fefefe",
            "SATOU_SCREEN_HIGHLIGHT_WIDTH": "5",
        }
        with patch.dict("os.environ", values):
            self.assertEqual(
                load_highlight_style(),
                HighlightStyle("#FF8800", "#112233", "#FEFEFE", 5)
            )

    def test_malformed_env_values_use_safe_defaults(self):
        values = {
            "SATOU_SCREEN_HIGHLIGHT_COLOR": "red;quit",
            "SATOU_SCREEN_HIGHLIGHT_BADGE_BG": "#1234",
            "SATOU_SCREEN_HIGHLIGHT_BADGE_TEXT": "#010203extra",
            "SATOU_SCREEN_HIGHLIGHT_WIDTH": "999",
        }
        with patch.dict("os.environ", values):
            self.assertEqual(load_highlight_style(), HighlightStyle())

    def test_badge_has_background_and_text_matching_style(self):
        canvas = MagicMock()
        style = HighlightStyle("#FF6600", "#111111", "#FFFFFF", 4)
        draw_numbered_highlight(
            canvas, (100, 100, 180, 140), 7,
            screen_width=1920, screen_height=1080, style=style
        )
        self.assertEqual(canvas.create_rectangle.call_count, 2)
        self.assertEqual(canvas.create_text.call_count, 1)
        rectangle = canvas.create_rectangle.call_args_list[0]
        badge = canvas.create_rectangle.call_args_list[1]
        self.assertEqual(rectangle.kwargs["outline"], "#FF6600")
        self.assertEqual(rectangle.kwargs["width"], 4)
        self.assertEqual(badge.kwargs["fill"], "#111111")
        self.assertEqual(canvas.create_text.call_args.kwargs["text"], "#7")
        self.assertEqual(canvas.create_text.call_args.kwargs["fill"], "#FFFFFF")

    def test_top_edge_badge_kept_onscreen(self):
        canvas = MagicMock()
        draw_numbered_highlight(
            canvas, (1, 1, 40, 10), 12,
            screen_width=120, screen_height=80, style=HighlightStyle()
        )
        x0, y0, x1, y1 = canvas.create_rectangle.call_args_list[1].args
        self.assertGreaterEqual(x0, 0)
        self.assertGreaterEqual(y0, 0)
        self.assertLessEqual(x1, 120)
        self.assertLessEqual(y1, 80)

    def test_bottom_right_badge_kept_onscreen(self):
        canvas = MagicMock()
        draw_numbered_highlight(
            canvas, (118, 78, 120, 80), 1,
            screen_width=120, screen_height=80, style=HighlightStyle()
        )
        x0, y0, x1, y1 = canvas.create_rectangle.call_args_list[1].args
        self.assertGreaterEqual(x0, 0)
        self.assertGreaterEqual(y0, 0)
        self.assertLessEqual(x1, 120)
        self.assertLessEqual(y1, 80)


if __name__ == "__main__":
    unittest.main()
