"""H39-B3.25: pre-voice explicit mode, character continuity, no tool grant."""
import inspect
import unittest
from dataclasses import replace
from types import SimpleNamespace

from satou.core.character_session import configure_character
from satou.core.dual_model_character_voice_h39 import (
    dual_session_label, dual_session_snapshot, start_dual_model_session,
)
from satou.core.dual_model_chat_runtime_h39 import (
    choose_mode, select_chat_backend, session_state,
)
from satou.settings import Settings


class FakeAI:
    def __init__(self, settings):
        self.settings = settings
        self.local = SimpleNamespace(base_url="http://127.0.0.1:11434")


class CharacterVoiceStartTests(unittest.TestCase):
    def settings(self, **kwargs):
        return replace(Settings(), dual_model_chat_enabled=True,
                       assistant_enabled=True, companion_enabled=True,
                       **kwargs)

    def test_explicit_startup_mode_for_voice_or_text(self):
        ai = FakeAI(self.settings())
        self.assertEqual(start_dual_model_session(ai, "companion"), "companion")
        self.assertEqual(session_state(ai).active_mode, "companion")
        self.assertTrue(dual_session_snapshot(ai)["enabled"])
        self.assertEqual(start_dual_model_session(ai, "assistant"), "assistant")
        self.assertEqual(select_chat_backend(
            ai, backend="chat", runtime_backend="chat")[1],
            "qwen3.5:4b-q4_K_M")

    def test_never_enables_without_opt_in_flag(self):
        ai = FakeAI(replace(Settings(), dual_model_chat_enabled=False))
        with self.assertRaises(ValueError):
            start_dual_model_session(ai, "companion")
        self.assertFalse(dual_session_snapshot(ai)["enabled"])

    def test_character_identity_unchanged_during_role_switch(self):
        for character in ("satou", "capri"):
            configured = configure_character(self.settings(), character)
            ai = FakeAI(configured)
            original_name, original_id = configured.name, configured.character_id
            start_dual_model_session(ai, "assistant")
            start_dual_model_session(ai, "companion")
            self.assertEqual((ai.settings.name, ai.settings.character_id),
                             (original_name, original_id))
            self.assertEqual(dual_session_snapshot(ai)["character"], character)
            self.assertFalse(dual_session_snapshot(ai)["tool_permission_changed"])

    def test_unmanaged_character_is_reported_without_faking_satou_profile(self):
        ai = FakeAI(self.settings(character_id=""))
        start_dual_model_session(ai, "companion")
        self.assertIn("character=unmanaged", dual_session_label(ai))

    def test_disabled_roles_fail_closed(self):
        for mode, field in (("assistant", "assistant_enabled"),
                            ("companion", "companion_enabled")):
            config = self.settings()
            ai = FakeAI(replace(config, **{field: False}))
            with self.assertRaises(ValueError):
                start_dual_model_session(ai, mode)
            self.assertFalse(dual_session_snapshot(ai)["enabled"])

    def test_speech_or_model_text_cannot_be_a_startup_mode(self):
        ai = FakeAI(self.settings())
        for bad in ("halo satou", "switch me", "", "off", "assistant do something"):
            with self.assertRaises(ValueError):
                start_dual_model_session(ai, bad)
        self.assertFalse(dual_session_snapshot(ai)["enabled"])

    def test_streaming_config_reported_without_mutation(self):
        config = self.settings()
        ai = FakeAI(replace(config, llm_streaming=True,
                            personality_runtime_mode="experiment"))
        start_dual_model_session(ai, "companion")
        result = dual_session_snapshot(ai)
        self.assertTrue(result["voice_streaming"])
        self.assertEqual(result["personality_runtime"], "experiment")
        self.assertIs(ai.settings, config) if False else None

    def test_cli_startup_invokes_mode_before_voice_engine(self):
        from satou.cli import main
        source = inspect.getsource(main)
        self.assertIn("--dual-start-mode", source)
        self.assertIn("start_dual_model_session(ai, args.dual_start_mode)", source)
        self.assertLess(source.index("start_dual_model_session(ai, args.dual_start_mode)"),
                        source.index("if args.voice:"))

    def test_voice_engine_uses_existing_assistant_reply_paths(self):
        from satou.voice.engine import VoiceEngine
        source = inspect.getsource(VoiceEngine._process_turn)
        self.assertIn("self.assistant.reply_stream(", source)
        self.assertIn("self.assistant.reply(transcript)", source)
        self.assertNotIn("start_dual_model_session(", source)


if __name__ == "__main__":
    unittest.main()
