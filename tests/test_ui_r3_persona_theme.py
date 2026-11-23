"""UI-R3 Persona-inspired, Cyberpunk and Normal source contracts.

Static contracts only; Windows .NET build and manual pointer/scroll/DPI
testing remain necessary before treating UI-R3 as accepted.
"""
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class PersonaThemeContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.radial = (SRC / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.category = (SRC / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.scroll = (SRC / "GraphicScrollRail.cs").read_text(encoding="utf-8")
        cls.prefs = (SRC / "RadialMenuPreferences.cs").read_text(encoding="utf-8")
        cls.settings = (SRC / "SettingsForm.cs").read_text(encoding="utf-8")
        cls.avatar = (SRC / "AvatarForm.cs").read_text(encoding="utf-8")

    def test_theme_presets_are_local_persisted_with_validated_allowlist(self):
        self.assertIn('string Theme = "persona"', self.prefs)
        self.assertIn('Theme is "normal" or "cyberpunk" or "persona"', self.prefs)
        self.assertIn("File.Move(temp, file, true)", self.prefs)
        self.assertIn("HasUnsafeLink(root, file)", self.prefs)
        self.assertIn('radialThemeNames = new[] { "normal", "cyberpunk", "persona", "persona_shatter" }', self.settings)
        self.assertIn("getRadial() with { Theme =", self.settings)
        self.assertIn("setRadial(", self.settings)
        self.assertIn("RadialMenuPreferences.Load(root)", self.avatar)

    def test_original_normal_rendering_is_preserved(self):
        self.assertIn('preferences.Theme is "persona" or "cyberpunk"', self.radial)
        self.assertIn("DrawGraphicFrame(g, cx, cy);", self.radial)
        self.assertIn("path.AddArc(outerCircle, start, 60);", self.radial)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.radial)
        self.assertIn("g.FillPath(selected ? active : background, path);", self.radial)

    def test_persona_wheel_is_original_angular_vector_art_with_open_center(self):
        self.assertIn("private void DrawGraphicFrame(Graphics g, int cx, int cy)", self.radial)
        self.assertIn("wedge.AddLines(corners);", self.radial)
        self.assertIn("wedge.AddArc(innerCircle, start + 60, -60);", self.radial)
        self.assertIn("wedge.CloseFigure();", self.radial)
        self.assertIn("g.FillPolygon(shardBrush, shard);", self.radial)
        self.assertIn("g.FillPolygon(plate, labelPlate);", self.radial)
        self.assertIn("if (innerAlpha > 0)", self.radial)
        self.assertIn("preferences.OuterOpacityPercent * 255", self.radial)
        self.assertIn("preferences.InnerOpacityPercent * 255", self.radial)
        self.assertIn("WsExLayered", self.radial)

    def test_radial_hover_eases_without_changing_hit_test(self):
        self.assertIn("hoverStartedAt = Environment.TickCount64;", self.radial)
        self.assertIn("Environment.TickCount64 - hoverStartedAt < 150", self.radial)
        self.assertIn("float bump = (3f + 7f * eased) * scale;", self.radial)
        self.assertIn("return AvatarRadialPolicy.HitTest(pointer,", self.radial)
        self.assertIn("selectCategory(category.Value, pointer);", self.radial)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)

    def test_persona_box_is_slightly_taller_but_compact_single_line(self):
        self.assertIn("if (persona) heightLimit = Math.Min(P(preferences.BoxHeightPx + 54)", self.category)
        self.assertIn("if (persona) width = Math.Min(P(preferences.BoxWidthPx + 24)", self.category)
        self.assertIn("Height = P(27)", self.category)
        self.assertIn("TextRenderer.DrawText(g, item.Title, titleFont, titleRect, fg, flags);", self.category)
        self.assertNotIn("TextRenderer.DrawText(g, item.Description", self.category)
        self.assertIn("body.AutoScrollPosition = Point.Empty", self.category)
        self.assertIn("AvatarCategoryLayout.Clamp(", self.category)

    def test_thematic_hover_pop_does_not_mutate_button_bounds(self):
        self.assertIn("hoverProgress += (target - hoverProgress) * .26f;", self.category)
        self.assertIn("hoverTimer = new System.Windows.Forms.Timer { Interval = 16 };", self.category)
        self.assertIn("MouseEnter += (_, _) => BeginHover();", self.category)
        self.assertIn("MouseLeave += (_, _) => BeginHover();", self.category)
        self.assertIn("float inset = Math.Max(1f, (3f - push * 2f) * scale);", self.category)
        self.assertIn("PaintGraphicRow(e.Graphics);", self.category)
        self.assertIn("hoverTimer.Dispose();", self.category)
        self.assertIn("if (!item.Available)", self.category)

    def test_custom_scrollbar_forwards_scroll_to_existing_flow_panel(self):
        self.assertIn("internal sealed class GraphicScrollRail : Control", self.scroll)
        self.assertIn("private readonly FlowLayoutPanel body;", self.scroll)
        self.assertIn("body.AutoScrollPosition = new Point(0, Math.Clamp(y, 0, maximum));", self.scroll)
        self.assertIn("body.Scroll += (_, _) =>", self.scroll)
        self.assertIn("ScrollPointer(e.Y);", self.scroll)
        self.assertIn("ScrollExtent", self.scroll)
        self.assertIn("graphicRail = new GraphicScrollRail(body, preferences.Theme, ratio)", self.category)
        self.assertIn("if (persona || neon)", self.category)
        self.assertIn("AutoScroll = true", self.category)
        self.assertIn("keyData == Keys.Escape", self.category)

    def test_tools_and_persona_have_no_new_privileged_apis(self):
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Add("Produktivitas lokal", "Todo"', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)
        self.assertIn("if (!item.KeepOpen) Close();", self.category)
        for source in (self.radial, self.scroll, self.category, self.prefs):
            self.assertNotIn("WriteGuiPacket", source)
            self.assertNotIn("SafeToolRegistry", source)


if __name__ == "__main__":
    unittest.main()
