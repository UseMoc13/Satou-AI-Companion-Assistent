"""H39-C3c1: diagnostic categories only, no rejected model text leaked.

All tests use synthetic files and patched Ollama.chat, never cloud/network.
These codes are format diagnostics, not independent semantic verification.
"""
from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_file_evidence_reply_h39 import execute_approved_evidence_reply
from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn
from satou.evaluation.local_claim_shadow_review_h39 import (
    parse_shadow_proposal, propose_local_claim_review,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry

CLAIM = "tiga huruf Yunani pertama"
CANDIDATE = "Kutipan menyatakan tiga huruf Yunani pertama."
COMMAND = ('/tool-receipt reply_file_quote '
           '{"path":"demo.txt","quote":"Alpha beta","question":"Apa artinya?"}')
SCOPE = EvidenceScope("c3c1-synthetic-session", "c3c1-synthetic-turn", "satou")


def json_reply(*, claim=CLAIM, verdict="unsupported", line=1):
    return json.dumps({"claim": claim, "verdict": verdict, "source_line": line})


class ShadowDiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "demo.txt").write_bytes(
            b"\xef\xbb\xbf" + b"Alpha beta gamma.\r\nPRIVATE-SECOND-LINE\r\n"
        )
        self.local = Ollama("http://127.0.0.1:11434")
        self.ai = SimpleNamespace(
            local=self.local,
            settings=SimpleNamespace(
                workspace=self.root, assistant_enabled=True,
                character_id="satou", evidence_aware_reply_enabled=True,
                evidence_answer_grounding_enabled=True,
                evidence_claim_shadow_enabled=True,
            ),
            history=[{"role": "user", "content": "HISTORY-PRIVATE"}],
            memory=object(),
        )

    def approved(self):
        registry = SafeToolRegistry(self.root)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        self.assertTrue(gateway.approve(preview, terminal_accepted=True))
        return gateway, preview

    def test_fixed_reason_categories_and_no_private_echo(self):
        raw_by_reason = {
            "response_format": "NOT JSON",
            "invalid_json": '{"claim":"x","claim":"y","verdict":"supported","source_line":1}',
            "schema_keys": '{"claim":"x","verdict":"supported","source_line":1,"extra":true}',
            "source_line_type": '{"claim":"x","verdict":"supported","source_line":"1"}',
            "source_line_mismatch": json_reply(line=2),
            "invalid_verdict": json_reply(verdict="definitely_true"),
            "invalid_claim": json_reply(claim="A\nB"),
            "claim_not_in_candidate": json_reply(claim="SECRET_NOT_IN_CANDIDATE"),
        }
        for expected, raw in raw_by_reason.items():
            with self.subTest(expected=expected):
                result = parse_shadow_proposal(
                    raw, candidate=CANDIDATE, source_line=1,
                )
                self.assertEqual(result.status, "invalid_response")
                self.assertEqual(result.invalid_reason, expected)
                self.assertEqual(result.proposed_verdict, "unknown")
                self.assertFalse(result.semantic_support_verified)
                self.assertFalse(result.factual_truth_verified)
                self.assertNotIn(CLAIM, str(result))
                self.assertNotIn("SECRET_NOT_IN_CANDIDATE", str(result))

    def test_good_proposal_reports_no_failure(self):
        result = parse_shadow_proposal(
            json_reply(), candidate=CANDIDATE, source_line=1,
        )
        self.assertEqual(result.status, "proposed")
        self.assertEqual(result.proposed_verdict, "unsupported")
        self.assertEqual(result.invalid_reason, "none")
        self.assertFalse(result.semantic_support_verified)

    def test_local_review_preserves_fixed_reason_not_raw_text(self):
        with patch.object(self.local, "chat",
                          return_value="SHADOW-PRIVATE-INVALID-RAW") as model:
            result = propose_local_claim_review(
                self.local, excerpt="Alpha beta gamma.",
                candidate=CANDIDATE, source_line=1,
            )
        self.assertEqual(model.call_count, 1)
        self.assertEqual(result.status, "invalid_response")
        self.assertEqual(result.invalid_reason, "response_format")
        self.assertNotIn("SHADOW-PRIVATE", str(result))

    def test_real_read_suppresses_candidate_and_records_reason(self):
        gateway, preview = self.approved()
        with patch.object(
            self.local, "chat",
            side_effect=[CANDIDATE, json_reply(claim="NOT PRESENT")],
        ) as model:
            result = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
                strict_grounding=True, shadow_claim_review=True,
            )
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.shadow_review_status, "invalid_response")
        self.assertEqual(result.shadow_invalid_reason, "claim_not_in_candidate")
        self.assertEqual(result.shadow_verdict_proposal, "unknown")
        self.assertTrue(result.candidate_suppressed)
        self.assertEqual(result.local_interpretation, "")
        self.assertFalse(result.receipt_after_turn)
        self.assertFalse(result.semantic_truth_verified)
        self.assertNotIn("NOT PRESENT", str(result))

    def test_cli_shows_reason_only_no_raw_model_text(self):
        original_history, memory = list(self.ai.history), self.ai.memory
        output = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch("satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                  side_effect=[True, True]) as consent,
            patch.object(self.local, "chat",
                         side_effect=[CANDIDATE, "SECRET_RAW_MODEL_OUTPUT"]) as model,
            redirect_stdout(output),
        ):
            self.assertTrue(handle_command(COMMAND, self.ai))
        log = output.getvalue()
        self.assertEqual(consent.call_count, 2)
        self.assertEqual(model.call_count, 2)
        self.assertIn("shadow_invalid_reason=response_format", log)
        self.assertIn("shadow_review=invalid_response", log)
        self.assertIn("candidate_suppressed=true", log)
        self.assertNotIn("SECRET_RAW_MODEL_OUTPUT", log)
        self.assertNotIn("Yunani", log)
        self.assertNotIn("PRIVATE-SECOND-LINE", log)
        self.assertEqual(self.ai.history, original_history)
        self.assertIs(self.ai.memory, memory)

    def test_shadow_flag_off_does_not_invoke_second_model(self):
        self.ai.settings.evidence_claim_shadow_enabled = False
        out = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch("satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                  side_effect=[True, True]),
            patch.object(self.local, "chat", return_value=CANDIDATE) as model,
            redirect_stdout(out),
        ):
            self.assertTrue(handle_command(COMMAND, self.ai))
        self.assertEqual(model.call_count, 1)
        self.assertNotIn("shadow_invalid_reason=", out.getvalue())
        self.assertNotIn("shadow_review=", out.getvalue())

    def test_consent_denial_blocks_read_and_both_model_calls(self):
        for answers in ([False], [True, False]):
            with self.subTest(answers=answers):
                output = io.StringIO()
                with (
                    trusted_receipt_terminal_turn(),
                    patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                          return_value=False),
                    patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                          return_value=False),
                    patch("satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                          side_effect=answers),
                    patch.object(SafeToolRegistry, "execute",
                                 side_effect=AssertionError("Unauthorized read")),
                    patch.object(self.local, "chat",
                                 side_effect=AssertionError("Unauthorized model")),
                    redirect_stdout(output),
                ):
                    self.assertTrue(handle_command(COMMAND, self.ai))

    def test_preview_is_offline_and_does_not_print_private_text(self):
        from scripts.preview_claim_shadow_diagnostics_h39 import main
        log = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("Unexpected network")):
            self.assertEqual(main(emit=log.append), 0)
        self.assertIn("checks=8/8", log[-1])
        self.assertNotIn("PRIVATE-SECOND-LINE", "\n".join(log))


if __name__ == "__main__":
    unittest.main()
