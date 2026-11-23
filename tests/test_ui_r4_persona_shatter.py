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
        cls.directions = _array(cls.geo, "CardDirections")
        cls.offsets = _array(cls.geo, "CardOffsets")
        cls.widths = _array(cls.geo, "CardWidths")
        cls.heights = _array(cls.geo, "CardHeights")
        cls.tilts = _array(cls.geo, "CardTilts")

    @classmethod
    def _polygons(cls, inner=95):
        polygons = []
        for direction, offset, width, height, tilt in zip(
                cls.directions, cls.offsets, cls.widths,
                cls.heights, cls.tilts):
            theta = math.radians(direction)
            radius = inner + offset
            cx, cy = radius * math.cos(theta), radius * math.sin(theta)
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

    def test_layout_is_asymmetric_not_six_equal_sectors(self):
        values = [self.directions, self.offsets, self.widths,
                  self.heights, self.tilts]
        self.assertTrue(all(len(valueset) == 6 for valueset in values))
        self.assertGreater(len(set(self.widths)), 4)
        self.assertGreater(len(set(self.heights)), 3)
        self.assertEqual(len(set(self.tilts)), 6)
        self.assertNotEqual(
            [round(self.directions[i+1] - self.directions[i])
             for i in range(5)], [60] * 5)
        self.assertIn("No arcs, continuous annulus", self.geo)
        self.assertNotIn("AddArc(", self.geo)
        self.assertNotIn("AddEllipse(", self.geo)
        self.assertIn("path.AddPolygon(points);", self.geo)

    def test_staggered_collage_has_no_top_bottom_ring_slots(self):
        anchors = [
            ((95 + offset) * math.cos(math.radians(direction)),
             (95 + offset) * math.sin(math.radians(direction)))
            for direction, offset in zip(self.directions, self.offsets)
        ]
        self.assertEqual(sum(x < 0 for x, _ in anchors), 3)
        self.assertEqual(sum(x > 0 for x, _ in anchors), 3)
        # No category is locked to a symmetric 12/6 o'clock wheel slot.
        self.assertTrue(all(abs(x) > 100 for x, _ in anchors))
        gaps = [self.directions[i + 1] - self.directions[i]
                for i in range(5)]
        self.assertGreaterEqual(max(gaps) - min(gaps), 40)

    def test_front_card_is_shared_by_paint_and_hit_test(self):
        self.assertIn("shatterHitPaths[i] = PersonaShatterGeometry.CreatePlate(", self.wheel)
        self.assertIn("using var front = PersonaShatterGeometry.CreatePlate(card);", self.wheel)
        self.assertIn("if (cards[i].IsVisible(pointer)) return i;", self.geo)
        self.assertIn("for (int i = cards.Length - 1; i >= 0; --i)", self.geo)
        self.assertIn("PersonaShatterGeometry.HitTest(local, shatterHitPaths,", self.wheel)
        self.assertIn("return hit < 0 ? null : AvatarRadialPolicy.Sectors[hit];", self.wheel)

    def test_each_card_has_a_valid_nonoverlapping_center(self):
        polys = self._polygons()
        for i, (angle, offset) in enumerate(zip(
                self.directions, self.offsets)):
            radius = 95 + offset
            x = radius * math.cos(math.radians(angle))
            y = radius * math.sin(math.radians(angle))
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
        self.assertIn("Width = card.Width * (1f + .10f * ease)", self.geo)
        self.assertIn("Height = card.Height * (1f + .08f * ease)", self.geo)
        self.assertIn("shatterHitPaths = new GraphicsPath[", self.wheel)
        self.assertIn("if (!AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold))", self.wheel)

    def test_angular_red_burst_is_not_an_opaque_disc(self):
        self.assertIn("DrawBurstSplashes(g, cx, cy, outerAlpha, red);", self.wheel)
        self.assertIn("g.SetClip(avatarCutout, CombineMode.Exclude);", self.wheel)
        self.assertIn("g.FillPolygon(fill, splash);", self.wheel)
        self.assertIn("g.FillPolygon(pigment, fragment);", self.wheel)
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
        self.assertIn('Disabled("Produktivitas lokal", "Todo"', self.avatar)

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
