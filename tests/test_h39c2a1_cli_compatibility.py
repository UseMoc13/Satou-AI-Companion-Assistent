"""H39-C2a1: preserve C1 dispatch contract after adding C2a."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(
                workspace=Path("workspace"),
                assistant_enabled=True,
                character_id="satou",
                workspace_receipts_enabled=True,
                file_content_receipts_enabled=False,
            ),
        )

    def _run(self, command):
        output = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            redirect_stdout(output),
        ):
            handled = handle_command(command, self.ai)
        return handled, output.getvalue()

    def test_missing_json_path_keeps_legacy_c1_usage(self):
        handled, output = self._run("/tool-receipt read_workspace_file")
        self.assertTrue(handled)
        self.assertIn("Format: /tool-receipt workspace_files", output)
        self.assertNotIn("H39-C2a nonaktif", output)

    def test_content_read_with_json_still_uses_c2a_gate(self):
        handled, output = self._run(
            '/tool-receipt read_workspace_file {"path":"notes.txt"}',
        )
        self.assertTrue(handled)
        self.assertIn("H39-C2a nonaktif", output)
        self.assertNotIn("Format: /tool-receipt workspace_files", output)

    def test_c1_listing_and_bad_arguments_remain_distinct(self):
        handled, output = self._run(
            "/tool-receipt workspace_files --all",
        )
        self.assertTrue(handled)
        self.assertIn("Format: /tool-receipt workspace_files", output)


if __name__ == "__main__":
    unittest.main()
