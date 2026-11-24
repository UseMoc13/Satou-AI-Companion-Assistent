"""Offline H39-C3c tests; shadow verdict never releases C3b candidate."""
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
    _MODEL, _SCHEMA, parse_shadow_proposal, propose_local_claim_review,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama, ProviderError
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry

SCOPE = EvidenceScope("c3c-session", "c3c-turn", "satou")
COMMAND = ('/tool-receipt reply_file_quote '
           '{"path":"demo.txt","quote":"Alpha beta","question":"Apa artinya?"}')
CANDIDATE = "Kutipan menyatakan tiga huruf Yunani pertama."
CLAIM = "tiga huruf Yunani pertama"


def proposal(verdict="unsupported", claim=CLAIM, line=1):
    return json.dumps({"claim": claim, "verdict": verdict, "source_line": line})


class ShadowTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "demo.txt").write_bytes(
            b"\xef\xbb\xbf" + b"Alpha beta gamma.\r\nPRIVATE-SECOND-LINE\r\n"
        )
        self.local = Ollama("http://127.0.0.1:11434")
        self.ai = SimpleNamespace(
            local=self.local, memory=object(),
            history=[{"role": "user", "content": "PRIVATE-HISTORY"}],
            settings=SimpleNamespace(
                workspace=self.root, assistant_enabled=True,
                character_id="satou", evidence_aware_reply_enabled=True,
                evidence_answer_grounding_enabled=True,
                evidence_claim_shadow_enabled=True,
            ),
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

    def execute(self, first=CANDIDATE, second=None, *,
                shadow=True, strict=True, quote="Alpha beta"):
        gateway, preview = self.approved()
        with patch.object(
            self.local, "chat",
            side_effect=[first, proposal() if second is None else second],
        ) as model:
            result = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE,
                quote=quote, question="Apa artinya?", local=self.local,
                strict_grounding=strict, shadow_claim_review=shadow,
            )
        return result, model.call_args_list

    def cli(self, approvals=(True, True), *, shadow=True):
        self.ai.settings.evidence_claim_shadow_enabled = shadow
        output = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch("satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                  side_effect=approvals) as consent,
            patch.object(self.local, "chat",
                         side_effect=[CANDIDATE, proposal()]) as model,
            redirect_stdout(output),
        ):
            handled = handle_command(COMMAND, self.ai)
        return handled, output.getvalue(), consent.call_count, model.call_args_list

    def test_four_verdicts_are_untrusted_proposals(self):
        for verdict in ("supported", "unsupported", "contradicted",
                        "insufficient_evidence"):
            r = parse_shadow_proposal(
                proposal(verdict), candidate=CANDIDATE, source_line=1,
            )
            self.assertEqual(r.status, "proposed")
            self.assertEqual(r.proposed_verdict, verdict)
            self.assertFalse(r.semantic_support_verified)
            self.assertFalse(r.factual_truth_verified)

    def test_unknown_duplicate_and_invalid_json_fail_closed(self):
        bad = (
            "not json", "{}", chr(96)*3 + "json\n{}\n" + chr(96)*3,
            '{"claim":"x","verdict":"supported","source_line":1,"extra":1}',
            '{"claim":"x","verdict":"supported","source_line":1,"source_line":1}',
            proposal("not_a_verdict"), proposal(line=2),
            proposal(claim="NOT IN THE CANDIDATE"),
            '{"claim":null,"verdict":"supported","source_line":1}',
            '{"claim":"x","verdict":"supported","source_line":true}',
            '{"claim":"x","verdict":"supported","source_line":"1"}',
            "x" * 1200,
        )
        for raw in bad:
            with self.subTest(value=raw[:30]):
                r = parse_shadow_proposal(raw, candidate=CANDIDATE, source_line=1)
                self.assertEqual(r.status, "invalid_response")
                self.assertEqual(r.proposed_verdict, "unknown")

    def test_model_may_not_launder_multiline_or_foreign_claim(self):
        r = parse_shadow_proposal(
            proposal(claim="huruf\nYunani"), candidate=CANDIDATE, source_line=1,
        )
        self.assertEqual(r.status, "invalid_response")

    def test_invalid_context_rejected(self):
        for candidate, line in (("", 1), ("A\nB", 1), ("x"*481, 1),
                                (CANDIDATE, True), (CANDIDATE, 0)):
            with self.assertRaises(ValueError):
                parse_shadow_proposal(
                    proposal(), candidate=candidate, source_line=line,
                )

    def test_local_review_request_has_structured_schema_no_other_lines(self):
        with patch.object(self.local, "chat", return_value=proposal()) as model:
            r = propose_local_claim_review(
                self.local, excerpt="Alpha beta gamma.",
                candidate=CANDIDATE, source_line=1,
            )
        self.assertEqual(r.status, "proposed")
        self.assertEqual(model.call_count, 1)
        args, kwargs = model.call_args
        self.assertEqual(args[0], _MODEL)
        self.assertEqual(kwargs["format_schema"], _SCHEMA)
        self.assertEqual(len(args[1]), 2)
        self.assertNotIn("PRIVATE-SECOND-LINE", str(args[1]))
        self.assertNotIn("PRIVATE-HISTORY", str(args[1]))
        self.assertNotIn(str(self.root), str(args[1]))

    def test_source_edge_whitespace_is_preserved_in_review_context(self):
        excerpt = "  Alpha beta gamma.  "
        with patch.object(self.local, "chat", return_value=proposal()) as model:
            result = propose_local_claim_review(
                self.local, excerpt=excerpt, candidate=CANDIDATE,
                source_line=1,
            )
        self.assertEqual(result.status, "proposed")
        self.assertIn(excerpt, model.call_args.args[1][1]["content"])

    def test_bad_local_endpoint_rejected(self):
        for url in ("http://localhost:11434",
                    "http://127.0.0.1:11435",
                    "http://127.0.0.1:11434@bad.example"):
            with self.assertRaises(ValueError):
                propose_local_claim_review(
                    Ollama(url), excerpt="Alpha beta gamma.",
                    candidate=CANDIDATE, source_line=1,
                )

    def test_real_approved_read_calls_local_twice_hides_candidate(self):
        r, calls = self.execute()
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.status, "succeeded")
        self.assertEqual(r.matching_line, 1)
        self.assertEqual(r.grounding_status, "fallback_unsupported")
        self.assertTrue(r.candidate_suppressed)
        self.assertEqual(r.local_interpretation, "")
        self.assertEqual(r.shadow_review_status, "proposed")
        self.assertEqual(r.shadow_verdict_proposal, "unsupported")
        self.assertTrue(r.shadow_local_call)
        self.assertNotIn("Yunani", str(r))
        self.assertNotIn("PRIVATE-SECOND-LINE", str(r))
        self.assertTrue(r.receipt_during_turn)
        self.assertFalse(r.receipt_after_turn)
        self.assertFalse(r.semantic_truth_verified)

    def test_false_proposed_supported_never_releases_answer(self):
        r, calls = self.execute(second=proposal("supported"))
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.shadow_verdict_proposal, "supported")
        self.assertEqual(r.local_interpretation, "")
        self.assertTrue(r.candidate_suppressed)
        self.assertEqual(r.grounding_status, "fallback_unsupported")

    def test_invalid_shadow_response_preserves_fallback(self):
        r, calls = self.execute(second="bad JSON")
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.shadow_review_status, "invalid_response")
        self.assertEqual(r.shadow_verdict_proposal, "unknown")
        self.assertIn("Alpha beta gamma.", r.grounded_answer)

    def test_second_model_error_preserves_fallback(self):
        gateway, preview = self.approved()
        with patch.object(
            self.local, "chat",
            side_effect=[CANDIDATE, ProviderError("offline")],
        ) as model:
            r = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
                strict_grounding=True, shadow_claim_review=True,
            )
        self.assertEqual(model.call_count, 2)
        self.assertEqual(r.shadow_review_status, "unavailable")
        self.assertEqual(r.local_interpretation, "")
        self.assertEqual(r.grounding_status, "fallback_unsupported")

    def test_exact_and_missing_quote_skip_shadow(self):
        r, calls = self.execute(first="Alpha beta gamma.")
        self.assertEqual(len(calls), 1)
        self.assertEqual(r.grounding_status, "exact_extractive")
        self.assertEqual(r.shadow_review_status, "disabled")
        r, calls = self.execute(quote="missing")
        self.assertEqual(len(calls), 0)
        self.assertEqual(r.status, "no_unique_match")

    def test_first_local_error_does_not_call_shadow(self):
        gateway, preview = self.approved()
        with patch.object(
            self.local, "chat",
            side_effect=ProviderError("offline"),
        ) as model:
            r = execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
                strict_grounding=True, shadow_claim_review=True,
            )
        self.assertEqual(model.call_count, 1)
        self.assertEqual(r.grounding_status, "fallback_no_model")
        self.assertEqual(r.shadow_review_status, "disabled")

    def test_shadow_cannot_bypass_c3b(self):
        gateway, preview = self.approved()
        with self.assertRaises(ValueError):
            execute_approved_evidence_reply(
                gateway, preview, scope=SCOPE, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
                strict_grounding=False, shadow_claim_review=True,
            )

    def test_cli_prints_only_proposal_status_and_no_candidate(self):
        history, memory = list(self.ai.history), self.ai.memory
        ok, out, consent, calls = self.cli()
        self.assertTrue(ok)
        self.assertEqual(consent, 2)
        self.assertEqual(len(calls), 2)
        self.assertIn("maks 1 panggilan review tambahan", out)
        self.assertIn("shadow_review=proposed", out)
        self.assertIn("shadow_verdict_proposal=unsupported", out)
        self.assertIn("shadow_semantic_verified=false", out)
        self.assertIn("candidate_suppressed=true", out)
        self.assertIn("after_turn=false", out)
        self.assertNotIn("Yunani", out)
        self.assertNotIn("PRIVATE-SECOND-LINE", out)
        self.assertNotIn("PRIVATE-HISTORY", out)
        self.assertEqual(self.ai.history, history)
        self.assertIs(self.ai.memory, memory)

    def test_denied_first_or_second_confirmation_never_reads(self):
        for values, count in (((False,), 1), ((True, False), 2)):
            with patch.object(
                SafeToolRegistry, "execute",
                side_effect=AssertionError("not authorized"),
            ):
                ok, out, approvals, calls = self.cli(values)
            self.assertTrue(ok)
            self.assertEqual(approvals, count)
            self.assertEqual(len(calls), 0)
            self.assertNotIn("shadow_review=", out)

    def test_shadow_flag_off_preserves_c3b_one_call(self):
        ok, out, approvals, calls = self.cli(shadow=False)
        self.assertTrue(ok)
        self.assertEqual(approvals, 2)
        self.assertEqual(len(calls), 1)
        self.assertIn("grounding=fallback_unsupported", out)
        self.assertNotIn("shadow_review=", out)
        self.assertNotIn("panggilan review tambahan", out)

    def test_receipt_is_scoped_to_one_turn_and_character(self):
        gateway, preview = self.approved()
        other = EvidenceScope("c3c-session", "other-turn", "capri")
        with patch.object(
            self.local, "chat", side_effect=[CANDIDATE, proposal()],
        ):
            r = execute_approved_evidence_reply(
                gateway, preview, scope=other, quote="Alpha beta",
                question="Apa artinya?", local=self.local,
                strict_grounding=True, shadow_claim_review=True,
            )
        self.assertEqual(r.shadow_review_status, "proposed")
        self.assertFalse(r.receipt_after_turn)

    def test_offline_preview_no_network(self):
        from scripts.preview_claim_provenance_shadow_h39 import main
        log = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("No network permitted")):
            self.assertEqual(main(emit=log.append), 0)
        self.assertIn("checks=10/10", log[-1])


if __name__ == "__main__":
    unittest.main()
