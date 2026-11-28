"""UI-R2C source contracts for true independent ARGB opacity and compact UI.

These static checks do not replace Windows .NET 10 build, visual overlay tests,
or end-to-end H21 regression on the user's desktop.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class RadialOpacityCompactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.radial = (ROOT / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.layered = (ROOT / "RadialLayeredSurface.cs").read_text(encoding="utf-8")
        cls.prefs = (ROOT / "RadialMenuPreferences.cs").read_text(encoding="utf-8")
        cls.box = (ROOT / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.settings = (ROOT / "SettingsForm.cs").read_text(encoding="utf-8")

    def test_true_per_pixel_alpha_not_binary_color_key(self):
        self.assertIn("WsExLayered;", self.radial)
        self.assertIn("UpdateLayeredWindow(", self.layered)
        self.assertIn("PixelFormat.Format32bppPArgb", self.layered)
        self.assertIn("CompositingMode.SourceCopy", self.layered)
        self.assertIn("painter.Clear(Color.Transparent)", self.layered)
        self.assertIn("painter.Flush(FlushIntention.Sync)", self.layered)
        self.assertIn("surface.Render(this, DrawFrame)", self.radial)
        self.assertNotIn("TransparencyKey = Key;", self.radial)

    def test_independent_fill_opacity_and_visible_labels(self):
        self.assertIn("preferences.OuterOpacityPercent * 255", self.radial)
        self.assertIn("preferences.InnerOpacityPercent * 255", self.radial)
        self.assertIn("Color.FromArgb(outerAlpha, 34, 39, 52)", self.radial)
        self.assertIn("Color.FromArgb(innerAlpha, 19, 23, 34)", self.radial)
        self.assertIn("if (innerAlpha > 0) g.FillEllipse(center, innerCircle)", self.radial)
        self.assertIn("g.DrawString(Labels[index]", self.radial)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.radial)
        self.assertNotIn("g.FillPie(", self.radial)

    def test_local_settings_are_independently_validated_and_persisted(self):
        for name, default in [
            ("OuterOpacityPercent", "78"),
            ("InnerOpacityPercent", "0"),
            ("BoxWidthPx", "210"),
            ("BoxHeightPx", "250"),
        ]:
            self.assertIn(f"int {name} = {default}", self.prefs)
        for value in ("OuterOpacityPercent is >= 0 and <= 100",
                      "InnerOpacityPercent is >= 0 and <= 100",
                      "BoxWidthPx is >= 180 and <= 400",
                      "BoxHeightPx is >= 200 and <= 480"):
            self.assertIn(value, self.prefs)
        self.assertIn('"radial-menu-preferences.json"', self.prefs)
        self.assertIn("HasUnsafeLink(root, file)", self.prefs)
        self.assertIn("File.Move(temp, file, true)", self.prefs)
        self.assertIn("var names = new HashSet<string>", self.prefs)

    def test_settings_appearance_controls_and_avatar_wiring(self):
        self.assertIn("RadialMenuPreferences.Load(root)", self.avatar)
        self.assertIn("RadialMenuPreferences.Save(FindProjectRoot(), preferences)", self.avatar)
        self.assertIn("() => radialPreferences, ApplyRadialPreferences", self.avatar)
        self.assertIn("DeviceDpi, radialPreferences,", self.avatar)
        self.assertIn("if (!overlay.RenderNow())", self.avatar)
        for text in ("Opacity cincin luar (%)", "Opacity area tengah (%)",
                     "Lebar menu kategori (px)", "Tinggi menu kategori (px)"):
            self.assertIn(text, self.settings)
        self.assertIn("private readonly Func<RadialMenuPreferences> getRadial", self.settings)
        self.assertIn("setRadial(change(getRadial()", self.settings)

    def test_menu_defaults_smaller_but_scrollable_and_clamped(self):
        self.assertIn("P(preferences.BoxWidthPx)", self.box)
        self.assertIn("P(preferences.BoxHeightPx)", self.box)
        self.assertIn("Height = P(27)", self.box)
        self.assertIn("Height = P(1)", self.box)
        self.assertIn("Bounds = new Rectangle(0, 0, width, P(38))", self.box)
        self.assertIn("Bounds = new Rectangle(0, P(38), width", self.box)
        self.assertIn("AutoScroll = true", self.box)
        self.assertIn("body.AutoScrollPosition = Point.Empty", self.box)
        self.assertIn("AvatarCategoryLayout.PreferAdjacent", self.box)

    def test_tools_not_automatically_authorized(self):
        # Desktop Capri uses quick composer; Satou retains full Chat.
        self.assertIn('if (packId == "capri-desktop") OpenCapriQuickInput();', self.avatar)
        self.assertIn("else OpenChatPanel();", self.avatar)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Add("Produktivitas lokal", "Todo"', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)
        for source in (self.radial, self.layered, self.prefs, self.box):
            self.assertNotIn("WriteGuiPacket", source)


if __name__ == "__main__":
    unittest.main()
