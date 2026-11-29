"""C4.3 source-invariant tests; no camera, GUI, model, or personal files.

True geometry/timeout behavior is covered by Satou.Desktop.Smoke.csproj.
These checks guard the UI wiring which headless tests cannot instantiate.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


def code(file):
    return (ROOT / file).read_text(encoding="utf-8")


class CapriDockBubbleWiringTests(unittest.TestCase):
    def test_no_old_answer_resurrection_on_avatar_hover(self):
        avatar = code("AvatarForm.cs")
        self.assertNotIn("ShowRememberedCapriAnswer", avatar)
        self.assertNotIn("RestartDisplay(", avatar)
        self.assertNotIn("capriHasLastAnswer", avatar)
        self.assertIn("Only an incoming new reply can show a bubble", avatar)

    def test_visual_expiry_clears_cached_answer_not_chat_history(self):
        bubble = code("CapriAnswerBox.cs")
        body = bubble.split("private void ClearExpiredAnswer()", 1)[1]
        body = body.split("internal void Follow(", 1)[0]
        for exact in ('Hide();', 'fullText = "";', 'shownText = "";',
                      'finalAt = -1;', 'final = false;'):
            self.assertIn(exact, body)
        self.assertNotIn("ChatPanel.", body)
        self.assertNotIn("chatPanel.", body)
        self.assertIn("ClearExpiredAnswer();", bubble)

    def test_owner_setting_speaks_about_hard_expiry_and_history(self):
        settings = code("SettingsForm.cs")
        prefs = code("ChatPreferences.cs")
        self.assertIn("var answerHide = Number(0, 600,", settings)
        self.assertIn("Bubble auto-clear (detik)", settings)
        self.assertIn("hover avatar tidak memunculkan jawaban lama", settings)
        self.assertIn("Chat / All Chat tetap menyimpan riwayat", settings)
        self.assertIn("AnswerHideSeconds is >= 0 and <= 600", prefs)
        self.assertIn("hideSeconds = Math.Clamp(seconds, 0, 600)", code("CapriAnswerBox.cs"))

    def test_avatar_topmost_on_depends_on_owner_setting_not_bubble(self):
        avatar = code("AvatarForm.cs")
        self.assertIn('? requestedTopmost', avatar)
        self.assertIn("CompanionScenePolicy.AvatarAboveOwnDock(", avatar)
        self.assertIn("capriAnswerBox.VisibleChanged +=", avatar)
        self.assertIn("HwndTopmost", avatar)
        self.assertNotIn('bool effective = packId == "capri-desktop" ||', avatar)
        self.assertNotIn("capriReviewBubbleActive &&", avatar.split(
            "private void EnsureTopmost(", 1)[1].split(
            "private static void ReassertCapriOverlay(", 1)[0])

    def test_overlay_uses_avatar_as_owner_not_dock(self):
        avatar = code("AvatarForm.cs")
        self.assertIn("capriAnswerBox.ShowAnswerNear(visual, screen, this,", avatar)
        self.assertNotIn("ShowAnswerNear(visual, screen, (Form?)dock", avatar)
        self.assertNotIn("Screen.FromControl(this).WorkingArea, (Form?)dock ?? this",
                         avatar)
        self.assertIn("VisibleCapriDockObstacle()", avatar)

    def test_both_controls_receive_dock_obstacle(self):
        hover = code("CapriHoverBar.cs")
        composer = code("CapriQuickComposer.cs")
        placement = code("CapriChatPlacement.cs")
        self.assertIn("dockObstacle: dockObstacle", hover)
        self.assertIn("Hover(avatar, overlay, workArea, 12, -12, dockObstacle)", placement)
        self.assertIn("dockObstacle", composer)
        self.assertIn("ClearDock(new Point(x, below))", placement)
        self.assertIn("ClearDock(new Point(x, above))", placement)

    def test_theme_avatar_gesture_and_cloud_routing_untouched_by_policies(self):
        placement = code("CapriChatPlacement.cs")
        bubble = code("CapriAnswerBox.cs")
        policy = code("CapriAnswerVisibilityPolicy.cs")
        for text in (placement, bubble, policy):
            for unsafe in ("http://", "https://", "groq.com", "VideoCapture(",
                           "SetCursorPos(", "SendInput(", "File.WriteAllText("):
                self.assertNotIn(unsafe, text)


if __name__ == "__main__":
    unittest.main()
