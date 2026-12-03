"""CUI initial source contracts; no native runtime or device access."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps" / "satou-desktop"

class CapabilityIntegrationContracts(unittest.TestCase):
    def test_closed_gesture_aliases(self):
        source = (DESKTOP / "CapriCapabilityIntentPolicy.cs").read_text(encoding="utf-8")
        for alias in ("start gesture", "aktifkan gesture", "stop gesture",
                      "matikan gesture", "status gesture"):
            self.assertIn('"' + alias + '"', source)
        self.assertIn("char.IsControl", source)
        self.assertIn('EndsWith("?", StringComparison.Ordinal)', source)
        self.assertIn("_ => null", source)

    def test_chat_routes_before_model(self):
        panel = (DESKTOP / "ChatPanel.cs").read_text(encoding="utf-8")
        form = (DESKTOP / "AvatarForm.CapriAvatarCommand.cs").read_text(encoding="utf-8")
        self.assertLess(panel.index("avatarCommand(question)"), panel.index('question.StartsWith("/plan"'))
        self.assertIn('CapriCapabilityIntentPolicy.GestureAction(text)', form)
        self.assertIn('"start" => RequestCapriGestureStart()', form)
        self.assertIn('"stop" => gestureProcess.Stop()', form)

    def test_start_reuses_existing_owner_consent(self):
        form = (DESKTOP / "AvatarForm.cs").read_text(encoding="utf-8")
        method = form.split("private string RequestCapriGestureStart()", 1)[1].split(
            "private void OpenPcControlFromChat()", 1)[0]
        self.assertIn("CapriGestureStartFlow.PromptAndStart(", method)
        self.assertIn("CapriGesturePreferences.Load(root)", method)
        self.assertIn("StartGestureWithMicConsent(root, prefs, consent)", method)
        self.assertIn("gestureProcess.IsRunning", method)
        self.assertIn("return outcome;", method)

if __name__ == "__main__":
    unittest.main()
