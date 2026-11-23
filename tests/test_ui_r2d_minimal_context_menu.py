"""UI-R2D minimal context menu source invariants.

These checks protect UI contracts; they do not replace .NET/Windows visual testing.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class MinimalContextMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.menu = (ROOT / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.prefs = (ROOT / "RadialMenuPreferences.cs").read_text(encoding="utf-8")
        cls.settings = (ROOT / "SettingsForm.cs").read_text(encoding="utf-8")
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.radial = (ROOT / "AvatarRadialMenu.cs").read_text(encoding="utf-8")

    def test_single_line_menu_actions_no_visual_descriptions(self):
        self.assertIn("TextRenderer.DrawText(g, item.Title, titleFont, titleRect, fg, flags);", self.menu)
        self.assertNotIn("TextRenderer.DrawText(g, item.Description", self.menu)
        self.assertNotIn("using var detailFont", self.menu)
        self.assertIn("TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis", self.menu)
        self.assertIn("Height = P(27)", self.menu)
        self.assertIn("AccessibleDescription = item.Section +", self.menu)

    def test_one_line_header_without_subtitle(self):
        self.assertIn("var (title, glyph) = CategoryLabel(category);", self.menu)
        self.assertIn("internal static (string Title, string Glyph) CategoryLabel(", self.menu)
        self.assertIn("Bounds = new Rectangle(0, 0, width, P(38))", self.menu)
        self.assertIn("Bounds = new Rectangle(0, P(38), width", self.menu)
        self.assertNotIn("Text = subtitle", self.menu)
        self.assertNotIn("string Subtitle", self.menu)

    def test_sections_use_thin_separators_not_group_headings(self):
        self.assertIn('AccessibleName = "Pemisah " + item.Section', self.menu)
        self.assertIn("Height = P(1)", self.menu)
        self.assertIn("if (previousGroup != null)", self.menu)
        self.assertNotIn("Text = item.Section.ToUpperInvariant()", self.menu)
        self.assertIn("Math.Max(0, groupCount - 1) * P(9)", self.menu)

    def test_small_menu_defaults_and_user_sizing(self):
        self.assertIn("int BoxWidthPx = 210", self.prefs)
        self.assertIn("int BoxHeightPx = 250", self.prefs)
        self.assertIn("BoxWidthPx is >= 180 and <= 400", self.prefs)
        self.assertIn("BoxHeightPx is >= 200 and <= 480", self.prefs)
        self.assertIn("P(preferences.BoxWidthPx)", self.menu)
        self.assertIn("P(preferences.BoxHeightPx)", self.menu)
        self.assertIn("Default 210 px.", self.settings)
        self.assertIn("Default maks. 250 px.", self.settings)

    def test_legacy_r2c_settings_migration_preserves_customization(self):
        self.assertIn("int MenuLayoutVersion = 2", self.prefs)
        self.assertIn("TryGetProperty(nameof(MenuLayoutVersion), out _)", self.prefs)
        self.assertIn("value.BoxWidthPx == 252 ? 210 : value.BoxWidthPx", self.prefs)
        self.assertIn("value.BoxHeightPx == 310 ? 250 : value.BoxHeightPx", self.prefs)
        self.assertIn("value = value with {", self.prefs)
        self.assertIn("return value.Valid ? value : Default;", self.prefs)
        self.assertIn("File.Move(temp, file, true)", self.prefs)

    def test_still_scrollable_keyboard_accessible_and_edge_safe(self):
        for clause in ("AutoScroll = true", "body.AutoScrollPosition = Point.Empty",
                       "TabStop = true", "keyData == Keys.Escape",
                       "AvatarCategoryLayout.PreferAdjacent(",
                       "AvatarCategoryLayout.Clamp(", "Deactivate +="):
            self.assertIn(clause, self.menu)
        self.assertIn("TextFormatFlags.EndEllipsis", self.menu)

    def test_permission_guards_and_radial_alpha_unchanged(self):
        self.assertIn("if (!item.Available)", self.menu)
        self.assertIn("if (!item.KeepOpen) Close();", self.menu)
        self.assertIn("if (item.KeepOpen && !IsDisposed)", self.menu)
        self.assertIn("IsChecked()", self.menu)
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Add("Produktivitas lokal", "Todo"', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)
        self.assertNotIn("WriteGuiPacket", self.menu)
        self.assertIn("preferences.OuterOpacityPercent * 255", self.radial)
        self.assertIn("preferences.InnerOpacityPercent * 255", self.radial)


if __name__ == "__main__":
    unittest.main()
