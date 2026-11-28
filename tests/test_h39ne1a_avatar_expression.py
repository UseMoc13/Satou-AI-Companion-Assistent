"""Source-level NE1-A guard checks; WinForms build/smoke still required."""
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class NaturalExpressionContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.behavior = (APP / "CompanionBehavior.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")

    def test_safely_bounded_completion_reactions(self):
        self.assertIn('["chat.reply.final"] = new("attentive", "none", 28, 850, 1800)', self.behavior)
        self.assertIn('["chat.reply.error"] = new("concerned", "none", 45, 1100, 2000)', self.behavior)

    def test_partials_do_not_trigger_animation(self):
        self.assertIn("bool firstFinal = final && (!capriLastAnswerFinal ||", self.avatar)
        self.assertIn('TriggerVisual(error ? "chat.reply.error" : "chat.reply.final")', self.avatar)
        self.assertIn("if (firstFinal && Visible && CanShowPassiveCapriAnswer())", self.avatar)

    def test_legacy_voice_and_preferences_still_override(self):
        self.assertIn('if (!preferences.EnableReactions || voicePhase != "idle"', self.behavior)
        self.assertIn('if (!companionEnabled || motionMode == "static") return;', self.avatar)

    def test_no_text_is_sent_into_visual_event(self):
        self.assertNotIn('TriggerVisual(answer)', self.avatar)
        self.assertNotIn('TryReact(answer', self.avatar)
        self.assertIn('bool firstFinal = final', self.avatar)

    def test_clicked_and_summoned_reactions_remain(self):
        self.assertIn('["avatar.clicked"]', self.behavior)
        self.assertIn('["avatar.summoned"]', self.behavior)
        self.assertIn('["chat.opened"]', self.behavior)


if __name__ == "__main__":
    unittest.main()
