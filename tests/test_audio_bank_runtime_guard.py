"""Regression coverage for the Capri Audio Bank runtime guard."""
import ast
import inspect
import textwrap
import unittest

from satou.voice.engine import VoiceEngine


class AudioBankRuntimeGuardTests(unittest.TestCase):
    def test_pc_session_guard_uses_locally_defined_state(self):
        source = textwrap.dedent(inspect.getsource(VoiceEngine._handle_audio_bank))
        tree = ast.parse(source)
        assigned = {
            target.id
            for node in ast.walk(tree)
            if isinstance(node, (ast.Assign, ast.AnnAssign))
            for target in (
                node.targets if isinstance(node, ast.Assign) else [node.target]
            )
            if isinstance(target, ast.Name)
        }
        loaded = {
            node.id for node in ast.walk(tree)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        }
        self.assertIn("pc_state", assigned)
        self.assertIn("pc_state", loaded)
        self.assertNotIn("pc_result_voice", loaded)

    def test_audio_bank_blocks_when_pc_session_is_not_off(self):
        source = textwrap.dedent(inspect.getsource(VoiceEngine._handle_audio_bank))
        self.assertIn("pc_state = self._pc_session.state", source)
        self.assertIn('or pc_state != "off"', source)


if __name__ == "__main__":
    unittest.main()
