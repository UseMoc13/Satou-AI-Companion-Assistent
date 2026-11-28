"""UI-R2B compact menu and transparent-avatar ring source invariants.

These tests verify wiring only; .NET build and user Windows GUI smoke are required.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class CompactAvatarRingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.menu = (ROOT / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.radial = (ROOT / "AvatarRadialMenu.cs").read_text(encoding="utf-8")
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")

    def test_menu_compact_dimensions_and_scroll(self):
        self.assertIn("P(preferences.BoxWidthPx)", self.menu)
        self.assertIn("P(preferences.BoxHeightPx)", self.menu)
        self.assertIn("Height = P(27)", self.menu)
        self.assertIn("Height = P(1)", self.menu)
        self.assertIn("AutoScroll = true", self.menu)

    def test_header_and_scroll_body_have_nonoverlapping_bounds(self):
        self.assertIn("Bounds = new Rectangle(0, 0, width, P(38))", self.menu)
        self.assertIn("Bounds = new Rectangle(0, P(38), width", self.menu)
        self.assertNotIn("Dock = DockStyle.Fill", self.menu)
        self.assertIn("body.AutoScrollPosition = Point.Empty", self.menu)
        self.assertIn("ActiveControl = close", self.menu)

    def test_menu_flips_and_clamps_at_edges(self):
        self.assertIn("AvatarCategoryLayout.PreferAdjacent(", self.menu)
        self.assertIn("AvatarCategoryLayout.Clamp(", self.menu)
        self.assertIn("x = anchor.X - size.Width - gap;", self.menu)
        self.assertIn("y = anchor.Y - size.Height + gap;", self.menu)

    def test_radial_is_an_annulus_not_opaque_disc(self):
        self.assertIn("path.AddArc(outerCircle, start, 60);", self.radial)
        self.assertIn("path.AddArc(innerCircle, start + 60, -60);", self.radial)
        self.assertIn("g.FillPath(selected ? active : background, path);", self.radial)
        self.assertNotIn("g.FillPie(", self.radial)
        self.assertNotIn("g.FillEllipse(inner, hole)", self.radial)
        self.assertNotIn('TextRenderer.DrawText(g, "BATAL"', self.radial)
        self.assertIn("WsExLayered", self.radial)
        self.assertIn("surface.Render(this, DrawFrame)", self.radial)
        self.assertNotIn("TransparencyKey = Key;", self.radial)

    def test_avatar_center_and_dock_fallback(self):
        self.assertIn("bool overAvatar = Visible && Bounds.Contains(press);", self.avatar)
        self.assertIn("int avatarDiameter = overAvatar ? Math.Min(avatarHeight, Width) : 0;", self.avatar)
        self.assertIn("new AvatarRadialMenu(press, visualCenter, avatarDiameter,", self.avatar)
        self.assertIn("maxShift", self.radial)
        self.assertIn("distance < innerRadius || distance > outerRadius", self.radial)

    def test_permissions_and_existing_mouse_shortcuts_survive(self):
        # Capri short-click now opens Quick Input, while Satou keeps ChatPanel.
        # Preserve both actions: a legacy exact-text assertion became stale.
        self.assertIn('if (packId == "capri-desktop") OpenCapriQuickInput();', self.avatar)
        self.assertIn("else OpenChatPanel();", self.avatar)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn('Add("Produktivitas lokal", "Todo"', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)
        self.assertNotIn("WriteGuiPacket", self.radial)


if __name__ == "__main__":
    unittest.main()
