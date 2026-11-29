"""C4.1: camera-free Night City/Modern Black/Dock theme coherence QA.

No camera, mouse injection, HWND, gesture session, STT, network, Groq,
memory DB or user files. All drawing uses fake in-memory frames.
"""
import unittest
from pathlib import Path

from satou.control.gesture_preview_hover_g245a import (
    BUTTONS, CHROME_PALETTES, PreviewHoverChrome, control_rects,
)
from satou.control.gesture_preview_themes_g244 import THEMES, PALETTES
from satou.control.gesture_preview_window_g243 import (
    PreviewWindow, SIZE_PIXELS,
)

from test_c16_g245a_preview_hover_controls import (
    FakeCV, FakeFrame, FakeOwnedGuard,
)


class PaintProbe(FakeCV):
    def putText(self, frame, label, origin, font, scale, color, width, line):
        self.calls.append(("text-color", label, color))


class PreviewVisualPolishTests(unittest.TestCase):
    def test_exact_approved_theme_ids_only(self):
        self.assertEqual(set(CHROME_PALETTES), set(THEMES))
        self.assertEqual(
            set(CHROME_PALETTES),
            {"night_city", "modern_black", "night_city_dock"},
        )

    def test_palette_channels_and_roles_are_valid(self):
        for key, p in CHROME_PALETTES.items():
            with self.subTest(theme=key):
                self.assertEqual(
                    set(p),
                    {"panel", "active_panel", "edge", "active_edge", "text"},
                )
                for rgb in p.values():
                    self.assertEqual(len(rgb), 3)
                    self.assertTrue(all(type(c) is int and 0 <= c <= 255
                                        for c in rgb))

    def test_modern_black_hover_keeps_monochrome_visual_language(self):
        p = CHROME_PALETTES["modern_black"]
        self.assertTrue(all(len(set(c)) == 1 for c in p.values()))
        self.assertEqual(p["panel"], PALETTES["modern_black"]["panel"])
        self.assertEqual(p["edge"], PALETTES["modern_black"]["edge"])

    def test_night_city_matches_main_preview_panel_and_accent(self):
        p = CHROME_PALETTES["night_city"]
        self.assertEqual(p["panel"], PALETTES["night_city"]["panel"])
        self.assertEqual(p["edge"], PALETTES["night_city"]["edge"])
        self.assertEqual(p["active_edge"], PALETTES["night_city"]["accent"])

    def test_dock_hover_preserves_old_default_chrome_appearance(self):
        p = CHROME_PALETTES["night_city_dock"]
        self.assertEqual(p["panel"], (35, 17, 38))
        self.assertEqual(p["active_panel"], (77, 21, 64))
        self.assertEqual(p["edge"], (153, 72, 174))
        self.assertEqual(p["active_edge"], (195, 56, 241))

    def test_each_theme_paints_own_colors_and_f12_label(self):
        for theme, colors in CHROME_PALETTES.items():
            with self.subTest(theme=theme):
                cv = PaintProbe()
                chrome = PreviewHoverChrome()
                frame = FakeFrame()
                self.assertIs(chrome.draw(
                    cv, frame, pointer_over=True, theme=theme), frame)
                rects = [x for x in cv.calls if x[0] == "rect"]
                self.assertEqual(len(rects), 6)
                self.assertEqual(rects[0][3], colors["panel"])
                self.assertEqual(rects[1][3], colors["edge"])
                t = [x for x in cv.calls if x[0] == "text-color"]
                self.assertTrue(any("F12 STOP" == x[1] for x in t))
                self.assertTrue(all(x[2] == colors["text"] for x in t))

    def test_hover_highlights_only_selected_button(self):
        cv = PaintProbe()
        chrome = PreviewHoverChrome()
        frame = FakeFrame()
        self.assertTrue(chrome.update_dimensions(frame))
        x1, y1, _, _ = control_rects(240, 180)["close"]
        chrome.on_mouse(0, x1 + 1, y1 + 1)
        chrome.draw(cv, frame, pointer_over=True, theme="modern_black")
        rects = [x for x in cv.calls if x[0] == "rect"]
        self.assertEqual(rects[-2][3],
                         CHROME_PALETTES["modern_black"]["active_panel"])
        self.assertEqual(rects[-1][3],
                         CHROME_PALETTES["modern_black"]["active_edge"])
        self.assertEqual(rects[0][3],
                         CHROME_PALETTES["modern_black"]["panel"])

    def test_unknown_theme_cannot_paint_untrusted_chrome(self):
        cv = PaintProbe()
        chrome = PreviewHoverChrome()
        with self.assertRaisesRegex(ValueError, "invalid_preview_chrome_theme"):
            chrome.draw(cv, FakeFrame(),
                        pointer_over=True, theme="untrusted_theme")
        self.assertEqual(
            [x for x in cv.calls if x[0] == "rect"], [])

    def test_no_hover_still_draws_nothing_and_primes_geometry(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                cv = PaintProbe()
                chrome = PreviewHoverChrome()
                chrome.draw(cv, FakeFrame(),
                            pointer_over=False, theme=theme)
                self.assertEqual(cv.calls, [])
                self.assertEqual((chrome.width, chrome.height), (240, 180))

    def test_selected_theme_is_forwarded_from_owner_preview_window(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                view = PreviewWindow(
                    "owned", mode="shown", theme=theme, size="tiny")
                guard = FakeOwnedGuard()
                guard.over = True
                view.guard = guard
                cv = PaintProbe()
                self.assertTrue(view.prepare(cv))
                before = len(cv.calls)
                view.draw_hover_controls(cv, FakeFrame())
                rects = [x for x in cv.calls[before:] if x[0] == "rect"]
                self.assertEqual(len(rects), 6)
                self.assertEqual(
                    rects[0][3], CHROME_PALETTES[theme]["panel"])

    def test_hidden_preview_never_paints_hover_or_buttons(self):
        cv = PaintProbe()
        view = PreviewWindow("owned", mode="hidden",
                             theme="modern_black")
        view.guard = FakeOwnedGuard()
        self.assertTrue(view.prepare(cv))
        before = len(cv.calls)
        view.draw_hover_controls(cv, FakeFrame())
        self.assertEqual(len(cv.calls), before)
        self.assertFalse(view._chrome_enabled)

    def test_off_preview_never_instantiates_hover_chrome(self):
        cv = PaintProbe()
        view = PreviewWindow("owned", mode="off",
                             theme="night_city_dock")
        self.assertFalse(view.prepare(cv))
        view.draw_hover_controls(cv, FakeFrame())
        self.assertIsNone(view._chrome)
        self.assertEqual(cv.calls, [])

    def test_safe_button_geometry_is_theme_independent(self):
        self.assertEqual(BUTTONS, ("minimize", "maximize", "close"))
        self.assertEqual(control_rects(240, 180),
                         control_rects(*SIZE_PIXELS["tiny"]))
        self.assertEqual(len(control_rects(320, 240)), 3)

    def test_settings_source_contains_no_camera_palette_preview(self):
        source = (Path(__file__).resolve().parents[1] /
                  "apps/satou-desktop/SettingsForm.cs").read_text(
                      encoding="utf-8")
        start = source.index("// C4.1: camera-free sample")
        end = source.index('panel.Controls.Add(previewThemeSample);', start)
        sample = source[start:end]
        self.assertIn("previewTheme.SelectedIndexChanged", sample)
        self.assertIn("previewThemeSample.Paint", sample)
        self.assertIn("F12 STOP", sample)
        self.assertIn("MODERN BLACK", sample)
        self.assertIn("NIGHT CITY / DOCK", sample)
        for forbidden in ("CameraCapture", "VideoCapture",
                          "StartGesture", "requestGroq"):
            self.assertNotIn(forbidden, sample)


if __name__ == "__main__":
    unittest.main()
