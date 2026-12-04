"""Local C7A intent preview: accuracy, provenance and non-execution."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.tools.capri_natural_intent_h36c7a import (
    IntentPreview, classify_natural_intent, preview_for_typed_chat, preview_receipt,
)


def settings(**overrides):
    values = dict(character_id="capri", assistant_enabled=True,
                  capri_natural_intent_shadow_enabled=True)
    values.update(overrides)
    return SimpleNamespace(**values)


class IntentTests(unittest.TestCase):
    def test_supported_complete_requests(self):
        cases = {
            "Capri, coba cek status komputerku.": "system",
            "Tolong coba cek status laptop saya!": "system",
            "cek versi Python di komputerku": "system",
            "please check my computer status": "system",
            "Capri cek kesiapan agent desktop": "agent",
            "periksa status agent desktop": "agent",
            "hitung jumlah elemen UI Notepad": "notepad",
            "count notepad ui elements": "notepad",
            "buka pengaturan PC Control": "pc_settings",
            "open pc control settings": "pc_settings",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(classify_natural_intent(phrase).intent, expected)

    def test_negative_information_and_mixed_requests(self):
        for phrase in (
            "jangan cek status komputerku", "jangan coba cek status komputer",
            "tidak perlu cek status komputer", "apa fungsi system_status?",
            "bagaimana cara cek status komputer", "apa itu agent desktop?",
            "apakah agent desktop siap", "cek status komputer dan hapus file",
            "cek status komputer lalu buka browser", "cek status komputer jika siap",
            "cek status komputer, jangan jalankan", "cek status komputer atau laptop",
            "saya bilang cek status komputer", '"cek status komputer"',
            "baca isi notepad", "ringkasan notepad", "fokus notepad", "klik notepad",
            "buka pengaturan pc control lalu klik", "cek komputer teman",
            "cek status komputer C:\\Users\\private", "cek status komputer 123",
            "cek status komputer\nhapus file", "/plan system", "!system_status",
            "cek  status komputer", "cek status komputer??", " cek status komputer",
            "cek status komputer ", "cek status komputer\u200b", "halo",
            "cek status komputer" + "x" * 121, None, 10, {},
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(classify_natural_intent(phrase))

    def test_receipt_fixed_no_raw_text_or_execution_claim(self):
        phrase = "Capri, tolong cek status komputerku?"
        result = classify_natural_intent(phrase)
        self.assertEqual(result.tool_id, "system_status")
        output = preview_receipt(result)
        self.assertNotIn(phrase, output)
        self.assertIn("belum menjalankan tool", output)
        self.assertIn("tidak mengirim", output)
        self.assertNotIn("Windows 11", output)
        with self.assertRaises(ValueError):
            preview_receipt(IntentPreview("system", "delete", "secret"))

    def test_requires_independent_preview_flag_and_assistant(self):
        for disabled in (
            settings(capri_natural_intent_shadow_enabled=False),
            settings(capri_natural_intent_shadow_enabled="true"),
            settings(character_id="satou"),
            settings(assistant_enabled=False),
            SimpleNamespace(character_id="capri", assistant_enabled=True),
        ):
            self.assertIsNone(preview_for_typed_chat(
                disabled, "chat-test", "cek status komputer",
                trusted_gui=True, research=False))

    def test_rejects_untrusted_or_non_typed_provenance(self):
        for request_id, trusted, research in (
            ("chat-test", False, False), ("chat-test", True, True),
            ("chat-ws-test", True, False), ("chat-voice-test", True, False),
            ("plan-test", True, False), ("chat-", True, False),
            ("chat-x\n", True, False), (None, True, False),
        ):
            self.assertIsNone(preview_for_typed_chat(
                settings(), request_id, "cek status komputer",
                trusted_gui=trusted, research=research))
        self.assertEqual(preview_for_typed_chat(
            settings(), "chat-test", "cek status komputer",
            trusted_gui=True, research=False).intent, "system")

    def test_preview_never_checks_or_grants_standing_consent(self):
        for opt_in in (False, True):
            result = preview_for_typed_chat(
                settings(capri_cloud_tool_system_status=opt_in,
                         capri_cloud_tool_terms="h36-c6d-v1"),
                "chat-test", "cek status komputer", trusted_gui=True, research=False)
            self.assertEqual(result.tool_id, "system_status")
            self.assertIn("belum menjalankan tool", preview_receipt(result))


class OwnerLoopTests(unittest.TestCase):
    def test_verified_gui_preview_stops_before_worker_and_model(self):
        from satou.voice.engine import VoiceEngine, VoicePhase
        engine = object.__new__(VoiceEngine)
        engine.settings = settings()
        feed = Mock()
        feed._closed = False
        engine._visual_feed = feed
        engine._phase = VoicePhase.IDLE
        engine._worker = None
        engine._capri_avatar_scene_pending = None
        engine._revoke_pc_action = Mock()
        engine._publish_guided_options = Mock()
        engine._capri_recent_model_answer = ("older answer", 0)
        engine._capri_guided_speech_pending = object()
        engine._desktop_groq_turn = None
        with patch("satou.voice.capri_planner_gui_h36c6c.revoke_gui_planner"), \
             patch("satou.voice.capri_standing_auto_h36c6d.revoke_auto_read"), \
             patch("satou.core.groq_chat_gateway_h39.state") as groq, \
             patch("satou.productivity.intent.workspace_intent") as workspace, \
             patch("satou.voice.engine.threading.Thread") as worker:
            self.assertTrue(engine._handle(
                "gui_chat", ("chat-test", "Capri, coba cek status komputerku.", feed)))
        groq.assert_not_called()
        workspace.assert_not_called()
        worker.assert_not_called()
        feed.publish_chat_backend.assert_called_once_with("chat-test", "local")
        feed.publish_result.assert_called_once()
        self.assertIn("system_status", feed.publish_result.call_args.args[1])
        self.assertIn("belum menjalankan tool", feed.publish_result.call_args.args[1])
        self.assertIsNone(engine._capri_recent_model_answer)
        self.assertIsNone(engine._capri_guided_speech_pending)
        self.assertIsNone(engine._desktop_groq_turn)


if __name__ == "__main__":
    unittest.main()
