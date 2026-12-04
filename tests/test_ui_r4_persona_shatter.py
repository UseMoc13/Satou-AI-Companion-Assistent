"""UI-R4B: visual composition must be detached stickers, not another ring.

Static contracts plus numeric geometry checks guard the reported defect.
Windows compilation and real pointer/DPI tests are still required.
"""
from pathlib import Path
import math
import re
import unittest

APP = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


def _array(source, name):
    match = re.search(
        rf"private static readonly float\[\] {name}\s*=\s*\{{([^}}]+)\}}",
        source,
    )
    if match is None:
        raise AssertionError(f"Missing card layout: {name}")
    return [float(token.strip().removesuffix("f"))
            for token in match.group(1).split(",")]


def _centers(source):
    block = re.search(
        r"private static readonly PointF\[\] CardCenters\s*=\s*\{(.*?)\};",
        source, re.DOTALL,
    )
    if block is None:
        raise AssertionError("Missing manual fan coordinates")
    return [
        (float(x), float(y))
        for x, y in re.findall(
            r"new\(\s*(-?\d+(?:\.\d+)?)f\s*,\s*(-?\d+(?:\.\d+)?)f\s*\)",
            block.group(1),
        )
    ]


def _point_in_polygon(x, y, vertices):
    inside = False
    for i, (bx, by) in enumerate(vertices):
        ax, ay = vertices[i - 1]
        if (ay > y) != (by > y):
            cross = (bx - ax) * (y - ay) / (by - ay) + ax
            if x < cross:
                inside = not inside
    return inside


class PersonaBurstCollageContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geo = (APP / "PersonaShatterGeometry.cs").read_text(encoding="utf-8")
        cls.wheel = (APP / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.pref = (APP / "RadialMenuPreferences.cs").read_text(encoding="utf-8")
        cls.settings = (APP / "SettingsForm.cs").read_text(encoding="utf-8")
        cls.category = (APP / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.centers = _centers(cls.geo)
        cls.widths = _array(cls.geo, "CardWidths")
        cls.heights = _array(cls.geo, "CardHeights")
        cls.tilts = _array(cls.geo, "CardTilts")

    @classmethod
    def _polygons(cls, inner=95, scale=1.0):
        polygons = []
        for (base_x, base_y), width, height, tilt in zip(
                cls.centers, cls.widths, cls.heights, cls.tilts):
            signed_adjustment = (inner - 95 * scale) * (
                -1 if base_x < 0 else 1)
            cx = base_x * scale + signed_adjustment
            cy = base_y * scale
            width, height = width * scale, height * scale
            phi = math.radians(tilt)
            corners = [
                (-.52 * width + .15 * height, -.49 * height),
                (.42 * width, -.55 * height),
                (.53 * width, -.33 * height),
                (.48 * width, .43 * height),
                (-.45 * width, .56 * height),
                (-.54 * width, .13 * height),
            ]
            polygons.append([
                (cx + x * math.cos(phi) - y * math.sin(phi),
                 cy + x * math.sin(phi) + y * math.cos(phi))
                for x, y in corners])
        return polygons

    def test_is_new_opt_in_theme_and_original_default_unchanged(self):
        self.assertIn('Theme is "normal" or "cyberpunk" or "persona" or "persona_shatter"', self.pref)
        self.assertIn('string Theme = "persona"', self.pref)
        self.assertIn('"Persona-inspired / Shattered Burst"', self.settings)
        self.assertIn('persona = preferences.Theme is "persona" or "persona_shatter";', self.category)

    def test_six_free_floating_banners_replace_annular_blades(self):
        segment = self.wheel.split("private void DrawShatterFrame(")[1].split(
            "private void DrawBurstSplashes(")[0]
        self.assertIn("PersonaShatterGeometry.GetCard(", segment)
        self.assertIn("PersonaShatterGeometry.CreatePlate(", segment)
        self.assertIn("DrawBurstCardLabel(g, front, card, i, ease, red);", segment)
        self.assertNotIn("CreateSlice", segment)
        self.assertNotIn("AddArc", segment)
        self.assertNotIn("DrawGraphicLabel", segment)
        self.assertNotIn("for (int i = 0; i < AvatarRadialPolicy.Sectors.Length; i++)\n        {\n            float start", segment)

    def test_layout_is_manual_three_left_three_right_fans(self):
        self.assertEqual(len(self.centers), 6)
        self.assertEqual(len(self.widths), 6)
        self.assertEqual(len(self.heights), 6)
        self.assertEqual(len(self.tilts), 6)
        self.assertGreater(len(set(self.widths)), 4)
        self.assertGreater(len(set(self.heights)), 3)
        self.assertEqual(len(set(self.tilts)), 6)
        self.assertEqual(
            [i for i, (x, _) in enumerate(self.centers) if x < 0],
            [0, 4, 5],
        )
        self.assertEqual(
            [i for i, (x, _) in enumerate(self.centers) if x > 0],
            [1, 2, 3],
        )
        self.assertIn("CardCenters", self.geo)
        self.assertIn("radiusAdjustment = avatarClearRadius - 95f * scale;", self.geo)
        self.assertNotIn("CardDirections", self.geo)
        self.assertNotIn("CardOffsets", self.geo)
        self.assertNotIn("AddArc(", self.geo)
        self.assertNotIn("AddEllipse(", self.geo)
        self.assertIn("path.AddPolygon(points);", self.geo)

    def test_fans_are_compact_with_inward_splayed_top_bottom(self):
        for indices in ([0, 5, 4], [1, 2, 3]):
            y = [self.centers[i][1] for i in indices]
            self.assertLess(y[0], y[1])
            self.assertLess(y[1], y[2])
            self.assertLessEqual(y[2] - y[0], 195)
        self.assertGreater(self.tilts[0], 12)
        self.assertLess(self.tilts[4], -12)
        self.assertLess(self.tilts[1], -12)
        self.assertGreater(self.tilts[3], 12)
        self.assertLess(abs(self.tilts[2]), 7)
        self.assertLess(abs(self.tilts[5]), 7)
        self.assertTrue(all(abs(x) <= 210 for x, _ in self.centers))
        self.assertTrue(all(abs(y) <= 100 for _, y in self.centers))

    def test_front_card_is_shared_by_paint_and_hit_test(self):
        self.assertIn("shatterHitPaths[i] = PersonaShatterGeometry.CreatePlate(", self.wheel)
        self.assertIn("using var front = PersonaShatterGeometry.CreatePlate(card);", self.wheel)
        self.assertIn("if (cards[i].IsVisible(pointer)) return i;", self.geo)
        self.assertIn("for (int i = cards.Length - 1; i >= 0; --i)", self.geo)
        self.assertIn("PersonaShatterGeometry.HitTest(local, shatterHitPaths,", self.wheel)
        self.assertIn("return hit < 0 ? null : AvatarRadialPolicy.Sectors[hit];", self.wheel)

    def test_each_card_has_a_valid_nonoverlapping_center(self):
        polys = self._polygons()
        for i, (x, y) in enumerate(self.centers):
            hits = [j for j, p in enumerate(polys)
                    if _point_in_polygon(x, y, p)]
            self.assertEqual(hits, [i])

    def test_empty_center_and_gaps_are_real_not_virtual_pie_sectors(self):
        polys = self._polygons()
        for x, y in [(0, 0), (-4, 38), (32, -37),
                     (0, -110), (0, 100), (300, 300)]:
            self.assertFalse(any(
                _point_in_polygon(x, y, p) for p in polys))
        self.assertIn("avatarClearRadius * avatarClearRadius", self.geo)
        self.assertIn("if (dx * dx + dy * dy <", self.geo)

    def test_all_six_card_outlines_remain_clear_of_avatar(self):
        polys = self._polygons()
        for yi in range(-95, 96, 2):
            for xi in range(-95, 96, 2):
                if xi * xi + yi * yi < 95 * 95:
                    self.assertFalse(any(
                        _point_in_polygon(xi, yi, p) for p in polys),
                        f"Sticker covers avatar center at {xi},{yi}")

    def test_cards_do_not_overlap_at_default_scale(self):
        polys = self._polygons()
        for yi in range(-310, 311, 7):
            for xi in range(-310, 311, 7):
                self.assertLessEqual(sum(
                    _point_in_polygon(xi, yi, p) for p in polys), 1)

    def test_hover_grows_visual_plate_only_not_pointer_target(self):
        self.assertIn("PersonaShatterGeometry.Hover(baseCard, origin, ease)", self.wheel)
        self.assertIn("Width = card.Width * (1f + .06f * ease)", self.geo)
        self.assertIn("Height = card.Height * (1f + .05f * ease)", self.geo)
        self.assertIn("(.022f * ease)", self.geo)
        self.assertIn("shatterHitPaths = new GraphicsPath[", self.wheel)
        self.assertIn("if (!AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold))", self.wheel)

    def test_angular_red_burst_is_not_an_opaque_disc(self):
        self.assertIn("DrawBurstSplashes(g, cx, cy, outerAlpha, red);", self.wheel)
        self.assertIn("g.SetClip(avatarCutout, CombineMode.Exclude);", self.wheel)
        self.assertIn("g.FillPolygon(fill, splash);", self.wheel)
        self.assertIn("g.FillPolygon(pigment, fragment);", self.wheel)
        self.assertIn("for (int n = 0; n < 14; n++)", self.wheel)
        self.assertIn("for (int n = 0; n < 5; n++)", self.wheel)
        self.assertIn("if (coreAlpha > 0)", self.wheel)
        self.assertIn("preferences.OuterOpacityPercent * 255", self.wheel)
        self.assertIn("preferences.InnerOpacityPercent * 255", self.wheel)

    def test_big_tilted_italic_labels_white_on_black_red_backplates(self):
        self.assertIn('new Font("Arial", size,', self.wheel)
        self.assertIn("FontStyle.Bold | FontStyle.Italic", self.wheel)
        self.assertIn("g.RotateTransform(card.TiltDegrees);", self.wheel)
        self.assertIn("g.FillPath(redFill, backing);", self.wheel)
        self.assertIn("g.FillPath(darkFill, front);", self.wheel)
        self.assertIn("g.FillPath(typeInk, textPath);", self.wheel)
        self.assertIn("g.DrawPath(typeOutline, textPath);", self.wheel)

    def test_normal_cyberpunk_and_persona_ring_are_still_available(self):
        self.assertIn('if (preferences.Theme is "persona" or "cyberpunk")', self.wheel)
        self.assertIn("DrawGraphicFrame(g, cx, cy);", self.wheel)
        self.assertIn("path.AddArc(outerCircle, start, 60);", self.wheel)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.wheel)
        self.assertIn("return AvatarRadialPolicy.HitTest(pointer, centerOnScreen, innerRadius, outerRadius);", self.wheel)

    def test_right_hold_cancel_scroll_and_permissions_still_guarded(self):
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("if ((Control.MouseButtons & MouseButtons.Right) == 0)", self.wheel)
        self.assertIn("selectCategory(category.Value, pointer);", self.wheel)
        self.assertIn("if (category.HasValue)", self.wheel)
        self.assertIn("AutoScroll = true", self.category)
        self.assertIn("keyData == Keys.Escape", self.category)
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Add("Produktivitas lokal", "Todo"', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)

    def test_gpu_and_network_not_needed_and_gdi_objects_disposed(self):
        self.assertIn("foreach (var shape in shatterHitPaths) shape.Dispose();", self.wheel)
        self.assertIn("using var front = PersonaShatterGeometry.CreatePlate(card);", self.wheel)
        self.assertIn("using var backing = PersonaShatterGeometry.CreatePlate(back);", self.wheel)
        self.assertIn("g.Restore(savedClip);", self.wheel)
        for source in (self.wheel, self.geo, self.pref, self.category):
            self.assertNotIn("WriteGuiPacket", source)
            self.assertNotIn("HttpClient", source)
            self.assertNotIn("SafeToolRegistry", source)


if __name__ == "__main__":
    unittest.main()
