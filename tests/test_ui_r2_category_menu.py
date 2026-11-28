"""UI-R2 source contract tests; never substitute for Windows WinForms tests."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class RadialCategoryContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.menu = (ROOT / "AvatarCategoryMenu.cs").read_text(encoding="utf-8")
        cls.chat = (ROOT / "ChatPanel.cs").read_text(encoding="utf-8")
        cls.radial = (ROOT / "AvatarRadialMenu.cs").read_text(encoding="utf-8")

    def test_six_categories_share_one_box(self):
        self.assertIn("new AvatarCategoryMenu(category, point, DeviceDpi, entries,", self.avatar)
        self.assertIn("BuildRadialCategoryItems(category)", self.avatar)
        for item in ("Pose", "Tools", "Productivity", "ChatVoice", "Character", "Settings"):
            self.assertIn("AvatarRadialCategory." + item, self.avatar)
            self.assertIn("AvatarRadialCategory." + item, self.menu)

    def test_pose_actions_still_use_existing_dispatcher_and_guards(self):
        for command in ('"perch-taskbar"', '"lay-window"', '"sleep"', '"wake"',
                        '"dance"', '"glitch"', '"teleport"', '"face-left"',
                        '"up"', '"down"', '"hide"'):
            self.assertIn(command, self.avatar)
        self.assertIn("() => RunEmoteAction(command)", self.avatar)
        self.assertIn("CanPlayCapriEmote", self.avatar)
        self.assertIn("CapriClip", self.avatar)
        self.assertIn("stayTeleport = !stayTeleport", self.avatar)
        self.assertIn("stayWalking = !stayWalking", self.avatar)

    def test_tools_reuse_chat_palette_with_backend_approval(self):
        self.assertIn("chatPanel?.OpenToolPaletteFromRadial();", self.avatar)
        self.assertIn("internal void OpenToolPaletteFromRadial()", self.chat)
        self.assertIn("OpenToolMenu();", self.chat)
        self.assertIn("if (!item.Available)", self.menu)
        self.assertNotIn("SafeToolRegistry", self.menu)
        self.assertNotIn("WriteGuiPacket", self.menu)

    def test_productivity_is_bounded_read_only_navigation(self):
        for item in ("Calendar", "Notes", "Todo", "Reminders"):
            self.assertIn('Add("Produktivitas lokal", "' + item + '"', self.avatar)
        self.assertIn("Execute != null && (CanExecute?.Invoke() ?? true)", self.menu)
        self.assertIn("CanOpenProductivity", self.avatar)
        self.assertIn('type = "productivity.request"', self.avatar)

    def test_escape_focus_loss_and_scroll(self):
        self.assertIn("keyData == Keys.Escape", self.menu)
        self.assertIn("Deactivate +=", self.menu)
        self.assertIn("AutoScroll = true", self.menu)
        self.assertIn("TabStop = true", self.menu)
        self.assertIn("AvatarCategoryLayout.Clamp(", self.menu)
        self.assertIn("categoryMenu?.Close();", self.avatar)

    def test_click_rechecks_availability_and_toggles_can_stay_open(self):
        self.assertIn("if (!item.Available)", self.menu)
        self.assertIn("if (!item.KeepOpen) Close();", self.menu)
        self.assertIn("if (item.KeepOpen && !IsDisposed)", self.menu)
        self.assertIn("IsChecked()", self.menu)

    def test_short_right_click_and_radial_release_unchanged(self):
        # G25/Capri Quick Input replaces the old universal ChatPanel click.
        # Check the actual mouse-up branch, not an obsolete exact string.
        mouse_up = self.avatar.split("protected override void OnMouseUp(", 1)[1].split(
            "protected override void OnMouseCaptureChanged(", 1)[0]
        self.assertIn("if (shortClick)", mouse_up)
        self.assertIn('if (packId == "capri-desktop") OpenCapriQuickInput();', mouse_up)
        self.assertIn("else OpenChatPanel();", mouse_up)
        self.assertIn("if (rightHeld) radialMenu?.Complete(Control.MousePosition);", mouse_up)
        self.assertIn("selectCategory(category.Value, pointer);", self.radial)


if __name__ == "__main__":
    unittest.main()
