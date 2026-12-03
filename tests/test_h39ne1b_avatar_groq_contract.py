"""H39-NE1B WinForms source contracts: UI origin, typed chat and privacy.

These checks never launch WinForms or contact Groq; a native Windows build and
owner-clicked acceptance remain mandatory.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "satou-desktop"


class GroqDesktopPresentationContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.chat = (APP / "ChatPanel.cs").read_text(encoding="utf-8")
        cls.engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        cls.feed = (ROOT / "satou/desktop_bridge/voice_feed.py").read_text(encoding="utf-8")

    def test_cloud_switch_resides_in_settings_not_capri_chat(self):
        settings = (APP / "SettingsForm.cs").read_text(encoding="utf-8")
        self.assertNotIn('capriGroqButton = MakeButton("LOCAL"', self.chat)
        self.assertNotIn('requestGroqToggle(groqActive ? "off" : "on")', self.chat)
        self.assertIn("BuildCloudAndKeyEditors(panel);", settings)
        self.assertIn('cloudRoutePicker.SelectedIndex == 1 ? "on" : "off"', settings)
        self.assertIn('onCloudRoute: managedPack == "capri-desktop"', self.avatar)

    def test_real_yes_no_warning_is_separate_from_button_press(self):
        self.assertIn('MessageBoxButtons.YesNoCancel, MessageBoxIcon.Warning,', self.avatar)
        self.assertIn('MessageBoxDefaultButton.Button3', self.avatar)
        self.assertIn('Jangan ketik atau ucapkan rahasia atau data sensitif.', self.avatar)
        self.assertIn('SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED',self.avatar)
        self.assertIn('confirmed = action == "on"', self.avatar)
        self.assertIn('pendingGroqRequestId = ident;', self.avatar)

    def test_control_is_not_hidden_in_chat_plain_text(self):
        self.assertIn('type = "groq.control"', self.avatar)
        self.assertIn('bool catalog = ChatPanel.IsCatalogCommand(question);', self.avatar)
        self.assertIn('type = catalog ? "tools.catalog" : "chat.submit"', self.avatar)
        self.assertIn('request_id = requestId,', self.avatar)
        self.assertIn('request_id = ident,', self.avatar)
        self.assertNotIn('"/groq-mode on"', self.avatar)

    def test_ack_is_bound_to_pending_nonce(self):
        self.assertIn('if (pendingGroqRequestId != ident || closing ||', self.avatar)
        self.assertIn('pendingGroqRequestId = null;', self.avatar)
        self.assertIn('chatPanel?.ApplyGroqStatus(active);', self.avatar)

    def test_backend_metadata_is_display_only_and_bounded(self):
        self.assertIn('if (packetType == "chat.backend")', self.avatar)
        self.assertIn('providerValue.GetString() is not ("groq" or "qwen" or "local")', self.avatar)
        self.assertIn('chatPanel?.ApplyGroqReplyBackend(requestId, provider);', self.avatar)
        self.assertIn('awaitingId != requestId', self.chat)
        self.assertIn('feed.publish_chat_backend(request_id, backend)', self.engine)

    def test_character_switch_invalidates_desktop_cloud(self):
        self.assertIn('reset_groq(self.assistant)', self.engine)
        self.assertIn('pendingGroqRequestId = null;', self.avatar)
        self.assertIn('groqActive = false;', self.chat)

    def test_feature_denied_during_voice_or_gesture(self):
        self.assertIn('voicePhase != "idle"', self.avatar)
        self.assertIn('gestureProcess.IsRunning', self.avatar)
        self.assertIn('tool_approval_pending=self._avatar_tool is not None', self.engine)
        self.assertIn('self._managed_gesture_session.session_id is not None', self.engine)

    def test_compatibility_voice_tools_and_workspace_unchanged(self):
        self.assertIn('chunks = self.assistant.reply_stream(', self.engine)
        self.assertIn('text, cancel=cancel,', self.engine)
        self.assertIn('if action in ("gui_chat", "gui_research"):', self.engine)
        self.assertIn('feed.publish_result(request_id, answer)', self.engine)
        self.assertIn('self._offer_workspace_intent(', self.engine)
        self.assertIn('if (not research and feed is self._visual_feed', self.engine)
        self.assertIn('not request_id.startswith("chat-ws-")', self.engine)
        self.assertIn('self._offer_workspace_intent(', self.engine)

    def test_uncertain_consent_blocks_typed_submissions(self):
        self.assertIn('pendingGroqRequestId != null) return false;', self.avatar)
        self.assertIn('Environment.TickCount64 - pendingGroqRequestedAt > 10000', self.avatar)
        self.assertIn('pendingGroqAction == "on"', self.avatar)
        self.assertIn('action = "off", character = "capri"', self.avatar)

    def test_cloud_only_from_managed_reader_and_owner_loop(self):
        self.assertIn('groq_callback = getattr(self, "_on_groq_control", None)', self.feed)
        self.assertIn('validate_gui_groq_control(line)', self.feed)
        self.assertIn('if feed is None or feed is not self._visual_feed:', self.engine)
        self.assertIn('if action == "gui_groq_control":', self.engine)


if __name__ == "__main__":
    unittest.main()
