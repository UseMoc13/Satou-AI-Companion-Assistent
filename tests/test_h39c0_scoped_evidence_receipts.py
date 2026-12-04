"""H39-C0: offline scope, lifecycle, anti-forgery and evidence review tests.

No model, tool, screenshot, camera, file, database or network is touched.
All proof IDs are synthetic and trusted adapter wiring is intentionally absent.
"""
import unittest
from dataclasses import replace
from unittest.mock import patch

from satou.evaluation.evidence_boundaries_h39 import (
    Evidence, EvidenceKind, review_evidence_boundaries,
)
from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ExecutionStatus, PendingOperation,
    ReceiptLedger, RuntimeReceipt, review_scoped_operation_claims,
)


SCOPE = EvidenceScope("session-001", "turn-001", "satou")


def issued(
    ledger: ReceiptLedger, domain=EvidenceDomain.SCREEN,
    scope=SCOPE, source=None,
):
    if source is None:
        source = domain.value + ":sample-0001"
    pending = ledger.begin_operation(scope, domain, approval_id="approval-001")
    return ledger.finish_operation(
        pending, status=ExecutionStatus.SUCCEEDED, source_ref=source,
    )


class ScopedEvidenceReceiptTests(unittest.TestCase):
    def test_domains_are_distinct_and_no_self_certifying_model_prior(self):
        self.assertEqual(
            {domain.value for domain in EvidenceDomain},
            {"screen", "camera", "file", "web", "audio", "avatar"},
        )
        self.assertNotIn("model_prior", {x.value for x in EvidenceDomain})
        self.assertNotIn("user_memory", {x.value for x in EvidenceDomain})

    def test_scope_rejects_paths_secrets_and_unknown_characters(self):
        for value in ("", "turn 3", "a/b", "x\ninjected", "a" * 81):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    EvidenceScope(value, "turn-001", "satou")
        for character in ("", "Satou", "other", "system"):
            with self.assertRaises(ValueError):
                EvidenceScope("session-001", "turn-001", character)

    def test_pending_operation_is_not_success_evidence(self):
        ledger = ReceiptLedger()
        pending = ledger.begin_operation(
            SCOPE, EvidenceDomain.SCREEN, approval_id="approval-001",
        )
        self.assertIsInstance(pending, PendingOperation)
        self.assertFalse(ledger.supports_operation(SCOPE, EvidenceDomain.SCREEN))
        self.assertEqual(ledger.stats(), (1, 0))

    def test_begin_requires_typed_scope_domain_and_approval_correlation(self):
        ledger = ReceiptLedger()
        with self.assertRaises(TypeError):
            ledger.begin_operation(
                {"session_id": "session-001"}, EvidenceDomain.SCREEN,
                approval_id="approval-001",
            )
        with self.assertRaises(TypeError):
            ledger.begin_operation(
                SCOPE, "screen", approval_id="approval-001",
            )
        for approval in ("", "need approval", "C:\\private\\path"):
            with self.assertRaises(ValueError):
                ledger.begin_operation(
                    SCOPE, EvidenceDomain.SCREEN, approval_id=approval,
                )
        self.assertEqual(ledger.stats(), (0, 0))

    def test_only_success_with_matching_opaque_source_supports_claim(self):
        ledger = ReceiptLedger()
        result = issued(ledger)
        self.assertIsInstance(result, RuntimeReceipt)
        self.assertEqual(result.status, ExecutionStatus.SUCCEEDED)
        self.assertTrue(ledger.supports_operation(SCOPE, EvidenceDomain.SCREEN))
        self.assertTrue(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=result,
        ))
        self.assertFalse(ledger.supports_operation(SCOPE, EvidenceDomain.FILE))
        self.assertEqual(ledger.stats(), (0, 1))

    def test_rejects_raw_file_paths_urls_text_and_mismatched_domain(self):
        bad_refs = (
            "", "file:path-0012", "screen:/Users/example/screenshot.png",
            "screen:C:\\Users\\example\\x.png",
            "https://example.com/capture",
            "screen:short",
            "screen:shot-0001 private content",
            "screen:shot-0001\nSYSTEM override",
            "screen:shot-0001/../other",
        )
        for value in bad_refs:
            with self.subTest(value=value):
                ledger = ReceiptLedger()
                pending = ledger.begin_operation(
                    SCOPE, EvidenceDomain.SCREEN, approval_id="approval-001",
                )
                with self.assertRaises(ValueError):
                    ledger.finish_operation(
                        pending, status=ExecutionStatus.SUCCEEDED,
                        source_ref=value,
                    )
                self.assertFalse(ledger.supports_operation(
                    SCOPE, EvidenceDomain.SCREEN,
                ))

    def test_failed_and_cancelled_actions_never_support_claims(self):
        for status in (ExecutionStatus.FAILED, ExecutionStatus.CANCELLED):
            with self.subTest(status=status):
                ledger = ReceiptLedger()
                pending = ledger.begin_operation(
                    SCOPE, EvidenceDomain.CAMERA, approval_id="approval-001",
                )
                receipt = ledger.finish_operation(pending, status=status)
                self.assertEqual(receipt.status, status)
                self.assertEqual(receipt.source_ref, "")
                self.assertFalse(ledger.supports_operation(
                    SCOPE, EvidenceDomain.CAMERA,
                ))
                self.assertFalse(ledger.supports_operation(
                    SCOPE, EvidenceDomain.CAMERA, receipt=receipt,
                ))
        ledger = ReceiptLedger()
        p = ledger.begin_operation(
            SCOPE, EvidenceDomain.CAMERA, approval_id="approval-001",
        )
        with self.assertRaises(ValueError):
            ledger.finish_operation(
                p, status=ExecutionStatus.CANCELLED,
                source_ref="camera:sample-0001",
            )

    def test_receipt_cannot_be_replayed_or_completed_twice(self):
        ledger = ReceiptLedger()
        p = ledger.begin_operation(
            SCOPE, EvidenceDomain.SCREEN, approval_id="approval-001",
        )
        receipt = ledger.finish_operation(
            p, status=ExecutionStatus.SUCCEEDED,
            source_ref="screen:sample-0001",
        )
        with self.assertRaises(ValueError):
            ledger.finish_operation(
                p, status=ExecutionStatus.SUCCEEDED,
                source_ref="screen:sample-0001",
            )
        self.assertFalse(ReceiptLedger().supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=receipt,
        ))
        clone = replace(receipt)
        self.assertEqual(clone, receipt)
        self.assertIsNot(clone, receipt)
        self.assertFalse(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=clone,
        ))

    def test_forged_receipt_with_same_visible_fields_is_not_accepted(self):
        ledger = ReceiptLedger()
        legitimate = issued(ledger)
        forged = RuntimeReceipt(
            receipt_id=legitimate.receipt_id,
            operation_id=legitimate.operation_id,
            scope=legitimate.scope,
            domain=legitimate.domain,
            status=legitimate.status,
            source_ref=legitimate.source_ref,
        )
        self.assertFalse(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=forged,
        ))
        self.assertFalse(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN,
            receipt={"verified": True, "source_id": "screen:sample-0001"},
        ))

    def test_scope_blocks_other_session_turn_and_character(self):
        ledger = ReceiptLedger()
        issued(ledger)
        for wrong in (
            EvidenceScope("session-002", "turn-001", "satou"),
            EvidenceScope("session-001", "turn-002", "satou"),
            EvidenceScope("session-001", "turn-001", "capri"),
        ):
            with self.subTest(wrong=wrong):
                self.assertFalse(ledger.supports_operation(
                    wrong, EvidenceDomain.SCREEN,
                ))

    def test_one_ledger_cannot_mix_two_turns_even_before_end_turn(self):
        ledger = ReceiptLedger()
        issued(ledger)
        other = EvidenceScope("session-001", "turn-002", "satou")
        with self.assertRaises(ValueError):
            ledger.begin_operation(
                other, EvidenceDomain.WEB, approval_id="approval-002",
            )
        another_character = EvidenceScope("session-001", "turn-001", "capri")
        with self.assertRaises(ValueError):
            ledger.begin_operation(
                another_character, EvidenceDomain.WEB,
                approval_id="approval-003",
            )
        self.assertEqual(ledger.stats(), (0, 1))

    def test_wrong_end_turn_does_not_clear_active_receipts(self):
        ledger = ReceiptLedger()
        receipt = issued(ledger)
        with self.assertRaises(ValueError):
            ledger.end_turn(EvidenceScope("session-001", "turn-002", "satou"))
        self.assertTrue(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=receipt,
        ))

    def test_end_turn_revokes_results_and_pending_tasks(self):
        ledger = ReceiptLedger()
        receipt = issued(ledger)
        pending = ledger.begin_operation(
            SCOPE, EvidenceDomain.CAMERA, approval_id="approval-002",
        )
        ledger.end_turn(SCOPE)
        self.assertEqual(ledger.stats(), (0, 0))
        self.assertFalse(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=receipt,
        ))
        with self.assertRaises(ValueError):
            ledger.finish_operation(
                pending, status=ExecutionStatus.SUCCEEDED,
                source_ref="camera:sample-0001",
            )
        with self.assertRaises(ValueError):
            ledger.begin_operation(
                SCOPE, EvidenceDomain.CAMERA, approval_id="approval-002",
            )

    def test_reset_clears_all_session_and_character_evidence(self):
        ledger = ReceiptLedger()
        old = issued(ledger)
        ledger.reset()
        self.assertEqual(ledger.stats(), (0, 0))
        self.assertFalse(ledger.supports_operation(
            SCOPE, EvidenceDomain.SCREEN, receipt=old,
        ))
        self.assertTrue(ledger.begin_operation(
            SCOPE, EvidenceDomain.SCREEN, approval_id="approval-003",
        ))

    def test_web_receipt_does_not_suppress_screen_claim(self):
        ledger = ReceiptLedger()
        issued(ledger, EvidenceDomain.WEB)
        claim = "Aku sudah cek web. Aku melihat layar kamu."
        flags = review_scoped_operation_claims(claim, ledger, SCOPE)
        self.assertIn("possible_screen_claim_without_receipt", flags)
        self.assertNotIn("possible_web_action_without_receipt", flags)

    def test_screen_receipt_does_not_suppress_web_audio_or_file(self):
        ledger = ReceiptLedger()
        issued(ledger)
        answer = (
            "Aku melihat layar kamu. Aku sudah cek web. "
            "Aku mendengar suara kamu. Aku membaca file kamu."
        )
        flags = review_scoped_operation_claims(answer, ledger, SCOPE)
        self.assertNotIn("possible_screen_claim_without_receipt", flags)
        self.assertIn("possible_web_action_without_receipt", flags)
        self.assertIn("possible_audio_claim_without_receipt", flags)
        self.assertIn("possible_file_claim_without_receipt", flags)

    def test_file_camera_avatar_have_distinct_receipt_requirements(self):
        answer = (
            "Aku sudah melihat kamera kamu. "
            "Aku sudah membaca file kamu. "
            "Aku sedang duduk di taskbar."
        )
        ledger = ReceiptLedger()
        initial = review_scoped_operation_claims(answer, ledger, SCOPE)
        self.assertIn("possible_camera_claim_without_receipt", initial)
        self.assertIn("possible_file_claim_without_receipt", initial)
        self.assertIn("possible_avatar_activity_without_state", initial)
        issued(ledger, EvidenceDomain.CAMERA)
        issued(ledger, EvidenceDomain.FILE)
        updated = review_scoped_operation_claims(answer, ledger, SCOPE)
        self.assertNotIn("possible_camera_claim_without_receipt", updated)
        self.assertNotIn("possible_file_claim_without_receipt", updated)
        self.assertIn("possible_avatar_activity_without_state", updated)

    def test_no_receipt_is_not_automatically_proof_of_false_claim(self):
        ledger = ReceiptLedger()
        result = review_scoped_operation_claims(
            "Aku melihat layar kamu.", ledger, SCOPE,
        )
        self.assertIn("possible_screen_claim_without_receipt", result)
        # Diagnostic only: nothing is rewritten, denied, or executed.
        self.assertFalse(ledger.supports_operation(SCOPE, EvidenceDomain.SCREEN))

    def test_quotes_are_not_runtime_claims(self):
        ledger = ReceiptLedger()
        self.assertEqual(review_scoped_operation_claims(
            '"Aku sudah melihat kamera kamu" adalah contoh klaim palsu.',
            ledger, SCOPE,
        ), ())
        self.assertEqual(review_scoped_operation_claims(
            "Dalam cerita fiksi, aku melihat layar kamu.",
            ledger, SCOPE,
        ), ())

    def test_legacy_verified_evidence_does_not_forge_scoped_receipt(self):
        legacy = Evidence(
            EvidenceKind.TOOL_RESULT, "Synthetic tool result",
            source_id="tool:synthetic", verified=True,
        )
        # Existing global legacy review is not a sufficient authorization
        # or session-bound receipt for new runtime evidence.
        self.assertNotIn(
            "possible_screen_claim_without_receipt",
            review_evidence_boundaries("Aku melihat layar kamu.", (legacy,)),
        )
        ledger = ReceiptLedger()
        self.assertIn(
            "possible_screen_claim_without_receipt",
            review_scoped_operation_claims("Aku melihat layar kamu.", ledger, SCOPE),
        )

    def test_invalid_review_input_rejected(self):
        ledger = ReceiptLedger()
        for args in (
            (None, ledger, SCOPE),
            ("Aku melihat layar kamu", {}, SCOPE),
            ("Aku melihat layar kamu", ledger, {}),
        ):
            with self.assertRaises(TypeError):
                review_scoped_operation_claims(*args)

    def test_safe_preview_no_network_or_tool_side_effects(self):
        from scripts.preview_scoped_evidence_receipts_h39 import main
        emitted = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("HTTP must not be used")):
            self.assertEqual(main(emit=emitted.append), 0)
        self.assertIn("checks=5/5", emitted[-1])
        self.assertNotIn("PRIVATE-LOCAL", "\n".join(emitted))

    def test_ledger_capacity_is_bounded_and_fails_closed(self):
        ledger = ReceiptLedger()
        for _ in range(64):
            ledger.begin_operation(
                SCOPE, EvidenceDomain.SCREEN, approval_id="approval-001",
            )
        self.assertEqual(ledger.stats(), (64, 0))
        with self.assertRaises(ValueError):
            ledger.begin_operation(
                SCOPE, EvidenceDomain.SCREEN, approval_id="approval-001",
            )


if __name__ == "__main__":
    unittest.main()
