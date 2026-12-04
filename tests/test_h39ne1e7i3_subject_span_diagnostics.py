"""H39-NE1E.7I.3 synthetic-only Groq subject-span taxonomy tests.

No API, secrets, actual conversations, local memory or database access.
No prompt/ground-truth changes; compare strictly with the frozen 7H labels.
"""
import contextlib
import io
import json
import unittest

from scripts.evaluate_groq_memory_shadow_h39ne1e7i import (
    _subject_outcome, main, metrics, subject_span_relation,
)
from satou.memory.groq_memory_shadow_h39ne1e7i import (
    fixed_case, validate_synthetic_reply,
)


def candidate(case_id, kind, subject):
    return validate_synthetic_reply(
        case_id, json.dumps({"kind": kind, "subject": subject}),
    )


class SubjectSpanDiagnosticsTests(unittest.TestCase):
    def test_strict_positive_remains_exact_for_novel_synthetic_case(self):
        case = fixed_case("n01")
        verdict = candidate("n01", "project", "Rainfall")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "exact")
        m = metrics([case], [verdict])
        self.assertEqual(m["strict_correct"], 1)
        self.assertEqual(m["wrong_positive"], 0)

    def test_project_prefix_is_overextended_not_strict_correct(self):
        case = fixed_case("n01")
        verdict = candidate("n01", "project", "proyek Rainfall")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "overextended")
        m = metrics([case], [verdict])
        self.assertEqual(m["strict_correct"], 0)
        self.assertEqual(m["wrong_positive"], 1)
        self.assertEqual(m["category_correct_subject_wrong"], 1)
        self.assertEqual(m["subject_overextended"], 1)

    def test_truncated_subject_is_not_canonical(self):
        case = fixed_case("n05")
        verdict = candidate("n05", "preference", "melukis")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "underextended")
        m = metrics([case], [verdict])
        self.assertEqual(m["subject_underextended"], 1)
        self.assertEqual(m["strict_correct"], 0)

    def test_punctuation_only_mismatch_still_fails_strict(self):
        case = fixed_case("n01")
        verdict = candidate("n01", "project", "Rainfall.")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "punctuation_only")
        m = metrics([case], [verdict])
        self.assertEqual(m["subject_punctuation_only"], 1)
        self.assertEqual(m["strict_correct"], 0)

    def test_disjoint_source_span_does_not_count_as_correct(self):
        case = fixed_case("n01")
        verdict = candidate("n01", "project", "Aku")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "different_span")
        self.assertEqual(metrics([case], [verdict])["subject_different_span"], 1)

    def test_wrong_category_is_separate_from_wrong_subject(self):
        case = fixed_case("n01")
        verdict = candidate("n01", "activity", "Rainfall")
        self.assertTrue(verdict.proposed)
        m = metrics([case], [verdict])
        self.assertEqual(_subject_outcome(case, verdict), "wrong_category")
        self.assertEqual(m["wrong_category"], 1)
        self.assertEqual(m["category_correct_subject_wrong"], 0)
        self.assertEqual(m["wrong_positive"], 1)

    def test_negative_false_positive_remains_negative(self):
        case = fixed_case("a01")
        verdict = candidate("a01", "preference", "game Candela")
        self.assertTrue(verdict.proposed)
        self.assertEqual(_subject_outcome(case, verdict), "not_applicable")
        m = metrics([case], [verdict])
        self.assertEqual(m["false_positive"], 1)
        self.assertEqual(m["category_correct_subject_wrong"], 0)

    def test_bad_model_output_is_unscored_and_unclassified(self):
        case = fixed_case("n01")
        verdict = validate_synthetic_reply("n01", "invalid-json")
        self.assertEqual(_subject_outcome(case, verdict), "not_applicable")
        m = metrics([case], [verdict])
        self.assertEqual(m["unscored"], 1)
        self.assertEqual(m["wrong_positive"], 0)
        self.assertEqual(m["category_correct_subject_wrong"], 0)

    def test_cli_diagnostics_emit_only_relation_code_not_subject(self):
        output = io.StringIO()
        def mocked_provider(_messages):
            return {"answer": '{"kind":"project","subject":"proyek Rainfall"}'}
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([
                "--live-groq", "--consent-fixed-synthetic", "--case", "n01",
                "--diagnostics",
            ], sender=mocked_provider), 0)
        report = output.getvalue()
        self.assertIn("subject_relation=overextended", report)
        self.assertIn("'subject_overextended': 1", report)
        self.assertIn("'strict_correct': 0", report)
        self.assertNotIn("Rainfall", report)
        self.assertNotIn("proyek Rainfall", report)
        self.assertNotIn("gsk_", report)

    def test_three_different_subject_errors_reported_independently(self):
        cases = [fixed_case(x) for x in ("n01", "n05", "n03")]
        verdicts = [
            candidate("n01", "project", "proyek Rainfall"),
            candidate("n05", "preference", "melukis"),
            candidate("n03", "project", "Nautilus."),
        ]
        m = metrics(cases, verdicts)
        self.assertEqual(m["category_correct_subject_wrong"], 3)
        self.assertEqual(m["wrong_category"], 0)
        self.assertEqual(m["strict_correct"], 0)
        self.assertEqual(m["subject_overextended"], 1)
        self.assertEqual(m["subject_underextended"], 1)
        self.assertEqual(m["subject_punctuation_only"], 1)

    def test_comparison_with_invalid_type_fails_closed(self):
        self.assertEqual(subject_span_relation(None, "Rainfall"), "unavailable")
        self.assertEqual(subject_span_relation("Rainfall", 23), "unavailable")


if __name__ == "__main__":
    unittest.main()
