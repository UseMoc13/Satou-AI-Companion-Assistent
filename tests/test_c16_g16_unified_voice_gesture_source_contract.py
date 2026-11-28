"""C16-G16 non-device source wiring checks.

These are static contracts, not evidence of real voice/webcam functionality.
Never open the webcam, microphone, GUI or Windows mouse during this suite.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class UnifiedCapriSourceContractTests(unittest.TestCase):
    def test_one_entry_launcher_builds_fresh_gui_and_uses_managed_voice(self):
        launcher = read("Start-Capri-Full.cmd")
        self.assertIn("dotnet build", launcher)
        self.assertIn("python main.py --voice --avatar --character capri", launcher)
        self.assertIn("if errorlevel 1", launcher)
        self.assertNotIn("--capri-gesture-g15", launcher)

    def test_gesture_page_reuses_existing_chat_history_and_mic_buttons(self):
        ui = read("apps/satou-desktop/SettingsForm.cs")
        for item in (
            "VOICE & CHAT // SATU SESI CAPRI",
            'VoiceAction("BUKA CHAT", openUnifiedChat',
            'VoiceAction("ALL CHAT", openUnifiedHistory',
            'VoiceAction("MIC · MULAI/KIRIM", toggleUnifiedMic',
            "canUseUnifiedMic?.Invoke() == true",
        ):
            self.assertIn(item, ui)

    def test_avatar_delegates_to_existing_one_chat_one_mic(self):
        avatar = read("apps/satou-desktop/AvatarForm.cs")
        self.assertIn("OpenAllChatPanel();", avatar)
        self.assertIn("else OpenChatPanel();", avatar)
        self.assertIn("ToggleCapriMicrophone,", avatar)
        self.assertIn("CapriUnifiedSessionPolicy.CanUseMic(", avatar)
        self.assertIn("CapriUnifiedSessionPolicy.VoiceStatus(", avatar)

    def test_preview_mic_and_voice_ready_are_fail_closed(self):
        policy = read("apps/satou-desktop/CapriUnifiedSessionPolicy.cs")
        self.assertIn('if (!managedCapri)', policy)
        self.assertIn('if (!voiceReady)', policy)
        self.assertIn("CapriMicControlPolicy.CanRequest(", policy)
        self.assertNotIn("Process.Start(", policy)
        self.assertNotIn("voice.control", policy)

    def test_gesture_requires_separate_owner_consent_and_stop(self):
        avatar = read("apps/satou-desktop/AvatarForm.cs")
        controller = read("apps/satou-desktop/CapriGestureProcess.cs")
        # G20.2/G23.3n replaced the obsolete G15 consent prompt:
        # one human-clicked, per-session START authorizes desktop input and,
        # when explicitly selected, Mic Hold-to-Talk. Do not regress to
        # silent process launch or the pre-G20 fixed text assertion.
        self.assertIn("CapriGestureStartFlow.PromptAndStart(", avatar)
        self.assertIn("StartGestureWithMicConsent(", avatar)
        self.assertIn("root, preferences, confirmedToken, preferences.HoldToTalkEnabled", avatar)
        self.assertIn(": StartGestureWithMicConsent(root, prefs, consent)", avatar)
        self.assertIn(": StartGestureWithMicConsent(FindProjectRoot(), value, consent)", avatar)
        self.assertIn("gestureProcess.RequestShutdown()", avatar)
        self.assertIn('internal const string Consent = "Mulai Gesture";', controller)
        self.assertIn("if (confirmedSessionToken != Consent)", controller)
        self.assertIn("if (preferences.HoldToTalkEnabled && !micConsent)", controller)
        self.assertIn('internal const string StopCommand = "STOP GESTURE G15";', controller)


if __name__ == "__main__":
    unittest.main()
