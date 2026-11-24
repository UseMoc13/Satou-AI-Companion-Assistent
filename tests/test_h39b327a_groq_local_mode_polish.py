"""H39-B3.27a: Qwen-only behavior after cloud opt-out, and persona guardrails."""
import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.groq_chat_gateway_h39 import (
    cloud_text_allowed, handle_groq_command, process_local_only_turn,
    process_typed_turn, reset, start, state, stop, _persona,
)
from satou.core.dual_model_chat_runtime_h39 import choose_mode


class StubLocal:
    base_url = "http://127.0.0.1:11434"
    def __init__(self):
        self.calls = []
    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return "Jawaban dari Qwen."


class StubAssistant:
    def __init__(self, character="satou"):
        self.settings = SimpleNamespace(
            groq_chat_enabled=True,
            dual_model_chat_enabled=False,
            assistant_enabled=True,
            companion_enabled=True,
            character_id=character,
        )
        self.local = StubLocal()


class LocalModePolishTests(unittest.TestCase):
    def test_groq_off_means_qwen_not_legacy_gemma(self):
        ai = StubAssistant()
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_example_not_a_real_key"}):
            start(ai)
        process_typed_turn(ai, "Halo", cloud=lambda messages: {
            "answer": "Halo dari Groq!", "total_tokens": 20,
        })
        self.assertEqual(len(state(ai).history), 2)
        self.assertIn("Qwen3.5", stop(ai))
        self.assertFalse(state(ai).active)
        self.assertTrue(state(ai).local_only)
        self.assertEqual(state(ai).history, [])
        answer, backend = process_local_only_turn(ai, "Apa kabar?")
        self.assertEqual(answer, "Jawaban dari Qwen.")
        self.assertEqual(backend, "qwen-local-manual")
        self.assertEqual(ai.local.calls[-1][0], "qwen3.5:4b-q4_K_M")
        self.assertEqual(len(ai.local.calls[-1][1]), 2)

    def test_manual_off_without_on_does_not_reconfigure_legacy(self):
        ai = StubAssistant()
        stop(ai)
        self.assertFalse(state(ai).local_only)
        with self.assertRaises(ValueError):
            process_local_only_turn(ai, "Halo")

    def test_reset_is_only_explicit_path_back_to_legacy(self):
        ai = StubAssistant()
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_example_not_a_real_key"}):
            start(ai)
        stop(ai)
        result = reset(ai)
        self.assertIn("konfigurasi lama", result)
        self.assertFalse(state(ai).active)
        self.assertFalse(state(ai).local_only)
        self.assertEqual(state(ai).history, [])

    def test_reenable_cloud_clears_qwen_only_state(self):
        ai = StubAssistant("capri")
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_example_not_a_real_key"}):
            start(ai)
            stop(ai)
            start(ai)
        self.assertTrue(state(ai).active)
        self.assertFalse(state(ai).local_only)
        self.assertEqual(state(ai).history, [])
        self.assertEqual(ai.settings.character_id, "capri")

    def test_explicit_dual_mode_supersedes_local_only(self):
        ai = StubAssistant()
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_example_not_a_real_key"}):
            start(ai)
        stop(ai)
        ai.settings.dual_model_chat_enabled = True
        self.assertEqual(choose_mode(ai, "assistant"), "assistant")
        self.assertFalse(state(ai).local_only)
        self.assertFalse(state(ai).active)

    def test_commands_report_cloud_local_and_legacy(self):
        ai = StubAssistant()
        output = []
        with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_example_not_a_real_key"}):
            handle_groq_command("/groq-mode on", ai, emit=output.append)
        handle_groq_command("/groq-mode status", ai, emit=output.append)
        self.assertIn("route=groq", output[-1])
        handle_groq_command("/groq-mode off", ai, emit=output.append)
        handle_groq_command("/groq-mode status", ai, emit=output.append)
        self.assertIn("route=qwen-only", output[-1])
        handle_groq_command("/groq-mode reset", ai, emit=output.append)
        handle_groq_command("/groq-mode status", ai, emit=output.append)
        self.assertIn("route=legacy", output[-1])

    def test_persona_gives_bounded_nonrepetitive_social_guidance(self):
        for character in ("satou", "capri"):
            ai = StubAssistant(character)
            persona = _persona(ai)
            self.assertIn(character.capitalize(), persona)
            self.assertIn("pertanyaan rutin", persona)
            self.assertNotIn("GROQ_API_KEY", persona)

    def test_cli_text_routing_is_exclusive_and_disabled_by_default(self):
        from satou.cli import main
        source = inspect.getsource(main)
        self.assertIn("current_groq.active or current_groq.local_only", source)
        self.assertIn("process_local_only_turn(ai, text)", source)
        self.assertLess(source.index("process_local_only_turn(ai, text)"),
                        source.index("answer, backend = ai.reply(text)"))
        self.assertFalse(StubAssistant().settings.dual_model_chat_enabled)


if __name__ == "__main__":
    unittest.main()
