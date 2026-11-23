"""UI-R4 source contracts for Persona-inspired shattered polygon menu.

These checks confirm policy/geometry wiring and the six distinct polygons;
owner must still build .NET and visually test release accuracy in Windows.
"""
from pathlib import Path
import re
import unittest

APP = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class PersonaShatterContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geo = (APP / "PersonaShatterGeometry.cs").read_text(encoding="utf-8")
        cls.wheel = (APP / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.pref = (APP / "RadialMenuPreferences.cs").read_text(encoding="utf-8")
        cls.settings = (APP / "SettingsForm.cs").read_text(encoding="utf-8")
        cls.category = (APP / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")

    def test_opt_in_fourth_theme_and_original_default(self):
        self.assertIn('Theme is "normal" or "cyberpunk" or "persona" or "persona_shatter"', self.pref)
        self.assertIn('string Theme = "persona"', self.pref)
        self.assertIn('new[] { "normal", "cyberpunk", "persona", "persona_shatter" }', self.settings)
        self.assertIn('"Persona-inspired / Shattered Burst"', self.settings)
        self.assertIn('persona = preferences.Theme is "persona" or "persona_shatter";', self.category)
        self.assertIn('if (preferences.Theme is "persona" or "cyberpunk")', self.wheel)

    def test_shatter_is_not_donut_and_uses_same_path_for_input(self):
        self.assertIn("private readonly GraphicsPath[]? shatterHitPaths;", self.wheel)
        self.assertIn("shatterHitPaths[i] = PersonaShatterGeometry.CreateSlice(", self.wheel)
        self.assertIn("using var blade = PersonaShatterGeometry.CreateSlice(", self.wheel)
        self.assertIn("int hit = PersonaShatterGeometry.HitTest(local, shatterHitPaths);", self.wheel)
        self.assertIn("if (shapes[i].IsVisible(point)) return i;", self.geo)
        self.assertIn("return -1;", self.geo)
        self.assertIn("path.AddPolygon(contour.ToArray());", self.geo)
        self.assertNotIn("ClosestSector", self.geo)

    def test_geometry_six_distinct_burst_profiles_and_real_gutters(self):
        patterns = re.findall(r"new float\[\] \{ ([^}]+) \}", self.geo)
        self.assertEqual(len(patterns), 6)
        shapes = [[int(n.strip()) for n in p.split(",")] for p in patterns]
        self.assertEqual(len({tuple(v) for v in shapes}), 6)
        self.assertTrue(all(len(v) == 7 for v in shapes))
        self.assertTrue(all(max(v) > 55 for v in shapes))
        self.assertIn("2.5f", self.geo)
        self.assertIn("57.5f", self.geo)
        self.assertIn("const int innerArcSteps = 16;", self.geo)
        self.assertIn("innerRadius + 6f * scale", self.geo)

    def test_hover_does_not_expand_actionable_footprint(self):
        self.assertIn("hoverExtension: 10f * scale * ease", self.wheel)
        self.assertIn("hoverExtension = 0", self.geo)
        self.assertIn("shatterHitPaths = new GraphicsPath[", self.wheel)
        self.assertIn("hoverStartedAt = Environment.TickCount64;", self.wheel)
        self.assertIn("Environment.TickCount64 - hoverStartedAt < 150", self.wheel)
        self.assertIn("if (!AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold))", self.wheel)

    def test_center_outside_and_dead_gap_do_not_select(self):
        self.assertIn("return hit < 0 ? null : AvatarRadialPolicy.Sectors[hit];", self.wheel)
        self.assertIn("if (category.HasValue)", self.wheel)
        self.assertIn("selectCategory(category.Value, pointer);", self.wheel)
        self.assertIn("if (completed) return;", self.wheel)
        self.assertIn("if ((Control.MouseButtons & MouseButtons.Right) == 0)", self.wheel)
        self.assertIn("MouseButtons.Right", self.avatar)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)

    def test_padded_layer_bounds_cover_long_shards(self):
        self.assertIn('"persona_shatter" => 100', self.wheel)
        self.assertIn("2 * paddedRadius, 2 * paddedRadius", self.wheel)
        self.assertIn("Screen.FromPoint(visualCenter).WorkingArea", self.wheel)
        self.assertIn("AvatarRadialPolicy.ClampCenter(", self.wheel)
        self.assertIn("DrawShatterFrame(g, cx, cy);", self.wheel)
        self.assertIn("n % 4 == 0 ? 92f", self.wheel)

    def test_center_avatar_transparency_and_per_pixel_alpha(self):
        self.assertIn("preferences.InnerOpacityPercent * 255", self.wheel)
        self.assertIn("preferences.OuterOpacityPercent * 255", self.wheel)
        self.assertIn("if (coreAlpha > 0)", self.wheel)
        self.assertIn("No circular border: the shattered silhouette", self.wheel)
        self.assertIn("WsExTransparent | WsExNoActivate", self.wheel)
        self.assertIn("WsExLayered", self.wheel)
        self.assertIn("surface.Render(this, DrawFrame)", self.wheel)

    def test_r3b_type_and_existing_category_scroll_are_reused(self):
        self.assertIn("DrawGraphicLabel(g, blade, i, anchor, ease,", self.wheel)
        self.assertIn("g.SetClip(wedge, CombineMode.Intersect);", self.wheel)
        self.assertIn("g.DrawPath(typeStroke, textPath);", self.wheel)
        self.assertIn("GraphicScrollRail? graphicRail = null;", self.category)
        self.assertIn("AutoScroll = true", self.category)
        self.assertIn("keyData == Keys.Escape", self.category)

    def test_previous_ring_renderers_remain_unchanged(self):
        self.assertIn("DrawGraphicFrame(g, cx, cy);", self.wheel)
        self.assertIn("path.AddArc(outerCircle, start, 60);", self.wheel)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.wheel)
        self.assertIn("g.FillPath(selected ? active : background, path);", self.wheel)
        self.assertIn("return AvatarRadialPolicy.HitTest(pointer, centerOnScreen, innerRadius, outerRadius);", self.wheel)

    def test_no_tool_grants_or_new_network_capabilities(self):
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Disabled("Produktivitas lokal", "Todo"', self.avatar)
        for source in (self.wheel, self.geo, self.pref, self.category):
            self.assertNotIn("WriteGuiPacket", source)
            self.assertNotIn("HttpClient", source)
            self.assertNotIn("SafeToolRegistry", source)

    def test_all_gdi_shapes_are_disposed(self):
        self.assertIn("using var blade = PersonaShatterGeometry.CreateSlice", self.wheel)
        self.assertIn("foreach (var shape in shatterHitPaths) shape.Dispose();", self.wheel)
        self.assertIn("using var stipple = new HatchBrush(", self.wheel)
        self.assertIn("using var edge = new Pen(", self.wheel)
        self.assertIn("using var coreFill = new SolidBrush(", self.wheel)


if __name__ == "__main__":
    unittest.main()
