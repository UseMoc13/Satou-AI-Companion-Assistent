"""Capability metadata and no-execution owner-loop routing."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.tools.capri_tool_capability_h36c7a1 import capability_answer
from satou.tools.registry import describe_registered_contracts
from satou.tools.capri_natural_intent_h36c7a import (
    classify_natural_intent, preview_receipt,
)


def settings(**kwargs):
    values = dict(character_id="capri", assistant_enabled=True,
                  capri_agent_desktop_tools_enabled=True,
                  capri_natural_intent_shadow_enabled=False)
    values.update(kwargs)
    return SimpleNamespace(**values)


def answer(text, config=None, **kwargs):
    args = dict(trusted_gui=True, research=False)
    args.update(kwargs)
    return capability_answer(config or settings(), "chat-test", text, **args)


class CapabilityTests(unittest.TestCase):
    def test_system_fields_not_hallucinated(self):
        with patch("satou.tools.registry.SafeToolRegistry.execute") as execute, \
             patch("satou.tools.registry.Path.resolve") as resolve:
            result = answer("Apa fungsi system_status?")
        execute.assert_not_called()
        resolve.assert_not_called()
        for phrase in ("sistem operasi", "versi OS", "versi Python",
                       "arsitektur komputer", "Tidak mengukur koneksi internet",
                       "bukan hasil eksekusi"):
            self.assertIn(phrase, result)

    def test_overview_uses_registered_contracts(self):
        result = answer("Apa saja yang bisa kamu lakukan di komputerku?")
        for contract in describe_registered_contracts(enable_agent_desktop=True):
            self.assertIn(contract.tool_id, result)
            self.assertIn(contract.description, result)
        self.assertIn("Fokus Notepad memakai gateway aksi terpisah", result)

    def test_desktop_disabled_reports_configuration(self):
        config = settings(capri_agent_desktop_tools_enabled=False)
        self.assertIn("nonaktif", answer("Apa fungsi agent_desktop_status?", config))
        self.assertIn("tersedia", answer("Apa saja tool yang tersedia?", config))
        self.assertIn("nonaktif", answer("Apa fungsi system_status?",
                                       settings(assistant_enabled=False)))

    def test_notepad_summary_not_document_read(self):
        result = answer("Apa fungsi agent_desktop_notepad_summary?")
        self.assertIn("jumlah elemen UI", result)
        self.assertIn("tanpa isi teks", result)

    def test_pc_control_is_navigation_only(self):
        result = answer("Apa fungsi pc_control?")
        self.assertIn("Bukan eksekusi klik", result)
        self.assertIn("persetujuan terpisah", result)

    def test_unknown_explicit_tool_and_unrelated_questions(self):
        self.assertIn("tidak terdaftar", answer("Apa fungsi tool unknown_tool?"))
        for text in ("Apa fungsi read_csv?", "Cek status komputerku.",
                     "Apa fungsi system_status lalu hapus file?",
                     "Jangan cek status komputerku.", "Baca isi Notepad."):
            self.assertIsNone(answer(text))

    def test_provenance_and_character(self):
        self.assertIsNone(answer("Apa fungsi system_status?", trusted_gui=False))
        self.assertIsNone(answer("Apa fungsi system_status?", research=True))
        self.assertIsNone(answer("Apa fungsi system_status?", settings(character_id="satou")))
        for request in ("chat-ws-x", "chat-voice-x", "plan-x"):
            self.assertIsNone(capability_answer(
                settings(), request, "Apa fungsi system_status?",
                trusted_gui=True, research=False))

    def test_metadata_is_independent_copy(self):
        contracts = describe_registered_contracts()
        contracts[0].result_schema["properties"].clear()
        self.assertIn("architecture", describe_registered_contracts()[0].result_schema["properties"])

    def test_preview_identifiers_are_inline_code(self):
        for phrase, tool in (
            ("cek status agent desktop", "agent_desktop_status"),
            ("hitung elemen ui notepad", "agent_desktop_notepad_summary"),
        ):
            self.assertIn(chr(96) + tool + chr(96),
                          preview_receipt(classify_natural_intent(phrase)))


class OwnerLoopTests(unittest.TestCase):
    def test_capability_is_local_early_return_even_with_preview_off(self):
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
             patch("satou.voice.engine.threading.Thread") as worker, \
             patch("satou.tools.registry.SafeToolRegistry.execute") as execute:
            self.assertTrue(engine._handle(
                "gui_chat", ("chat-test", "Apa fungsi system_status?", feed)))
        groq.assert_not_called()
        workspace.assert_not_called()
        worker.assert_not_called()
        execute.assert_not_called()
        feed.publish_chat_backend.assert_called_once_with("chat-test", "local")
        self.assertIn("arsitektur komputer", feed.publish_result.call_args.args[1])
        self.assertIsNone(engine._desktop_groq_turn)
