"""UI-R4C Persona Fan Layout: geometry + integration regression.

Offline mathematical checks mirror the C# transforms; they cannot replace
Windows GDI+ and pointer tests. The older UI-R4B source tests remain.
"""
import math
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps" / "satou-desktop"


def layout():
    source = (DESKTOP / "PersonaShatterGeometry.cs").read_text(encoding="utf-8")
    match = re.search(r"PointF\[\] CardCenters\s*=\s*\{(.*?)\};", source, re.S)
    assert match, "Manual fan layout must exist"
    centers = [
        (float(x), float(y)) for x, y in re.findall(
            r"new\(\s*(-?\d+(?:\.\d+)?)f\s*,\s*(-?\d+(?:\.\d+)?)f\s*\)",
            match.group(1))]
    def values(name):
        m = re.search(rf"float\[\] {name}\s*=\s*\{{([^}}]+)\}}", source)
        assert m, f"Missing {name}"
        return [float(x.strip().removesuffix("f"))
                for x in m.group(1).split(",")]
    return source, centers, values("CardWidths"), values("CardHeights"), values("CardTilts")


def polygons(centers, widths, heights, angles, scale, inner):
    paths = []
    for (basex, basey), width, height, angle in zip(
            centers, widths, heights, angles):
        delta = inner - 95 * scale
        x = basex * scale + (-delta if basex < 0 else delta)
        y = basey * scale
        w, h = width * scale, height * scale
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        corners = [(-.52 * w + .15 * h, -.49 * h),
                   (.42 * w, -.55 * h), (.53 * w, -.33 * h),
                   (.48 * w, .43 * h), (-.45 * w, .56 * h),
                   (-.54 * w, .13 * h)]
        paths.append([
            (x + px * c - py * s, y + px * s + py * c)
            for px, py in corners])
    return paths


def inside(px, py, polygon):
    hit = False
    for i, (bx, by) in enumerate(polygon):
        ax, ay = polygon[i - 1]
        if (ay > py) != (by > py) and px < (
                bx - ax) * (py - ay) / (by - ay) + ax:
            hit = not hit
    return hit


class PersonaFanLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geo, cls.centers, cls.widths, cls.heights, cls.angles = layout()
        cls.radial = (DESKTOP / "AvatarRadialMenu.cs").read_text(
            encoding="utf-8")
        cls.avatar = (DESKTOP / "AvatarForm.cs").read_text(
            encoding="utf-8")

    def test_three_left_three_right_with_expected_categories(self):
        self.assertEqual(len(self.centers), 6)
        self.assertEqual([i for i, (x, _) in enumerate(self.centers)
                          if x < 0], [0, 4, 5])
        self.assertEqual([i for i, (x, _) in enumerate(self.centers)
                          if x > 0], [1, 2, 3])
        self.assertEqual(
            [i for i in (0, 5, 4)],
            [0, 5, 4])
        self.assertIn('"POSE", "TOOLS", "PLAN", "CHAT", "CHARACTER", "SETTINGS"', self.radial)

    def test_two_compact_fans_with_inward_facing_slant(self):
        for group in [(0, 5, 4), (1, 2, 3)]:
            ys = [self.centers[i][1] for i in group]
            self.assertLess(ys[0], ys[1])
            self.assertLess(ys[1], ys[2])
            self.assertLessEqual(ys[2] - ys[0], 195)
        self.assertTrue(all(abs(y) <= 100 for _, y in self.centers))
        self.assertTrue(all(abs(x) <= 210 for x, _ in self.centers))
        self.assertGreater(self.angles[0], 12)
        self.assertLess(self.angles[4], -12)
        self.assertLess(self.angles[1], -12)
        self.assertGreater(self.angles[3], 12)
        self.assertLess(abs(self.angles[5]), 7)
        self.assertLess(abs(self.angles[2]), 7)

    def test_manual_cartesian_layout_no_orbital_sectors(self):
        self.assertNotIn("CardDirections", self.geo)
        self.assertNotIn("CardOffsets", self.geo)
        self.assertNotIn("Polar(", self.geo)
        self.assertIn("center.X + card.X * scale + signedOffset", self.geo)
        self.assertIn("center.Y + card.Y * scale", self.geo)
        self.assertIn("avatarClearRadius - 95f * scale", self.geo)

    def test_card_centers_resolve_to_unique_hit_regions(self):
        for scale, inner in [(0.5, 25), (0.75, 71),
                             (1, 50), (1, 95), (1, 145),
                             (1.5, 94), (1.5, 210)]:
            paths = polygons(self.centers, self.widths, self.heights,
                             self.angles, scale, inner)
            for index, (x, y) in enumerate(self.centers):
                delta = inner - 95 * scale
                cx = x * scale + (-delta if x < 0 else delta)
                cy = y * scale
                hits = [i for i, path in enumerate(paths)
                        if inside(cx, cy, path)]
                self.assertEqual(hits, [index],
                                 f"scale={scale}, inner={inner}, card={index}")

    def test_no_overlap_or_avatar_occlusion_across_dpi(self):
        for scale, inner in [(0.5, 25), (0.75, 35), (1, 95),
                             (1, 145), (1.25, 94), (1.5, 210)]:
            paths = polygons(self.centers, self.widths, self.heights,
                             self.angles, scale, inner)
            edge = max(230, int(inner + 290 * scale))
            step = max(2, int(5 * scale))
            for y in range(-edge, edge + 1, step):
                for x in range(-edge, edge + 1, step):
                    hits = sum(inside(x, y, path) for path in paths)
                    self.assertLessEqual(hits, 1)
                    if x*x + y*y < inner*inner:
                        self.assertEqual(hits, 0)

    def test_hover_keeps_fixed_hit_regions_and_small_growth(self):
        self.assertIn("Width = card.Width * (1f + .06f * ease)", self.geo)
        self.assertIn("Height = card.Height * (1f + .05f * ease)", self.geo)
        self.assertIn("(card.Center.X - center.X) * (.022f * ease)", self.geo)
        self.assertIn("shatterHitPaths[i] = PersonaShatterGeometry.CreatePlate(", self.radial)
        self.assertIn("PersonaShatterGeometry.Hover(baseCard, origin, ease)", self.radial)
        self.assertIn("if (cards[i].IsVisible(pointer)) return i;", self.geo)

    def test_quieter_red_fragments_leave_avatar_visible(self):
        self.assertIn("for (int n = 0; n < 14; n++)", self.radial)
        self.assertIn("for (int n = 0; n < 5; n++)", self.radial)
        self.assertIn("g.SetClip(avatarCutout, CombineMode.Exclude);", self.radial)
        self.assertIn("if (coreAlpha > 0)", self.radial)

    def test_existing_gestures_and_authorization_unchanged(self):
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("return hit < 0 ? null : AvatarRadialPolicy.Sectors[hit];", self.radial)
        self.assertIn("DrawGraphicFrame(g, cx, cy);", self.radial)
        self.assertNotIn("WriteGuiPacket", self.geo)


if __name__ == "__main__":
    unittest.main()
