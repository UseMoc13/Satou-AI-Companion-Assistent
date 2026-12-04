"""H39-C3a: Windows PowerShell UTF-8 BOM regression, no model network.

Only a UTF-8 BOM at absolute start-of-file may be omitted from the
bounded first-line excerpt. Invisible markers inside source lines remain
rejected; the real file reader, consent, and evidence ledger stay intact.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_file_evidence_reply_h39 import execute_approved_evidence_reply
from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama, ProviderError
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


SCOPE = EvidenceScope("bom-synthetic-session", "bom-synthetic-turn", "satou")
COMMAND = (
    '/tool-receipt reply_file_quote '
    '{"path":"demo.txt","quote":"Alpha beta","question":"Apa yang tertulis?"}'
)


class WindowsBomEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.path = self.workspace / "demo.txt"
        self.local = Ollama("http://127.0.0.1:11434")
        self.ai = SimpleNamespace(
            local=self.local,
            settings=SimpleNamespace(
                workspace=self.workspace,
                character_id="satou",
                assistant_enabled=True,
                evidence_aware_reply_enabled=True,
            ),
            history=[{"role": "user", "content": "PRIVATE-HISTORY"}],
            memory=object(),
        )

    def _write(self, value: str, *, bom: bool = True):
        self.path.write_bytes((b"\xef\xbb\xbf" if bom else b"")
                              + value.encode("utf-8"))

    def _approved_gateway(self):
        reg = SafeToolRegistry(self.workspace)
        gateway = ToolPermissionGateway(
            reg, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        self.assertTrue(gateway.approve(preview, terminal_accepted=True))
        return gateway, preview

    def _read_with_fake_local(self, *, quote="Alpha beta"):
        gateway, preview = self._approved_gateway()
        with patch.object(self.local, "chat", return_value="Contoh teks singkat.") as model:
            outcome = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote=quote,
                question="Apa yang tertulis?", local=self.local,
            )
        return outcome, model

    def test_powershell_51_utf8_bom_crlf_first_line_succeeds(self):
        self._write("Alpha beta gamma.\r\nPRIVATE-SAMPLE-TAIL\r\n")
        outcome, model = self._read_with_fake_local()
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.matching_line, 1)
        self.assertEqual(outcome.occurrences, 1)
        self.assertEqual(outcome.excerpt, "Alpha beta gamma.")
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.receipt_after_turn)
        self.assertTrue(outcome.local_model_used)
        self.assertFalse(outcome.semantic_truth_verified)
        self.assertEqual(model.call_count, 1)
        sent = str(model.call_args.args[1])
        self.assertNotIn("\ufeff", sent)
        self.assertNotIn("PRIVATE-SAMPLE-TAIL", sent)

    def test_exact_bom_workflow_via_cli_two_consents(self):
        self._write("Alpha beta gamma.\r\nKutipan untuk pengujian lokal.\r\n")
        output = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch("satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                  side_effect=[True, True]) as approval,
            patch.object(self.local, "chat",
                         return_value="Kutipan memuat tiga kata.") as model,
            redirect_stdout(output),
        ):
            self.assertTrue(handle_command(COMMAND, self.ai))
        result = output.getvalue()
        self.assertEqual(approval.call_count, 2)
        self.assertEqual(model.call_count, 1)
        self.assertIn('"demo.txt" baris 1', result)
        self.assertIn('"Alpha beta gamma."', result)
        self.assertIn("status=succeeded", result)
        self.assertIn("source_line=1", result)
        self.assertIn("read_receipt=true", result)
        self.assertIn("after_turn=false", result)
        self.assertIn("semantic_truth_verified=false", result)
        self.assertNotIn("\ufeff", result)
        self.assertNotIn("Kutipan untuk pengujian lokal", result)
        self.assertNotIn("PRIVATE-HISTORY", result)

    def test_absent_ollama_still_cites_bom_source(self):
        self._write("Alpha beta gamma.\nUnrelated second line.\n")
        gateway, preview = self._approved_gateway()
        with patch.object(self.local, "chat",
                          side_effect=ProviderError("local server unavailable")):
            outcome = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
            )
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.matching_line, 1)
        self.assertEqual(outcome.excerpt, "Alpha beta gamma.")
        self.assertFalse(outcome.local_model_used)
        self.assertEqual(outcome.local_interpretation, "")
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.receipt_after_turn)

    def test_bom_in_second_line_is_not_silently_removed(self):
        # U+FEFF on line 2 is NOT a file signature.
        self._write("Header\n\ufeffAlpha beta gamma.\n", bom=False)
        outcome, model = self._read_with_fake_local()
        self.assertEqual(outcome.status, "failed")
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.local_model_used)
        self.assertEqual(model.call_count, 0)

    def test_interior_invisible_character_still_rejected(self):
        self._write("Alpha \ufeffbeta gamma.\n", bom=False)
        outcome, model = self._read_with_fake_local(quote="beta")
        self.assertEqual(outcome.status, "failed")
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.local_model_used)
        self.assertEqual(model.call_count, 0)

    def test_normal_bomless_text_unchanged(self):
        self._write("Alpha beta gamma.\n", bom=False)
        outcome, model = self._read_with_fake_local()
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.excerpt, "Alpha beta gamma.")
        self.assertEqual(outcome.matching_line, 1)
        self.assertEqual(model.call_count, 1)

    def test_bom_in_file_header_but_match_on_later_line(self):
        self._write("Header.\r\nAlpha beta gamma.\r\n")
        outcome, model = self._read_with_fake_local()
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.matching_line, 2)
        self.assertEqual(outcome.excerpt, "Alpha beta gamma.")
        self.assertEqual(model.call_count, 1)


if __name__ == "__main__":
    unittest.main()
