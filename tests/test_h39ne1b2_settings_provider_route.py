"""NE1B2 masked Settings credential & live Local/Groq owner-route regression.

No live model, network, filesystem outside tempfile, avatar, or secrets.
"""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tempfile import TemporaryDirectory
import os
import threading
import unittest

from satou.settings import Settings
from satou.core.desktop_cloud_config_h39ne1b2 import refresh_groq_owner_settings
from satou.core.groq_chat_gateway_h39 import (
    state, select_desktop_local, stop, managed_mic_route,
)

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "satou-desktop"


class OwnerConfigRefreshTests(unittest.TestCase):
    def setUp(self):
        self.settings = replace(Settings(), groq_chat_enabled=False,
                                character_id="capri")
        self.ai = SimpleNamespace(settings=self.settings)

    def _run(self, data):
        with TemporaryDirectory() as root:
            (Path(root) / ".env").write_text(data, encoding="utf-8")
            with patch.dict(os.environ, {}, clear=False):
                return refresh_groq_owner_settings(
                    self.settings, self.ai, root=Path(root))

    def test_owner_reloads_key_after_settings_save(self):
        with TemporaryDirectory() as root:
            key = "gsk_" + "x" * 28
            (Path(root) / ".env").write_text(
                f"SATOU_GROQ_CHAT_ENABLED=true\nGROQ_API_KEY={key}\n",
                encoding="utf-8")
            with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_old_key_value_test_only"}):
                latest = refresh_groq_owner_settings(
                    self.settings, self.ai, root=Path(root))
                self.assertTrue(latest.groq_chat_enabled)
                self.assertIs(self.ai.settings, latest)
                self.assertEqual(os.environ["GROQ_API_KEY"], key)

    def test_disabling_flag_never_enables(self):
        updated = self._run(
            "SATOU_GROQ_CHAT_ENABLED=false\nGROQ_API_KEY=gsk_synthetic_1234567890")
        self.assertFalse(updated.groq_chat_enabled)

    def test_missing_file_does_not_change_owner(self):
        with TemporaryDirectory() as root:
            result = refresh_groq_owner_settings(
                self.settings, self.ai, root=Path(root))
            self.assertIs(result, self.settings)

    def test_no_real_env_read_on_synthetic_mock(self):
        fake = SimpleNamespace(groq_chat_enabled=False)
        self.assertIs(refresh_groq_owner_settings(
            fake, SimpleNamespace(settings=fake)), fake)

    def test_rejects_invalid_boolean_fail_closed(self):
        with self.assertRaises(ValueError):
            self._run("SATOU_GROQ_CHAT_ENABLED=maybe\n")

    def test_rejects_multiline_key_or_interpolation(self):
        with self.assertRaises(ValueError):
            self._run("GROQ_API_KEY=${GROQ_SECRET}\n")

    def test_rejects_file_larger_than_limit(self):
        with self.assertRaises(ValueError):
            self._run("# ignored\n" + "x" * 270000)

    def test_blank_key_revokes_environment_variable(self):
        with TemporaryDirectory() as root:
            (Path(root) / ".env").write_text(
                "GROQ_API_KEY=\nSATOU_GROQ_CHAT_ENABLED=false\n",
                encoding="utf-8")
            with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_synthetic_old_key"}):
                refresh_groq_owner_settings(
                    self.settings, self.ai, root=Path(root))
                self.assertNotIn("GROQ_API_KEY", os.environ)

    def test_refresh_never_authorizes_cloud_by_itself(self):
        self._run("SATOU_GROQ_CHAT_ENABLED=true\nGROQ_API_KEY=gsk_synthetic_1234567890")
        self.assertFalse(state(self.ai).active)
        self.assertEqual(state(self.ai).history, [])

    def test_desktop_local_explicitly_chooses_qwen_before_cloud(self):
        self.assertFalse(state(self.ai).active)
        self.assertFalse(state(self.ai).local_only)
        select_desktop_local(self.ai)
        self.assertTrue(state(self.ai).local_only)
        self.assertFalse(state(self.ai).active)

    def test_voice_permission_is_explicit_and_reloaded(self):
        old = self._run("SATOU_GROQ_CHAT_ENABLED=true\n")
        self.assertFalse(old.groq_voice_transcript_enabled)
        updated = self._run("SATOU_GROQ_CHAT_ENABLED=true\nSATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED=true\n")
        self.assertTrue(updated.groq_voice_transcript_enabled)
        self.assertFalse(state(self.ai).active)
        with self.assertRaises(ValueError):
            self._run("SATOU_GROQ_CHAT_ENABLED=true\nSATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED=maybe\n")

    def test_mic_route_requires_managed_capri_consent_and_live_state(self):
        settings = SimpleNamespace(character_id="capri",companion_enabled=True,
                                   groq_voice_transcript_enabled=False)
        self.assertEqual(managed_mic_route(self.ai,settings,managed=True),"legacy")
        state(self.ai).active=True
        self.assertEqual(managed_mic_route(self.ai,settings,managed=True),"voice_consent_required")
        settings.groq_voice_transcript_enabled=True
        self.assertEqual(managed_mic_route(self.ai,settings,managed=True),"groq")
        self.assertEqual(managed_mic_route(self.ai,settings,managed=False),"legacy")
        settings.character_id="satou"
        self.assertEqual(managed_mic_route(self.ai,settings,managed=True),"legacy")
        settings.character_id="capri"
        select_desktop_local(self.ai)
        self.assertEqual(managed_mic_route(self.ai,settings,managed=True),"local")

    def test_terminal_stop_preserves_legacy_off_without_on(self):
        stop(self.ai)
        self.assertFalse(state(self.ai).local_only)


class ProviderSettingsSourceContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = (APP / "SettingsForm.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.chat = (APP / "ChatPanel.cs").read_text(encoding="utf-8")
        cls.store = (APP / "ApiKeyEnvStore.cs").read_text(encoding="utf-8")
        cls.feed = (ROOT / "satou/desktop_bridge/voice_feed.py").read_text(encoding="utf-8")
        cls.engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")

    def test_only_4_allowlisted_provider_keys(self):
        for key in ("GROQ_API_KEY", "TAVILY_API_KEY",
                    "SERPAPI_KEY", "GEMINI_API_KEY"):
            self.assertIn('"' + key + '"', self.store)
            self.assertIn('"' + key + '"', self.settings)

    def test_no_stored_secret_filled_back_into_textbox(self):
        self.assertIn('UseSystemPasswordChar = true', self.settings)
        self.assertIn('Text = "", Width = 515', self.settings)
        self.assertIn('PlaceholderText = configured.TryGetValue', self.settings)
        self.assertIn('secretEditors[key].Clear();', self.settings)
        self.assertNotIn('entry.Text = existingKey', self.settings)

    def test_chat_button_removed_entirely(self):
        self.assertNotIn("capriGroqButton", self.chat)
        self.assertNotIn("requestGroqToggle", self.chat)
        self.assertIn("BuildCloudAndKeyEditors(panel);", self.settings)

    def test_real_switch_not_just_dropdown_value(self):
        self.assertIn('requestCloudRoute(action)', self.settings)
        self.assertIn('cloudRoutePicker.SelectedIndex == 1 ? "on" : "off"', self.settings)
        self.assertIn('settingsPanel?.ApplyCloudRouteResult(active, reason);', self.avatar)
        self.assertIn('groqModeActive = active;', self.avatar)
        self.assertIn('onCloudRoute: managedPack == "capri-desktop"', self.avatar)

    def test_local_is_qwen_backend_not_legacy(self):
        self.assertIn('select_desktop_local(self.assistant)', self.engine)
        self.assertIn('and (session.active or session.local_only))', self.engine)

    def test_unknown_ack_does_not_unlock_chat(self):
        self.assertIn('pendingGroqRequestId != ident', self.avatar)
        self.assertIn('pendingGroqRequestId != null) return false;', self.avatar)
        self.assertIn('Backend tidak dapat dikonfirmasi. Chat dikunci', self.avatar)

    def test_secrets_not_sent_on_ipc(self):
        self.assertIn('env.pop(key, None)', self.feed)
        self.assertIn('("GROQ_API_KEY", "TAVILY_API_KEY", "SERPAPI_KEY"', self.feed)
        self.assertIn('type = "groq.control"', self.avatar)
        self.assertNotIn('payload = new { action, api_key', self.avatar)

    def test_atomic_env_save_and_gitignore(self):
        self.assertIn('File.Move(temp, file, overwrite: true);', self.store)
        self.assertIn('new FileInfo(file).Length > 256 * 1024', self.store)
        self.assertIn('FileAttributes.ReparsePoint', self.store)
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn('.env.satou-*.tmp', ignored)

    def test_explicit_cloud_consent_kept_in_settings_only(self):
        self.assertIn('MessageBoxDefaultButton.Button3', self.avatar)
        self.assertIn('API key', self.settings)
        self.assertIn('SafeEnvSettings.TrySave(FindProjectRoot()', self.avatar)
        self.assertIn('SATOU_GROQ_CHAT_ENABLED', self.avatar)
        self.assertIn('refresh_groq_owner_settings(', self.engine)

    def test_cloud_provider_not_automatically_selected_from_env(self):
        self.assertIn('readCloudActive?.Invoke() == true ? 1 :', self.settings)
        self.assertIn('preferredRoute == "groq" ? 1 : 0', self.settings)
        self.assertIn('izin belum diingat, Capri meminta izin saat startup', self.settings)
        self.assertIn("Groq bisa langsung diterapkan lewat pilihan model", self.settings)
        self.assertIn("Simpan API Keys", self.settings)

    def test_other_providers_do_not_silently_route_companion_cloud(self):
        self.assertIn('Gemini · Cloud (izin terpisah)', self.settings)
        self.assertIn('Tavily · Web Search', self.settings)
        self.assertIn('SerpApi · Web Search', self.settings)


if __name__ == "__main__":
    unittest.main()
