"""H39-NE1B2: provider Settings UI, secret handling and explicit routing.

Synthetic offline tests only. These checks never read a real .env, key,
camera, audio, memory, or network.
"""
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from satou.core.groq_chat_gateway_h39 import state
from satou.voice.engine import VoiceEngine, VoicePhase

ROOT = Path(__file__).resolve().parents[1]


class ProviderSettingsSourceContracts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.form = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(encoding="utf-8")
        cls.storage = (ROOT / "apps/satou-desktop/ProviderSettingsStore.cs").read_text(encoding="utf-8")
        cls.theme = (ROOT / "apps/satou-desktop/SettingsVisualTheme.cs").read_text(encoding="utf-8")
        cls.feed = (ROOT / "satou/desktop_bridge/voice_feed.py").read_text(encoding="utf-8")
        cls.engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        cls.settings = (ROOT / "satou/settings.py").read_text(encoding="utf-8")

    def test_settings_has_real_provider_page(self):
        self.assertIn('AddPage(BuildProviderSettings());', self.form)
        self.assertIn('NewPage("Providers & API Keys")', self.form)
        self.assertIn('"Providers & API Keys" => "Providers & Keys"', self.theme)

    def test_password_ui_never_prefills_existing_secrets(self):
        self.assertIn("UseSystemPasswordChar = true", self.form)
        self.assertIn('Text = ""', self.form)
        self.assertIn('ProviderSettingsStore.Presence(projectRoot)', self.form)
        self.assertIn('entry.Clear();', self.form)
        self.assertIn('******** (tersimpan)', self.form)
        self.assertIn("••••••••  Tersimpan", self.form)
        self.assertNotIn('Text = initialValues["GROQ_API_KEY"]', self.form)

    def test_all_five_providers_have_independent_key_slots(self):
        for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "TAVILY_API_KEY",
                     "SERPAPI_KEY", "SUPERAPI_API_KEY"):
            with self.subTest(name=name):
                self.assertIn('"' + name + '"', self.storage)
                self.assertIn('"' + name + '"', self.form)

    def test_superapi_is_not_substituted_for_serpapi(self):
        self.assertIn('("SUPERAPI_API_KEY", "SuperAPI key",', self.form)
        self.assertIn('("SERPAPI_KEY", "SerpAPI key",', self.form)
        self.assertIn('provider SuperAPI belum terintegrasi', self.form)

    def test_secret_values_not_returned_to_ui(self):
        self.assertIn('Dictionary<string, bool> Presence', self.storage)
        self.assertIn('result[key] = value.Length > 0;', self.storage)
        self.assertNotIn('Dictionary<string, string> ReadKeys(', self.storage)

    def test_secret_write_bounded_local_and_no_network(self):
        self.assertIn('ValidKeyValue.IsMatch(value)', self.storage)
        self.assertIn('FileAttributes.ReparsePoint', self.storage)
        self.assertIn('new UTF8Encoding(false)', self.storage)
        self.assertIn('File.Move(temp, path, overwrite: true)', self.storage)
        self.assertIn('File.Delete(temp)', self.storage)
        self.assertNotIn('HttpClient(', self.storage)

    def test_existing_env_fields_unrelated_are_preserved(self):
        self.assertIn('if (!updates.ContainsKey(name)) continue;', self.storage)
        self.assertIn('var seen = new HashSet<string>', self.storage)
        self.assertIn('lines.RemoveAt(i--); // only duplicate edited keys', self.storage)

    def test_mask_is_not_misrepresented_as_encryption(self):
        self.assertIn('bukan terenkripsi', self.form)
        self.assertIn('This is masking, NOT encryption-at-rest', self.storage)

    def test_mode_selector_local_cloud_auto_and_legacy(self):
        self.assertIn('"legacy", "local", "cloud", "auto"', self.form)
        self.assertIn('SATOU_CAPRI_CHAT_ROUTE', self.storage)
        self.assertIn('capri_chat_route: str = os.getenv(', self.settings)
        self.assertIn('["SATOU_GROQ_CHAT_ENABLED"]', self.storage)
        self.assertIn('if (route != "legacy")', self.storage)

    def test_search_provider_is_independent_and_non_authorizing(self):
        self.assertIn('string[] searchIds = { "tavily", "serpapi", "google_legacy", "brave" }', self.form)
        self.assertIn('ProviderSettingsStore.SearchProvider(projectRoot)', self.form)
        self.assertIn('searchProvider: searchIds[Math.Max(0, search.SelectedIndex)]', self.form)
        self.assertIn('updates["SATOU_SEARCH_PROVIDER"] = searchProvider;', self.storage)

    def test_revoke_live_groq_when_removing_key_or_selecting_local(self):
        self.assertIn('revokeGroq?.Invoke("off")', self.form)
        avatar = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        self.assertIn('onRevokeGroq: action => action == "off" &&', avatar)
        self.assertIn('ProviderSettingsStore.Route(FindProjectRoot()) == "local"', avatar)

    def test_ui_settings_do_not_auto_authorize_cloud(self):
        self.assertIn('dialog izin eksplisit', self.form)
        self.assertIn('mengatur teks yang diketik, bukan F9', self.form)
        self.assertNotIn('groq.control', self.form)
        self.assertIn('route not in ("legacy", "cloud", "auto")', self.engine)

    def test_python_gui_child_does_not_inherit_provider_keys(self):
        self.assertIn('for secret_name in (', self.feed)
        self.assertIn('env.pop(secret_name, None)', self.feed)
        for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "SERPAPI_KEY",
                     "TAVILY_API_KEY", "SUPERAPI_API_KEY"):
            self.assertIn('"' + name + '"', self.feed)

    def test_route_only_affects_typed_capri_not_workspace(self):
        self.assertIn('route in ("local", "cloud", "auto")', self.engine)
        self.assertIn('cloud_allowed = route != "local" and session.active', self.engine)
        self.assertIn('not request_id.startswith("chat-ws-")', self.engine)
        self.assertIn('process_local_only_turn(self.assistant, text)', self.engine)
        self.assertIn('self.assistant.reply_stream(text, cancel=cancel)', self.engine)


class ProviderRoutingRuntimeTests(TestCase):
    def fixture(self, route):
        import queue
        settings = SimpleNamespace(
            character_id="capri", capri_chat_route=route,
            tts_backend="none", llm_streaming=False,
            supertonic_live_stream=False,
        )
        ai = SimpleNamespace(settings=settings)
        responses = []
        class Feed:
            def publish_result(self, ident, message, *, error=False):
                responses.append(("answer", message, error))
            def publish_chat_backend(self, ident, backend):
                responses.append(("backend", backend))
        eng = VoiceEngine.__new__(VoiceEngine)
        eng.settings = settings
        eng.assistant = ai
        eng.events = queue.Queue()
        eng._await_confirmation_audio_idle = lambda: False
        return eng, ai, Feed(), responses

    def test_local_mode_rejects_active_cloud_even_if_session_left_on(self):
        eng, ai, feed, responses = self.fixture("local")
        state(ai).active = True
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn") as cloud, \
             patch("satou.core.groq_chat_gateway_h39.process_local_only_turn",
                   return_value=("jawaban lokal", "qwen-local-manual")) as local:
            eng._process_gui_chat("chat-test", "Halo", threading.Event(), feed)
        cloud.assert_not_called()
        local.assert_called_once_with(ai, "Halo")
        self.assertEqual(responses[0], ("backend", "qwen-local-manual"))

    def test_auto_without_cloud_consent_is_local(self):
        eng, ai, feed, responses = self.fixture("auto")
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn") as cloud, \
             patch("satou.core.groq_chat_gateway_h39.process_local_only_turn",
                   return_value=("jawaban Qwen", "qwen-local-manual")) as local:
            eng._process_gui_chat("chat-test", "Halo", threading.Event(), feed)
        cloud.assert_not_called()
        local.assert_called_once_with(ai, "Halo")

    def test_cloud_without_cloud_consent_is_local(self):
        eng, ai, feed, responses = self.fixture("cloud")
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn") as cloud, \
             patch("satou.core.groq_chat_gateway_h39.process_local_only_turn",
                   return_value=("jawaban Qwen", "qwen-local-manual")) as local:
            eng._process_gui_chat("chat-test", "Halo", threading.Event(), feed)
        cloud.assert_not_called()
        local.assert_called_once_with(ai, "Halo")

    def test_auto_after_owner_consent_uses_privacy_gateway(self):
        eng, ai, feed, responses = self.fixture("auto")
        state(ai).active = True
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                   return_value=("jawaban sintetis", "groq")) as cloud:
            eng._process_gui_chat("chat-test", "Halo", threading.Event(), feed)
        cloud.assert_called_once()
        self.assertEqual(responses[0], ("backend", "groq"))

    def test_explicit_local_route_works_without_prior_groq_session(self):
        from satou.core.groq_chat_gateway_h39 import process_local_only_turn
        calls = []
        def local_chat(model, messages, **kwargs):
            calls.append(model)
            return "Jawaban lokal sintetis"
        for route in ("local", "cloud", "auto"):
            with self.subTest(route=route):
                ai = SimpleNamespace(
                    settings=SimpleNamespace(
                        character_id="capri", capri_chat_route=route,
                        capri_chat_model="",
                    ),
                    local=SimpleNamespace(
                        base_url="http://127.0.0.1:11434", chat=local_chat,
                    ),
                )
                self.assertFalse(state(ai).active)
                self.assertFalse(state(ai).local_only)
                answer, backend = process_local_only_turn(ai, "Halo Capri!")
                self.assertEqual((answer, backend),
                                 ("Jawaban lokal sintetis", "qwen-local-manual"))
        self.assertEqual(calls, ["qwen3.5:4b-q4_K_M"] * 3)

    def test_explicit_model_override_is_restricted_to_local_ollama(self):
        from satou.core.groq_chat_gateway_h39 import process_local_only_turn
        calls = []
        ai = SimpleNamespace(
            settings=SimpleNamespace(
                character_id="capri", capri_chat_route="local",
                capri_chat_model="qwen3.5:4b-q4_K_M",
            ),
            local=SimpleNamespace(
                base_url="http://127.0.0.1:11434",
                chat=lambda model, messages, **kwargs:
                    calls.append(model) or "Local response",
            ),
        )
        self.assertEqual(process_local_only_turn(ai, "Halo!")[0], "Local response")
        self.assertEqual(calls, ["qwen3.5:4b-q4_K_M"])

    def test_legacy_local_only_still_requires_terminal_off(self):
        from satou.core.groq_chat_gateway_h39 import process_local_only_turn
        ai = SimpleNamespace(
            settings=SimpleNamespace(character_id="capri",
                                     capri_chat_route="legacy"),
        )
        with self.assertRaises(ValueError):
            process_local_only_turn(ai, "Halo!")

    def test_local_route_denies_groq_enable_event(self):
        from test_h39ne1b_groq_desktop_control import engine_fixture, IDENT
        eng, ai, feed = engine_fixture()
        eng.settings.capri_chat_route = "local"
        with patch("satou.core.groq_chat_gateway_h39.start") as enable:
            eng._handle_gui_groq_control((IDENT, "on", True, feed))
        enable.assert_not_called()
        self.assertEqual(feed.events[-1], (IDENT, False, "not_allowed"))


if __name__ == "__main__":
    import unittest
    unittest.main()
