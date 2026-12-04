"""H39-NE1D.1: saved provider preference is never cloud authorization.

Source-level desktop contracts are offline and do not launch an LLM, GUI, or
microphone. Python function-level warmup is checked with synthetic doubles.
"""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]


class StartupProviderLifecycleTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(encoding="utf-8")
        cls.avatar = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        cls.env = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text(encoding="utf-8")

    def test_saved_preference_is_closed_enum_not_authorization(self):
        self.assertIn('["SATOU_CAPRI_PROVIDER_PREFERENCE"] = "groq"', self.env)
        self.assertIn('["SATOU_GROQ_CHAT_ENABLED"] = "false"', self.env)
        self.assertIn('"SATOU_CAPRI_PROVIDER_PREFERENCE" => value is "local" or "groq"', self.env)
        self.assertIn('["SATOU_CAPRI_PROVIDER_PREFERENCE"] = action == "on" ? "groq" : "local"', self.avatar)
        self.assertIn('["SATOU_GROQ_CHAT_ENABLED"] = action == "on" ? "true" : "false"', self.avatar)
        self.assertIn('explicit_confirmation=confirmed', (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8"))
        self.assertIn('MessageBoxDefaultButton.Button3', self.avatar)

    def test_dropdown_can_show_preference_while_cloud_stays_inactive(self):
        self.assertIn('SafeEnvSettings.Read(projectRoot)', self.settings)
        self.assertIn('preferredRoute == "groq" ? 1 : 0', self.settings)
        self.assertIn('readCloudActive?.Invoke() == true ? 1 :', self.settings)
        self.assertIn('Pilihan Local yang disimpan dihormati saat startup', self.settings)
        self.assertIn('requestCloudRoute(action)', self.settings)

    def test_capri_desktop_does_not_preload_legacy_chat_model(self):
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = SimpleNamespace(
            warmup_voice=True, character_id="capri", profile=True,
            stt_model="small", stt_device="cpu", stt_compute="int8",
            tts_backend="windows")
        engine._visual_feed = object()
        engine._model = None
        engine.assistant = SimpleNamespace(local=SimpleNamespace(preload=Mock()))
        with patch.dict("sys.modules", {"faster_whisper": SimpleNamespace(WhisperModel=Mock())}), \
             patch("satou.voice.tts.warmup_piper", return_value=None), \
             patch("satou.voice.tts.tts_backend", return_value="windows"), \
             patch("satou.voice.voice_profiles.selected_piper_model", return_value=""), \
             patch("builtins.print"):
            engine.warmup()
        engine.assistant.local.preload.assert_not_called()
        self.assertIsNotNone(engine._model)

    def test_legacy_terminal_behavior_unchanged(self):
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = SimpleNamespace(
            warmup_voice=True, character_id="satou", profile=True,
            stt_model="small", stt_device="cpu", stt_compute="int8",
            tts_backend="windows", chat_model="synthetic:4b",
            satou_chat_model="", keep_alive="30m", num_ctx=2048)
        engine._visual_feed = None
        engine._model = None
        engine.assistant = SimpleNamespace(local=SimpleNamespace(preload=Mock(return_value={})))
        with patch.dict("sys.modules", {"faster_whisper": SimpleNamespace(WhisperModel=Mock())}), \
             patch("satou.voice.tts.warmup_piper", return_value=None), \
             patch("satou.voice.tts.tts_backend", return_value="windows"), \
             patch("satou.voice.voice_profiles.selected_piper_model", return_value=""), \
             patch("builtins.print"):
            engine.warmup()
        engine.assistant.local.preload.assert_called_once()

    def test_qwen_fallback_does_not_implicitly_revoke_groq_consent(self):
        chat = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8")
        owner = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(encoding="utf-8")
        self.assertIn('CAPRI // GROQ · QWEN FALLBACK', chat)
        self.assertIn('lastChatBackend == "qwen"', chat)
        self.assertIn('return _local_fallback(ai, text), "qwen-local-cooldown"', owner)
        self.assertIn('return _local_fallback(ai, text), "qwen-local-privacy"', owner)
        self.assertIn('current.cooldown_until = clock + (', owner)
        self.assertIn('reason is ("enabled" or "disabled" or "already_off")', self.settings)

    def test_remembered_approval_is_explicit_revocable_and_owner_ack_bounded(self):
        self.assertIn('["SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"] = "false"', self.env)
        self.assertIn('or "SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"', self.env)
        self.assertIn('rememberGroqOnCurrentApply = consent == DialogResult.Yes;', self.avatar)
        self.assertIn('groqStartupChecked = true;', self.avatar)
        self.assertIn('TryStartPreferredGroq();', self.avatar)
        startup = self.avatar.split("private void TryStartPreferredGroq()", 1)[1]
        startup = startup.split("private bool SendCapriVoiceConfirmation", 1)[0]
        self.assertIn('GetValueOrDefault("SATOU_CAPRI_PROVIDER_PREFERENCE") != "groq"', startup)
        self.assertIn('GetValueOrDefault("GROQ_API_KEY")) return;', startup)
        self.assertIn('GetValueOrDefault("SATOU_CAPRI_GROQ_REMEMBERED_CONSENT") == "true"', startup)
        self.assertIn('GetValueOrDefault("SATOU_GROQ_CHAT_ENABLED") == "true"', startup)
        self.assertIn('SendGroqControl("on");', startup)
        self.assertIn('RequestGroqToggle("on");', startup)
        self.assertIn('action == "on" && rememberGroqOnCurrentApply ? "true" : "false"', self.avatar)
        self.assertIn('pendingGroqRequestId = ident;', self.avatar)
        self.assertIn('MessageBoxButtons.YesNoCancel', self.avatar)
        self.assertIn('MessageBoxDefaultButton.Button3', self.avatar)
        self.assertIn('if (pendingGroqRequestId != ident || closing', self.avatar)
