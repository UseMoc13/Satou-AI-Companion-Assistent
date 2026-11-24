"""H39-B3.20: manual CLI preview leaves all production behavior unchanged."""
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.manual_mode_preview_h39 import handle_mode_preview


class ManualModePreviewTests(unittest.TestCase):
    def _ai(self, enabled):
        return SimpleNamespace(settings=SimpleNamespace(
            interaction_mode_preview_enabled=enabled,
            assistant_enabled=True, companion_enabled=True,
            chat_model="gemma3:4b", character_id="capri",
        ))

    def test_disabled_by_default_no_state_created(self):
        ai = self._ai(False)
        output = []
        self.assertTrue(handle_mode_preview("/mode-preview assistant", ai, emit=output.append))
        self.assertFalse(hasattr(ai, "_interaction_mode_preview_state"))
        self.assertIn("belum diaktifkan", output[0])

    def test_state_is_only_in_memory_and_does_not_modify_settings(self):
        ai = self._ai(True)
        original = vars(ai.settings).copy()
        output = []
        self.assertTrue(handle_mode_preview("/mode-preview status", ai, emit=output.append))
        self.assertIn("companion", output[-1])
        self.assertTrue(handle_mode_preview("/mode-preview assistant", ai, emit=output.append))
        self.assertEqual(ai._interaction_mode_preview_state.active_mode, "assistant")
        self.assertTrue(handle_mode_preview("/mode-preview companion", ai, emit=output.append))
        self.assertEqual(ai._interaction_mode_preview_state.active_mode, "companion")
        self.assertEqual(vars(ai.settings), original)

    def test_nonmatching_commands_not_intercepted(self):
        ai = self._ai(True)
        for cmd in ("/mode", "/mode-previewed", "/open https://example.com",
                    "pindah ke assistant mode", "/exit"):
            self.assertFalse(handle_mode_preview(cmd, ai))

    def test_invalid_inputs_cannot_switch_or_affect_tooling(self):
        ai = self._ai(True)
        for cmd in ("/mode-preview assistant now", "/mode-preview cloud",
                    "/mode-preview /open", "/mode-preview no"):
            output = []
            self.assertTrue(handle_mode_preview(cmd, ai, emit=output.append))
            self.assertIn("Format:", output[-1])
        self.assertFalse(hasattr(ai, "_interaction_mode_preview_state"))

    def test_cli_integration_is_exact_explicit_slash(self):
        from satou.cli import handle_command
        ai = self._ai(True)
        stdout = StringIO()
        # Default emit=print is bound when the handler is defined, so
        # patching builtins.print does not capture it. Redirect stdout.
        with redirect_stdout(stdout):
            self.assertTrue(handle_command("/mode-preview assistant", ai))
        self.assertEqual(ai._interaction_mode_preview_state.active_mode, "assistant")
        self.assertIn("Preview mode menjadi assistant", stdout.getvalue())
        self.assertIn("Belum mengubah model, tool, persona", stdout.getvalue())

    def test_preview_does_not_touch_tool_or_ollama(self):
        ai = self._ai(True)
        with patch("satou.tools.pc.open_app", side_effect=AssertionError("tool called")), \
             patch("satou.providers.ollama.Ollama.chat", side_effect=AssertionError("LLM called")):
            self.assertTrue(handle_mode_preview("/mode-preview assistant", ai, emit=lambda _: None))


if __name__ == "__main__":
    unittest.main()
