"""H39-C3b: conservative grounded answer gate; synthetic local only.

The reviewer does NOT verify truth or semantic entailment. The only
model answers it can release are an exact source excerpt wrapped in a
fixed neutral attribution frame. Reject other responses without echoing
them; use deterministic source fallback after the same approved read.
"""
from __future__ import annotations

from contextlib import nullcontext, redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_file_evidence_reply_h39 import (
    execute_approved_evidence_reply,
)
from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn
from satou.evaluation.extractive_answer_grounding_h39 import (
    review_extractive_answer, safe_source_fallback,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama, ProviderError
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry

SCOPE = EvidenceScope("c3b-synthetic-session", "c3b-synthetic-turn", "satou")
COMMAND = ('/tool-receipt reply_file_quote '
           '{"path":"sample.txt","quote":"Alpha beta","question":"Apa yang tertulis?"}')


def approved_gateway(workspace: Path, path="sample.txt"):
    registry = SafeToolRegistry(workspace)
    gateway = ToolPermissionGateway(
        registry, "read_workspace_file", {"path": path},
        available=lambda: True,
    )
    preview = gateway.preview
    if not gateway.approve(preview, terminal_accepted=True):
        raise AssertionError("synthetic approved gateway required")
    return gateway, preview


class ExtractiveGroundingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.path = self.workspace / "sample.txt"
        self.path.write_bytes(
            b"\xef\xbb\xbf" + "Alpha beta gamma.\r\nPRIVATE SECOND LINE\r\n".encode("utf-8")
        )
        self.local = Ollama("http://127.0.0.1:11434")
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(
                assistant_enabled=True, character_id="satou",
                workspace=self.workspace,
                evidence_aware_reply_enabled=True,
                evidence_answer_grounding_enabled=True,
            ),
            local=self.local,
            history=[{"role": "user", "content": "PRIVATE-CHAT-HISTORY"}],
            memory=object(),
        )

    def _execute(self, *, candidate="Alpha beta gamma.", quote="Alpha beta",
                 local_failure=False, scope=SCOPE, strict=True):
        gateway, preview = approved_gateway(self.workspace)
        if local_failure:
            model_patch = patch.object(
                self.local, "chat", side_effect=ProviderError("synthetic offline"),
            )
        else:
            model_patch = patch.object(self.local, "chat", return_value=candidate)
        with model_patch as model:
            outcome = execute_approved_evidence_reply(
                gateway, preview, scope=scope, quote=quote,
                question="Apa yang tertulis?", local=self.local,
                strict_grounding=strict,
            )
        return outcome, model

    def _cli(self, *, candidate="Kutipan menyatakan tiga huruf Yunani pertama.",
             approvals=(True, True), strict=True, command=COMMAND):
        self.ai.settings.evidence_answer_grounding_enabled = strict
        stdout = io.StringIO()
        with (
            trusted_receipt_terminal_turn(),
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch(
                "satou.core.trusted_file_evidence_reply_h39.require_exact_terminal_token",
                side_effect=approvals,
            ) as consent,
            patch.object(self.local, "chat", return_value=candidate) as model,
            redirect_stdout(stdout),
        ):
            handled = handle_command(command, self.ai)
        return handled, stdout.getvalue(), consent.call_count, model.call_count

    def _review(self, candidate):
        return review_extractive_answer(
            excerpt="Alpha beta gamma.", line_number=1,
            model_candidate=candidate,
        )

    def test_exact_source_excerpt_is_extractively_accepted(self):
        review = self._review("Alpha beta gamma.")
        self.assertEqual(review.status, "exact_extractive")
        self.assertEqual(review.public_answer, "Alpha beta gamma.")
        self.assertFalse(review.candidate_suppressed)
        self.assertFalse(review.semantic_truth_verified)

    def test_neutral_attribution_frame_is_extractively_accepted(self):
        for candidate in (
            'Dalam kutipan tertulis: "Alpha beta gamma."',
            'Kutipan berbunyi: “Alpha beta gamma.”',
            "Teks yang tertulis: Alpha beta gamma.",
            "Kutipan ini memuat: Alpha beta gamma.",
        ):
            with self.subTest(candidate=candidate):
                self.assertEqual(self._review(candidate).status, "exact_extractive")

    def test_owner_observed_extra_greek_alphabet_claim_is_suppressed(self):
        review = self._review(
            "Kutipan menyatakan tiga huruf Yunani pertama itu adalah "
            "Alpha, Beta, dan Gamma."
        )
        self.assertEqual(review.status, "fallback_unsupported")
        self.assertTrue(review.candidate_suppressed)
        self.assertNotIn("Yunani", review.public_answer)
        self.assertIn("Alpha beta gamma.", review.public_answer)
        self.assertFalse(review.semantic_truth_verified)

    def test_invented_numbers_and_external_references_suppressed(self):
        for candidate in (
            "Alpha beta gamma. Teks ini diterbitkan tahun 2028.",
            "Alpha beta gamma. Sumber lain mengonfirmasi isinya.",
            "Alpha beta gamma. Kesimpulannya pasti benar.",
            "Alpha beta gamma. Menurut Wikipedia tiga kata ini.",
        ):
            with self.subTest(candidate=candidate):
                review = self._review(candidate)
                self.assertEqual(review.status, "fallback_unsupported")
                self.assertTrue(review.candidate_suppressed)
                self.assertNotIn("2028", review.public_answer)
                self.assertNotIn("Wikipedia", review.public_answer)

    def test_negation_or_reordering_cannot_pass_lexical_shortcut(self):
        for candidate in (
            "Bukan Alpha beta gamma.",
            "Gamma beta Alpha.",
            "Alpha beta gamma. Bukan.",
            "alpha beta gamma.",
        ):
            self.assertEqual(self._review(candidate).status, "fallback_unsupported")

    def test_question_words_do_not_launder_unsupported_claims(self):
        review = self._review("Apa yang tertulis? Alpha beta gamma.")
        self.assertEqual(review.status, "fallback_unsupported")

    def test_unexpected_prefix_or_suffix_is_never_allowed(self):
        for candidate in (
            "Sudah diverifikasi: Alpha beta gamma.",
            "Kutipan ini membuktikan: Alpha beta gamma.",
            "Kutipan berbunyi: Alpha beta gamma. Karena itu benar.",
            "Alpha beta gamma. [VERIFIED]",
        ):
            self.assertEqual(self._review(candidate).status, "fallback_unsupported")

    def test_missing_model_has_distinct_fallback_status(self):
        for candidate in (None, ""):
            review = self._review(candidate)
            self.assertEqual(review.status, "fallback_no_model")
            self.assertFalse(review.candidate_suppressed)
            self.assertIn("baris 1", review.public_answer)

    def test_unsafe_candidate_does_not_leak_text(self):
        for candidate in ("HIDDEN SECRET\nAlpha beta gamma.",
                          "\x1b[31mAlpha beta gamma.",
                          "Alpha beta gamma. " * 80):
            review = self._review(candidate)
            self.assertTrue(review.candidate_suppressed)
            self.assertNotIn("HIDDEN SECRET", review.public_answer)

    def test_fallback_is_line_bound_and_does_not_verify_truth(self):
        answer = safe_source_fallback("Alpha beta gamma.", line_number=1)
        self.assertIn("baris 1", answer)
        self.assertIn("belum", answer)
        self.assertNotIn("PRIVATE SECOND LINE", answer)

    def test_invalid_excerpt_or_line_fails_closed(self):
        for excerpt, line in (
            ("", 1), ("Alpha\nbeta", 1), ("Alpha\x00beta", 1),
            ("x" * 251, 1), ("Alpha beta gamma.", 0),
            ("Alpha beta gamma.", 401), ("Alpha beta gamma.", True),
        ):
            with self.subTest(line=line):
                with self.assertRaises(ValueError):
                    safe_source_fallback(excerpt, line_number=line)

    def test_source_outer_whitespace_is_preserved_in_fallback(self):
        excerpt = "  Alpha beta gamma.  "
        fallback = safe_source_fallback(excerpt, line_number=1)
        self.assertIn("“  Alpha beta gamma.  ”", fallback)
        accepted = review_extractive_answer(
            excerpt=excerpt, line_number=1,
            model_candidate='Kutipan berbunyi: “  Alpha beta gamma.  ”',
        )
        self.assertEqual(accepted.status, "exact_extractive")

    def test_unicode_excerpt_only_exact_match_passes(self):
        quote = "Halo, dunia 👋."
        passed = review_extractive_answer(
            excerpt=quote, line_number=3,
            model_candidate="Kutipan berbunyi: " + quote,
        )
        self.assertEqual(passed.status, "exact_extractive")
        failed = review_extractive_answer(
            excerpt=quote, line_number=3,
            model_candidate="Kutipan menjelaskan sapaan ramah.",
        )
        self.assertEqual(failed.status, "fallback_unsupported")

    def test_real_bom_reader_with_model_extra_claim_is_suppressed(self):
        outcome, model = self._execute(
            candidate="Kutipan adalah tiga huruf Yunani pertama.",
        )
        self.assertEqual(model.call_count, 1)
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.matching_line, 1)
        self.assertEqual(outcome.excerpt, "Alpha beta gamma.")
        self.assertEqual(outcome.grounding_status, "fallback_unsupported")
        self.assertTrue(outcome.candidate_suppressed)
        self.assertTrue(outcome.local_model_used)
        self.assertEqual(outcome.local_interpretation, "")
        self.assertNotIn("Yunani", str(outcome))
        self.assertIn("Alpha beta gamma.", outcome.grounded_answer)
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.receipt_after_turn)
        self.assertFalse(outcome.semantic_truth_verified)

    def test_approved_local_model_exact_echo_passes_review(self):
        outcome, model = self._execute(
            candidate='Dalam kutipan tertulis: "Alpha beta gamma."',
        )
        self.assertEqual(outcome.grounding_status, "exact_extractive")
        self.assertFalse(outcome.candidate_suppressed)
        self.assertEqual(outcome.grounded_answer,
                         'Dalam kutipan tertulis: "Alpha beta gamma."')
        self.assertTrue(outcome.local_model_used)
        self.assertEqual(model.call_count, 1)

    def test_when_ollama_unavailable_use_grounded_source_fallback(self):
        outcome, model = self._execute(local_failure=True)
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.grounding_status, "fallback_no_model")
        self.assertIn("baris 1", outcome.grounded_answer)
        self.assertFalse(outcome.local_model_used)
        self.assertFalse(outcome.candidate_suppressed)
        self.assertEqual(model.call_count, 1)

    def test_legacy_c3a_execution_remains_unchanged_when_guard_off(self):
        candidate = "Kutipan menyatakan tiga huruf Yunani pertama."
        outcome, model = self._execute(candidate=candidate, strict=False)
        self.assertEqual(outcome.status, "succeeded")
        self.assertEqual(outcome.local_interpretation, candidate)
        self.assertEqual(outcome.grounding_status, "disabled")
        self.assertEqual(outcome.grounded_answer, "")
        self.assertFalse(outcome.candidate_suppressed)

    def test_cli_strict_shows_fallback_not_rejected_model_answer(self):
        history_before, memory_before = list(self.ai.history), self.ai.memory
        handled, output, asked, model_count = self._cli()
        self.assertTrue(handled)
        self.assertEqual(asked, 2)
        self.assertEqual(model_count, 1)
        self.assertIn('"sample.txt" baris 1: "Alpha beta gamma."', output)
        self.assertIn("Jawaban berbasis bukti (ekstraktif, bukan verifikasi fakta)", output)
        self.assertIn("grounding=fallback_unsupported", output)
        self.assertIn("candidate_suppressed=true", output)
        self.assertIn("model_local=true", output)
        self.assertIn("after_turn=false", output)
        self.assertIn("semantic_truth_verified=false", output)
        self.assertIn("no cloud upload; no memory write", output)
        self.assertNotIn("Yunani", output)
        self.assertNotIn("PRIVATE SECOND LINE", output)
        self.assertNotIn("PRIVATE-CHAT-HISTORY", output)
        self.assertEqual(self.ai.history, history_before)
        self.assertIs(self.ai.memory, memory_before)

    def test_cli_extractively_supported_output_no_fallback_notice(self):
        handled, output, asked, called = self._cli(
            candidate="Kutipan berbunyi: Alpha beta gamma.",
        )
        self.assertTrue(handled)
        self.assertEqual(asked, 2)
        self.assertEqual(called, 1)
        self.assertIn("grounding=exact_extractive", output)
        self.assertIn("candidate_suppressed=false", output)
        self.assertIn("Kutipan berbunyi: Alpha beta gamma.", output)

    def test_cli_grounding_flag_off_preserves_legacy_c3a_wording(self):
        handled, output, asked, called = self._cli(
            strict=False, candidate="Model menduga maknanya.",
        )
        self.assertTrue(handled)
        self.assertEqual(asked, 2)
        self.assertEqual(called, 1)
        self.assertIn("Penjelasan Qwen LOKAL (interpretasi, belum diverifikasi)", output)
        self.assertIn("Model menduga maknanya.", output)
        self.assertNotIn("grounding=", output)
        self.assertNotIn("candidate_suppressed=", output)
        self.assertIn("semantic_truth_verified=false; no cloud upload; no memory write.", output)

    def test_both_consents_still_required_when_strict(self):
        for approvals, expected_asks in (((False,), 1), ((True, False), 2)):
            with self.subTest(approvals=approvals):
                with patch.object(SafeToolRegistry, "execute",
                                  side_effect=AssertionError("must not read")):
                    handled, output, asked, called = self._cli(approvals=approvals)
                self.assertTrue(handled)
                self.assertEqual(asked, expected_asks)
                self.assertEqual(called, 0)
                self.assertNotIn("Jawaban berbasis bukti", output)

    def test_no_unique_match_still_does_not_call_model(self):
        handled, output, asked, called = self._cli(
            command=COMMAND.replace("Alpha beta", "not in file"),
        )
        self.assertTrue(handled)
        self.assertEqual(asked, 2)
        self.assertEqual(called, 0)
        self.assertIn("tidak ditemukan tepat sekali", output)
        self.assertNotIn("Jawaban berbasis bukti", output)

    def test_disabled_feature_does_not_grant_new_tool_permission(self):
        self.ai.settings.evidence_aware_reply_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("not authorized")):
            handled, output, asked, called = self._cli(approvals=())
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertEqual(called, 0)
        self.assertIn("SATOU_EVIDENCE_AWARE_REPLY_ENABLED", output)

    def test_second_character_receipt_isolated_and_no_history(self):
        scope = EvidenceScope("c3b-synthetic-session", "c3b-other-turn", "capri")
        outcome, _ = self._execute(
            candidate="Alpha beta gamma.", scope=scope,
        )
        self.assertTrue(outcome.receipt_during_turn)
        self.assertFalse(outcome.receipt_after_turn)
        self.assertEqual(outcome.grounding_status, "exact_extractive")
        self.assertFalse(outcome.semantic_truth_verified)

    def test_offline_preview_with_mock_local_model(self):
        from scripts.preview_extractive_answer_grounding_h39 import main
        log = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("No HTTP in preview")):
            self.assertEqual(main(emit=log.append), 0)
        self.assertIn("checks=9/9", log[-1])
        self.assertNotIn("PRIVATE SECOND LINE", "\n".join(log))


if __name__ == "__main__":
    unittest.main()
