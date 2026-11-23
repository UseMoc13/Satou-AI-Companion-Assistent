"""UI-R1 source-level contract smoke. Windows build/interaction is still required."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class RadialSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.radial = (ROOT / "AvatarRadialMenu.cs").read_text(encoding="utf-8")

    def test_short_right_chat_and_long_right_radial_are_separate(self):
        self.assertIn("if (shortClick) OpenChatPanel();", self.avatar)
        self.assertIn("rightHeld = true;\n            OpenRadialMenu(rightPressScreen);", self.avatar)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", self.avatar)

    def test_dock_uses_same_radial_entry_point(self):
        self.assertIn("SummonAvatar, QuickRecallHide, OpenRadialMenu,", self.avatar)

    def test_overlay_has_click_through_and_release_cleanup(self):
        self.assertIn("WsExTransparent | WsExNoActivate | WsExToolWindow", self.radial)
        self.assertIn("pointerPoll.Stop();", self.radial)
        self.assertIn("if ((Control.MouseButtons & MouseButtons.Right) == 0)", self.radial)
        self.assertIn("if (category.HasValue)", self.radial)
        self.assertIn("selectCategory(category.Value, pointer);", self.radial)

    def test_six_categories_and_dead_zone(self):
        for name in ("Pose", "Tools", "Productivity", "ChatVoice", "Character", "Settings"):
            self.assertIn("AvatarRadialCategory." + name, self.radial)
        self.assertIn("distance < innerRadius || distance > outerRadius", self.radial)
        self.assertIn("AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold)", self.radial)

    def test_tools_and_productivity_cannot_bypass_permission(self):
        self.assertNotIn("SafeToolRegistry", self.radial)
        self.assertNotIn("WriteGuiPacket", self.radial)
        self.assertIn('Add("Buka menu Tools (/) di chat", OpenChatIfNeeded, assistantEnabled);', self.avatar)
        self.assertIn('Add("Todo — integrasi UI menyusul", () => { }, false);', self.avatar)


if __name__ == "__main__":
    unittest.main()
