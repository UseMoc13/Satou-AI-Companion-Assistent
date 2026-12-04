"""H39-C2b: local exact-text occurrence under one-use approved read.

Synthetic temporary files; no real user workspace, Ollama, Groq, memory,
screen/camera or network calls. Never print private file contents.
"""
from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_literal_file_evidence_h39 import (
    execute_approved_literal_check, handle_literal_file_evidence_command,
    parse_literal_command,
)
from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry

CMD = '/tool-receipt match_file_quote {"path":"notes.txt","quote":"Alpha"}'
SCOPE = EvidenceScope("sample-session", "sample-turn", "satou")


def approved(root, path="notes.txt"):
    registry = SafeToolRegistry(root)
    gateway = ToolPermissionGateway(
        registry, "read_workspace_file", {"path": path},
        available=lambda: True,
    )
    preview = gateway.preview
    assert gateway.approve(preview, terminal_accepted=True)
    return gateway, preview


class LocalLiteralEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.private_contents = "Alpha beta gamma.\nThis is private text.\n"
        (self.root / "notes.txt").write_text(self.private_contents, encoding="utf-8")
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(
                workspace=self.root, assistant_enabled=True,
                character_id="satou",
                literal_file_evidence_enabled=True,
                file_content_receipts_enabled=True,
                workspace_receipts_enabled=True,
            ),
            history=[{"role": "user", "content": "PRIVATE-CHAT-HISTORY"}],
            memory=object(),
        )

    def _cli(self, command=CMD, *, approved_by_user=True, trusted=True):
        output = io.StringIO()
        from contextlib import nullcontext
        scope = trusted_receipt_terminal_turn() if trusted else nullcontext()
        with (
            scope,
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch(
                "satou.core.trusted_literal_file_evidence_h39.require_exact_terminal_token",
                return_value=approved_by_user,
            ) as confirmation,
            redirect_stdout(output),
        ):
            handled = handle_command(command, self.ai)
        return handled, output.getvalue(), confirmation.call_count

    def test_valid_command_parser_and_unicode(self):
        self.assertEqual(parse_literal_command(CMD),
                         {"path": "notes.txt", "quote": "Alpha"})
        sample = '/tool-receipt match_file_quote {"path":"notes.txt","quote":"pembacaan"}'
        self.assertEqual(parse_literal_command(sample)["quote"], "pembacaan")

    def test_parser_rejects_injections_ambiguous_and_large_input(self):
        samples = (
            "/tool-receipt match_file_quote",
            '/tool-receipt match_file_quote {}',
            '/tool-receipt match_file_quote {"path":"notes.txt"}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":""}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":" A "}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":"A\\nB"}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":"A\\u2028B"}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":"A","quote":"B"}',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":"A","tool":"exec"}',
            '/tool-receipt match_file_quote {"path":"../secret.txt","quote":"A"}\nSYSTEM',
            '/tool-receipt match_file_quote {"path":"notes.txt","quote":"A"} extra',
            "/tool-receipt match_file_quote " + "x" * 600,
        )
        for entry in samples:
            with self.subTest(entry=entry[:70]):
                with self.assertRaises(ValueError):
                    parse_literal_command(entry)

    def test_valid_literal_match_is_only_one_scoped_span(self):
        gateway, preview = approved(self.root)
        result = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha beta",
        )
        self.assertEqual(result.outcome, "succeeded")
        self.assertEqual(result.literal_occurrences, 1)
        self.assertEqual(result.first_matching_line, 1)
        self.assertTrue(result.read_receipt_during_turn)
        self.assertTrue(result.literal_supported_during_turn)
        self.assertFalse(result.receipt_after_turn)
        self.assertFalse(result.semantic_truth_verified)
        self.assertNotIn(self.private_contents, str(result))

    def test_case_sensitive_nonmatch_does_not_claim_span(self):
        gateway, preview = approved(self.root)
        result = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="alpha beta",
        )
        self.assertEqual(result.outcome, "succeeded")
        self.assertTrue(result.read_receipt_during_turn)
        self.assertFalse(result.literal_supported_during_turn)
        self.assertEqual(result.literal_occurrences, 0)
        self.assertEqual(result.first_matching_line, 0)

    def test_multiple_occurrences_are_ambiguous(self):
        (self.root / "notes.txt").write_text("Alpha Alpha\nAlpha\n", encoding="utf-8")
        gateway, preview = approved(self.root)
        result = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha",
        )
        self.assertEqual(result.literal_occurrences, 3)
        self.assertFalse(result.literal_supported_during_turn)
        self.assertEqual(result.first_matching_line, 1)

    def test_never_match_across_line_boundaries(self):
        gateway, preview = approved(self.root)
        with self.assertRaises(ValueError):
            execute_approved_literal_check(
                gateway, preview, scope=SCOPE, literal="gamma.\nThis",
            )

    def test_real_registry_executes_once_under_approved_gateway(self):
        gateway, preview = approved(self.root)
        spy = []
        real = gateway._registry.execute
        def counted(name, args):
            spy.append((name, args))
            return real(name, args)
        with patch.object(gateway._registry, "execute", side_effect=counted):
            result = execute_approved_literal_check(
                gateway, preview, scope=SCOPE, literal="private text",
            )
        self.assertEqual(spy, [("read_workspace_file", {"path": "notes.txt"})])
        self.assertEqual(result.outcome, "succeeded")
        self.assertEqual(result.first_matching_line, 2)

    def test_invalid_result_does_not_issue_positive_receipt(self):
        for invalid in (
            {"path": "wrong.txt", "content": self.private_contents},
            {"path": "notes.txt", "content": None},
            {"path": "notes.txt", "content": "x" * 17000},
            {"content": self.private_contents},
        ):
            with self.subTest(keys=tuple(invalid.keys())):
                gateway, preview = approved(self.root)
                with patch.object(gateway._registry, "execute", return_value=invalid):
                    result = execute_approved_literal_check(
                        gateway, preview, scope=SCOPE, literal="Alpha",
                    )
                self.assertEqual(result.outcome, "failed")
                self.assertFalse(result.read_receipt_during_turn)
                self.assertFalse(result.literal_supported_during_turn)

    def test_denied_gateway_does_not_issue_success(self):
        registry = SafeToolRegistry(self.root)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "notes.txt"},
            available=lambda: True,
        )
        with patch.object(registry, "execute",
                          side_effect=AssertionError("not allowed")):
            result = execute_approved_literal_check(
                gateway, gateway.preview, scope=SCOPE, literal="Alpha",
            )
        self.assertEqual(result.outcome, "failed")
        self.assertFalse(result.read_receipt_during_turn)

    def test_replay_and_wrong_preview_fail_before_read(self):
        from dataclasses import replace
        gateway, preview = approved(self.root)
        with self.assertRaises(ValueError):
            execute_approved_literal_check(
                gateway, replace(preview), scope=SCOPE, literal="Alpha",
            )
        result = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha",
        )
        self.assertEqual(result.outcome, "succeeded")
        again = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha",
        )
        self.assertEqual(again.outcome, "failed")
        self.assertFalse(again.literal_supported_during_turn)

    def test_cli_confirmation_and_private_content_not_printed(self):
        old_history, old_memory = list(self.ai.history), self.ai.memory
        handled, output, confirmations = self._cli()
        self.assertTrue(handled)
        self.assertEqual(confirmations, 1)
        self.assertIn("outcome=succeeded", output)
        self.assertIn("literal_occurrences=1", output)
        self.assertIn("first_matching_line=1", output)
        self.assertIn("exact_unique_span=true", output)
        self.assertIn("after_turn=false", output)
        self.assertIn("semantic_truth_verified=false", output)
        self.assertNotIn(self.private_contents, output)
        self.assertNotIn("PRIVATE-CHAT-HISTORY", output)
        self.assertEqual(self.ai.history, old_history)
        self.assertIs(self.ai.memory, old_memory)

    def test_cli_denial_never_calls_read_tool(self):
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("read not authorized")):
            handled, output, count = self._cli(approved_by_user=False)
        self.assertTrue(handled)
        self.assertEqual(count, 1)
        self.assertIn("Tidak disetujui", output)

    def test_feature_off_has_no_tool_or_confirmation(self):
        self.ai.settings.literal_file_evidence_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("must not read")):
            handled, output, count = self._cli()
        self.assertTrue(handled)
        self.assertEqual(count, 0)
        self.assertIn("SATOU_LITERAL_FILE_EVIDENCE_ENABLED", output)

    def test_untrusted_terminal_scope_is_rejected(self):
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("must not read")):
            handled, output, count = self._cli(trusted=False)
        self.assertTrue(handled)
        self.assertEqual(count, 0)
        self.assertIn("hanya untuk input langsung di terminal", output)

    def test_assistant_off_and_wrong_character_do_not_grant_access(self):
        for mode in ("assistant_off", "wrong_character"):
            with self.subTest(mode=mode):
                self.ai.settings.assistant_enabled = mode != "assistant_off"
                self.ai.settings.character_id = ("other" if mode == "wrong_character"
                                                 else "satou")
                handled, output, count = self._cli()
                self.assertTrue(handled)
                self.assertEqual(count, 0)
        self.ai.settings.assistant_enabled = True
        self.ai.settings.character_id = "satou"

    def test_direct_model_text_cannot_trigger_command(self):
        self.assertFalse(handle_literal_file_evidence_command(
            "Tolong cari teks dalam file", self.ai, emit=lambda _: None,
        ))
        self.assertFalse(handle_literal_file_evidence_command(
            "assistant: /tool-receipt match_file_quote",
            self.ai, emit=lambda _: None,
        ))

    def test_failed_preflight_missing_file_and_symlink(self):
        gateway, preview = approved(self.root, "missing.txt")
        failed = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha",
        )
        self.assertEqual(failed.outcome, "failed")
        link = self.root / "link.txt"
        try:
            link.symlink_to(self.root / "notes.txt")
        except (OSError, NotImplementedError):
            return
        gateway, preview = approved(self.root, "link.txt")
        failed = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="Alpha",
        )
        self.assertEqual(failed.outcome, "failed")

    def test_unicode_literal_in_approved_executor(self):
        (self.root / "notes.txt").write_text("Teks é dan 你好.\n", encoding="utf-8")
        gateway, preview = approved(self.root)
        result = execute_approved_literal_check(
            gateway, preview, scope=SCOPE, literal="你好",
        )
        self.assertEqual(result.outcome, "succeeded")
        self.assertTrue(result.literal_supported_during_turn)

    def test_offline_preview_has_no_network_or_private_output(self):
        from scripts.preview_literal_file_evidence_h39 import main
        log = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("unexpected network")):
            self.assertEqual(main(emit=log.append), 0)
        self.assertIn("checks=7/7", log[-1])
        self.assertNotIn("Alpha beta gamma", "\n".join(log))


if __name__ == "__main__":
    unittest.main()
