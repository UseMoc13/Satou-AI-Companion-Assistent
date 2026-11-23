"""UI-R3B angular typographic label source invariants.

Only static/source wiring is checked here. The authoritative visual and
pointer checks require a Windows 11 WinForms run by the project owner.
"""
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class PersonaTypographyContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.radial = (APP / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.settings = (APP / "RadialMenuPreferences.cs").read_text(encoding="utf-8")

    def test_original_normal_renderer_stays_available(self):
        self.assertIn('preferences.Theme is "persona" or "cyberpunk"', self.radial)
        self.assertIn("path.AddArc(outerCircle, start, 60);", self.radial)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.radial)
        self.assertIn('Theme is "normal" or "cyberpunk" or "persona"', self.settings)

    def test_type_size_tilt_and_long_label_fit(self):
        self.assertIn("private void DrawGraphicLabel(Graphics g, GraphicsPath wedge,", self.radial)
        self.assertIn("index switch { 4 => 15.8f, 5 => 17.3f, _ => 21f }", self.radial)
        self.assertIn("float tilt = persona", self.radial)
        self.assertIn("g.RotateTransform(tilt);", self.radial)
        self.assertIn("float maxWidth = plateWidth - 18f * scale;", self.radial)
        self.assertIn("float maxHeight = plateHeight - 13f * scale;", self.radial)
        self.assertIn("new Matrix(fit, 0, 0, fit,", self.radial)

    def test_backplate_punchout_and_angular_silhouette(self):
        self.assertIn("PointF[] labelPlate = {", self.radial)
        self.assertIn("PointF[] redBackplate = {", self.radial)
        self.assertIn("g.FillPolygon(accentPlate, redBackplate);", self.radial)
        self.assertIn("g.FillPolygon(plate, labelPlate);", self.radial)
        self.assertIn("g.DrawPolygon(whiteEdge, labelPlate);", self.radial)
        self.assertIn("g.DrawLine(slash, left + 7 * scale", self.radial)

    def test_outlined_vector_glyphs_and_shadow_have_no_external_font(self):
        self.assertIn('new Font("Arial", fontSize,', self.radial)
        self.assertIn("textPath.AddString(Labels[index], font.FontFamily,", self.radial)
        self.assertIn("g.FillPath(shadowBrush, shadowPath);", self.radial)
        self.assertIn("g.FillPath(typeBrush, textPath);", self.radial)
        self.assertIn("g.DrawPath(typeStroke, textPath);", self.radial)
        self.assertNotIn("Fonts.AddMemoryFont", self.radial)
        self.assertNotIn("HttpClient", self.radial)

    def test_hover_scales_label_and_inverts_white_black(self):
        self.assertIn("float boost = 1f + .11f * ease;", self.radial)
        self.assertIn("bool inverted = ease > .65f;", self.radial)
        self.assertIn("Color.FromArgb(250, 252, 249, 245)", self.radial)
        self.assertIn("Color.FromArgb(9, 10, 17)", self.radial)
        self.assertIn("Environment.TickCount64 - hoverStartedAt < 150", self.radial)

    def test_clip_preserves_center_and_integrated_stamps(self):
        self.assertIn("g.SetClip(wedge, CombineMode.Intersect);", self.radial)
        self.assertIn("g.Restore(saved);", self.radial)
        self.assertIn("string stamp = persona ? (index + 1).ToString", self.radial)
        self.assertIn("CategoryGlyphs[index]", self.radial)
        self.assertIn("if (innerAlpha > 0)", self.radial)

    def test_input_and_tool_permissions_unchanged(self):
        self.assertIn("return AvatarRadialPolicy.HitTest(pointer,", self.radial)
        self.assertIn("distance < innerRadius || distance > outerRadius", self.radial)
        self.assertIn("selectCategory(category.Value, pointer);", self.radial)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertNotIn("WriteGuiPacket", self.radial)


if __name__ == "__main__":
    unittest.main()
