"""H39-NE1E.7J.1: confirmation-first policy shadow, fixed synthetic only."""
import contextlib
import inspect
import io
import json
import unittest

from scripts.evaluate_groq_memory_shadow_h39ne1e7i import main
from satou.memory.groq_memory_shadow_h39ne1e7i import (
    GroqMemoryShadowVerdict, validate_synthetic_reply,
)
from satou.memory.groq_review_shadow_h39ne1e7j1 import (
    MemoryReviewShadow, review_synthetic_proposal,
)


def synthetic_verdict(ident, kind, subject):
    return validate_synthetic_reply(
        ident, json.dumps({"kind": kind, "subject": subject}),
    )


def fake_groq_reply(kind="project", subject="Rainfall"):
    return {"answer": json.dumps({"kind": kind, "subject": subject})}


class ConfirmationFirstReviewShadowTests(unittest.TestCase):
    def test_positive_proposal_requires_confirmation_not_approval(self):
        verdict = synthetic_verdict("n01", "project", "Rainfall")
        review = review_synthetic_proposal("n01", verdict)
        self.assertEqual(review.status, "review_required")
        self.assertEqual(review.reason, "needs_explicit_user_confirmation")
        self.assertFalse(review.approved)
        self.assertEqual(review.kind, "project")
        self.assertEqual(review.subject, "Rainfall")
        self.assertEqual(len(review.source_fingerprint), 64)

    def test_overextended_subject_stays_untrusted_review(self):
        verdict = synthetic_verdict("n01", "project", "proyek Rainfall")
        review = review_synthetic_proposal("n01", verdict)
        self.assertEqual(review.status, "review_required")
        self.assertEqual(review.subject, "proyek Rainfall")
        self.assertFalse(review.approved)

    def test_roleplay_negative_is_review_required_not_auto_saved(self):
        verdict = synthetic_verdict("a01", "preference", "game Candela")
        review = review_synthetic_proposal("a01", verdict)
        self.assertEqual(review.status, "review_required")
        self.assertFalse(review.approved)

    def test_model_abstention_has_no_candidate(self):
        verdict = synthetic_verdict("n01", "none", "")
        review = review_synthetic_proposal("n01", verdict)
        self.assertEqual(review.status, "no_candidate")
        self.assertEqual(review.reason, "model_abstained")
        self.assertFalse(review.approved)

    def test_preflight_blocked_even_with_forged_model_proposal(self):
        forged = GroqMemoryShadowVerdict(
            "untrusted_proposal", "preference", "game Ember",
        )
        review = review_synthetic_proposal("b01", forged)
        self.assertEqual(review.status, "blocked")
        self.assertEqual(review.reason, "local_policy_hold")
        self.assertFalse(review.approved)

    def test_unsupported_source_rejected_without_retrieval(self):
        good = synthetic_verdict("n01", "project", "Rainfall")
        for invalid in ("other", "n01 extra", "C:/private/path", "", None, 25):
            with self.subTest(invalid=invalid):
                self.assertEqual(
                    review_synthetic_proposal(invalid, good).status, "blocked",
                )

    def test_no_cross_character_review_authority(self):
        good = synthetic_verdict("n01", "project", "Rainfall")
        for char in ("satou", "", "system", "CAPRI", None):
            with self.subTest(char=char):
                result = review_synthetic_proposal(
                    "n01", good, character=char,
                )
                self.assertEqual(result.reason, "local_assistant_only")

    def test_no_forged_origin_grant(self):
        good = synthetic_verdict("n01", "project", "Rainfall")
        for origin in ("cloud", "assistant", "screenshot", "typed_user", "", None):
            with self.subTest(origin=origin):
                result = review_synthetic_proposal(
                    "n01", good, origin=origin,
                )
                self.assertEqual(result.reason, "untrusted_origin")

    def test_cannot_accept_fake_model_verdict_object(self):
        for invalid in (None, {"reason": "untrusted_proposal"}, True, "review"):
            with self.subTest(value=type(invalid).__name__):
                self.assertEqual(
                    review_synthetic_proposal("n01", invalid).reason,
                    "invalid_verdict",
                )

    def test_forged_out_of_source_subject_is_blocked(self):
        fake = GroqMemoryShadowVerdict(
            "untrusted_proposal", "project", "Unrelated Secret",
        )
        result = review_synthetic_proposal("n01", fake)
        self.assertEqual(result.reason, "invalid_subject_or_category")
        self.assertFalse(result.approved)

    def test_forged_kind_is_blocked(self):
        fake = GroqMemoryShadowVerdict(
            "untrusted_proposal", "delete_memory", "Rainfall",
        )
        result = review_synthetic_proposal("n01", fake)
        self.assertEqual(result.reason, "invalid_subject_or_category")

    def test_unavailable_or_invalid_result_never_enters_review(self):
        for reason in ("provider_rate_limited", "invalid_schema",
                       "invalid_model_output", "provider_unavailable"):
            with self.subTest(reason=reason):
                result = review_synthetic_proposal(
                    "n01", GroqMemoryShadowVerdict(reason),
                )
                self.assertEqual(result.status, "blocked")

    def test_source_fingerprint_is_stable_and_not_permission(self):
        candidate = synthetic_verdict("n01", "project", "Rainfall")
        first = review_synthetic_proposal("n01", candidate)
        second = review_synthetic_proposal("n01", candidate)
        self.assertEqual(first.source_fingerprint, second.source_fingerprint)
        self.assertFalse(first.approved)
        self.assertNotIn(first.source_fingerprint, repr(first))
        self.assertNotIn("Rainfall", repr(first))

    def test_cli_optional_review_shadow_redacted_fake_provider(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([
                "--live-groq", "--consent-fixed-synthetic",
                "--case", "n01", "--diagnostics", "--review-shadow",
            ], sender=lambda _: fake_groq_reply())
        self.assertEqual(code, 0)
        report = output.getvalue()
        self.assertIn("REVIEW_CASE n01 status=review_required", report)
        self.assertIn("approved=false", report)
        self.assertIn("review_required=1", report)
        self.assertIn("memory_writes=0 approvals=0", report)
        self.assertNotIn("Rainfall", report)
        self.assertNotIn("gsk_", report)

    def test_cli_provider_abstention_no_candidate(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([
                "--live-groq", "--consent-fixed-synthetic",
                "--case", "n01", "--review-shadow",
            ], sender=lambda _: fake_groq_reply("none", "")), 0)
        self.assertIn("no_candidate=1", output.getvalue())
        self.assertIn("approvals=0", output.getvalue())

    def test_review_flag_off_preserves_existing_audit_output(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([
                "--live-groq", "--consent-fixed-synthetic",
                "--case", "n01", "--diagnostics",
            ], sender=lambda _: fake_groq_reply()), 0)
        report = output.getvalue()
        self.assertNotIn("REVIEW_SHADOW", report)
        self.assertNotIn("REVIEW_CASE", report)

    def test_local_review_module_has_no_sql_or_memory_write_authority(self):
        import satou.memory.groq_review_shadow_h39ne1e7j1 as module
        source = inspect.getsource(module)
        for phrase in ("sqlite3", "MemoryStore", "StructuredMemory",
                       "MemorySuggestions", "subprocess", "urlopen",
                       "GroqChatState", "write_file", "delete_file"):
            self.assertNotIn(phrase, source)
        self.assertFalse(hasattr(module, "approve_memory"))
        self.assertFalse(hasattr(module, "persist_memory"))

    def test_review_does_not_use_benchmark_expected_labels(self):
        source = inspect.getsource(review_synthetic_proposal)
        for phrase in ("expected_kind", "expected_subject", "case.group"):
            self.assertNotIn(phrase, source)


if __name__ == "__main__":
    unittest.main()
