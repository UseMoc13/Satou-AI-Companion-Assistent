"""H39-B3.28b1: /groq-concept on must be consumed exactly once by real CLI.

Offline tests only. No provider, Ollama, OS, memory or device access.
"""
import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.groq_chat_gateway_h39 import (
    handle_groq_command, state,
)


class FakeAssistant:
    def __init__(self, *, enabled=True, cloud_active=True):
        self.settings = SimpleNamespace(
            character_id="satou",
            assistant_enabled=True,
            groq_public_concept_enabled=enabled,
            groq_chat_enabled=True,
        )
        state(self).active = cloud_active


class ConceptCliDispatchTests(unittest.TestCase):
    def _cli(self, ai, command):
        stdout = io.StringIO()
        with (
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            redirect_stdout(stdout),
        ):
            result = handle_command(command, ai)
        return result, stdout.getvalue()

    def test_successful_on_is_consumed_by_root_cli_once(self):
        ai = FakeAssistant()
        handled, printed = self._cli(ai, "/groq-concept on")
        self.assertTrue(handled)
        self.assertTrue(state(ai).public_concept_active)
        self.assertEqual(printed.count("Public concept routing aktif"), 1)
        self.assertNotIn("Command tidak dikenal", printed)

    def test_on_off_status_and_bad_argument_all_remain_handled(self):
        ai = FakeAssistant()
        for command in (
            "/groq-concept on",
            "/groq-concept status",
            "/groq-concept off",
            "/groq-concept status",
            "/groq-concept nope",
            "/groq-concept",
        ):
            with self.subTest(command=command):
                handled, printed = self._cli(ai, command)
                self.assertTrue(handled)
                self.assertNotIn("Command tidak dikenal", printed)
                self.assertTrue(printed.strip())
        self.assertFalse(state(ai).public_concept_active)

    def test_disabled_flag_is_handled_without_activation(self):
        ai = FakeAssistant(enabled=False)
        handled, printed = self._cli(ai, "/groq-concept on")
        self.assertTrue(handled)
        self.assertFalse(state(ai).public_concept_active)
        self.assertIn("SATOU_GROQ_PUBLIC_CONCEPT_ENABLED", printed)
        self.assertNotIn("Command tidak dikenal", printed)

    def test_inactive_cloud_requires_activation_and_is_handled(self):
        ai = FakeAssistant(cloud_active=False)
        handled, printed = self._cli(ai, "/groq-concept on")
        self.assertTrue(handled)
        self.assertFalse(state(ai).public_concept_active)
        self.assertIn("/groq-mode on", printed)
        self.assertNotIn("Command tidak dikenal", printed)

    def test_unrelated_command_not_captured_by_concept_gateway(self):
        ai = FakeAssistant()
        lines = []
        self.assertFalse(handle_groq_command(
            "/not-a-concept", ai, emit=lines.append,
        ))
        self.assertEqual(lines, [])

    def test_no_memory_or_tool_permission_mutation(self):
        ai = FakeAssistant()
        ai.history = [{"role": "user", "content": "PRIVATE-NEVER-CLOUD"}]
        ai.memory = object()
        old_history = list(ai.history)
        old_memory = ai.memory
        handled, printed = self._cli(ai, "/groq-concept on")
        self.assertTrue(handled)
        self.assertEqual(ai.history, old_history)
        self.assertIs(ai.memory, old_memory)
        self.assertFalse(hasattr(ai, "tool_permission"))
        self.assertNotIn("PRIVATE-NEVER-CLOUD", printed)


if __name__ == "__main__":
    unittest.main()
