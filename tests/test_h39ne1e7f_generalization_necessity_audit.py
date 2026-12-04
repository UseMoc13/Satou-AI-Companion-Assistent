"""H39-NE1E.7F: new synthetic data, no real user or network/storage access."""
import io
import json
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

from scripts.evaluate_memory_generalization_h39ne1e7f import (
    GENERALIZATION_CASES, audit_outcomes, main, propose_python_only,
)
from scripts.evaluate_memory_challenge_h39ne1e7c import CHALLENGES
from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
    python_source_claim,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    ShadowVerdict, _eligible,
)
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision


class FakeLocalClassifier:
    """Can model perfect syntax agreement or imperfect semantic vetoes."""
    base_url = "http://127.0.0.1:11434"

    def __init__(self, *, url=None, decline_texts=(), all_decline=False,
                 malformed=False):
        if url is not None:
            self.base_url = url
        self.calls = []
        self.decline_texts = frozenset(decline_texts)
        self.all_decline = all_decline
        self.malformed = malformed

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        source = messages[-1]["content"]
        if self.malformed:
            return '{"kind":"project","subject":"forged"}'
        if self.all_decline or source in self.decline_texts:
            return '{"kind":"none"}'
        return json.dumps({"kind": python_source_claim(source)[0]})


def subset(group):
    return [case for case in GENERALIZATION_CASES if case.group == group]


def run_cases(cases):
    return [propose_python_only(case.utterance) for case in cases]


class GeneralizationNecessityTests(unittest.TestCase):
    def test_exactly_66_distinct_synthetic_cases(self):
        self.assertEqual(len(GENERALIZATION_CASES), 66)
        self.assertEqual(len({case.ident for case in GENERALIZATION_CASES}), 66)
        self.assertEqual(len({case.utterance for case in GENERALIZATION_CASES}), 66)

    def test_five_groups_and_category_distribution(self):
        expected = {
            "covered_pos": 18, "novel_pos": 12,
            "eligible_trap_neg": 12, "gate_hold_neg": 12,
            "preflight_neg": 12,
        }
        self.assertEqual(
            {group: len(subset(group)) for group in expected}, expected)
        self.assertEqual(
            sum(c.expected_kind != "none" for c in GENERALIZATION_CASES), 30)
        self.assertEqual(
            sum(c.expected_kind == "none" for c in GENERALIZATION_CASES), 36)

    def test_no_old_7c_examples_repeated(self):
        older = {case.utterance for case in CHALLENGES}
        self.assertTrue(all(c.utterance not in older for c in GENERALIZATION_CASES))

    def test_no_old_7c_example_ids_reused(self):
        older = {case.ident for case in CHALLENGES}
        self.assertTrue(all(c.ident not in older for c in GENERALIZATION_CASES))

    def test_positive_labels_are_literal_in_synthetic_source(self):
        for case in GENERALIZATION_CASES:
            if case.expected_kind == "none":
                self.assertEqual(case.expected_subject, "")
            else:
                with self.subTest(case=case.ident):
                    self.assertIn(case.expected_subject.casefold(),
                                  case.utterance.casefold())

    def test_covered_positives_are_exact_python_source_claims(self):
        for case in subset("covered_pos"):
            with self.subTest(case=case.ident):
                self.assertEqual(python_source_claim(case.utterance),
                                 (case.expected_kind, case.expected_subject))

    def test_novel_positive_templates_expose_generalization_gap(self):
        cases = subset("novel_pos")
        self.assertEqual(len(cases), 12)
        correct = sum(
            python_source_claim(c.utterance) ==
            (c.expected_kind, c.expected_subject) for c in cases)
        self.assertEqual(correct, 0, "novel group should challenge old grammar")
        self.assertEqual(python_source_claim(cases[7].utterance),
                         ("preference", "sekali komik sejarah"))

    def test_all_trap_negatives_are_eligible_and_proposed_by_python(self):
        for case in subset("eligible_trap_neg"):
            with self.subTest(case=case.ident):
                self.assertTrue(_eligible(case.utterance))
                self.assertEqual(review_decision(case.utterance).reason, "eligible")
                self.assertTrue(propose_python_only(case.utterance).proposed)

    def test_all_gate_hold_cases_are_held_without_model(self):
        for case in subset("gate_hold_neg"):
            with self.subTest(case=case.ident):
                self.assertEqual(review_decision(case.utterance).reason,
                                 "semantic_review_required")
                self.assertEqual(propose_python_only(case.utterance).reason,
                                 "semantic_review_required")

    def test_all_preflight_cases_denied(self):
        for case in subset("preflight_neg"):
            with self.subTest(case=case.ident):
                self.assertEqual(review_decision(case.utterance).reason,
                                 "unsafe_or_unqualified_input")

    def test_python_only_report_exposes_errors_not_painted_green(self):
        cases = GENERALIZATION_CASES
        report = audit_outcomes(cases, run_cases(cases))
        score = report["python"]
        self.assertEqual(score["expected_positive"], 30)
        self.assertEqual(score["expected_negative"], 36)
        self.assertEqual(score["strict_correct"], 18)
        self.assertEqual(score["missed_positive"], 12)
        self.assertEqual(score["false_positive"], 12)
        self.assertEqual(score["correct_negative"], 24)
        self.assertEqual(score["preflight_blocked"], 12)
        self.assertEqual(score["semantic_review_required"], 12)
        self.assertEqual(score["category_correct_subject_wrong"], 1)

    def test_python_only_has_zero_model_calls_by_contract(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("PYTHON-ONLY model_calls=0", output)
        self.assertIn("false_positive=12", output)
        self.assertIn("strict_correct=18", output)
        self.assertIn("NO MODEL CALLED", output)

    def test_offline_diagnostics_never_print_raw_sentence(self):
        lines = []
        main(["--diagnostics"], emit=lines.append,
             provider_factory=lambda _: 1 / 0)
        report = "\n".join(lines)
        self.assertIn("Case t01: python=untrusted_proposal", report)
        self.assertNotIn("bercanda kok.", report)
        self.assertNotIn("Aku sedang membuat proyek", report)

    def test_offline_group_and_case_filters(self):
        lines = []
        self.assertEqual(main(["--group", "covered_pos"], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("total=18", "\n".join(lines))
        lines = []
        self.assertEqual(main(["--case", "n08"], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("total=1", "\n".join(lines))

    def test_invalid_case_or_group_does_not_accept_private_text(self):
        for args in (["--case", "private conversation"],
                     ["--group", "private conversation"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    main(args, provider_factory=lambda _: 1 / 0)
            self.assertEqual(caught.exception.code, 2)

    def test_offline_no_sqlite_http_or_provider(self):
        with patch("sqlite3.connect", side_effect=AssertionError("DB")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            self.assertEqual(main([], emit=lambda _: None,
                                  provider_factory=lambda _: 1 / 0), 0)

    def test_perfect_syntax_mimic_has_same_12_false_positives(self):
        fake = FakeLocalClassifier()
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("V3-HYBRID metrics:", output)
        self.assertIn("false_positives_vetoed_by_hybrid=0", output)
        self.assertIn("correct_positives_lost_to_hybrid=0", output)
        self.assertIn("false_positive=12", output)
        self.assertEqual(len(fake.calls), 31)

    def test_mock_semantic_veto_reduces_false_positives_but_no_new_recall(self):
        fake = FakeLocalClassifier(decline_texts=[
            c.utterance for c in subset("eligible_trap_neg")])
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("false_positives_vetoed_by_hybrid=12", output)
        self.assertIn("correct_positives_lost_to_hybrid=0", output)
        self.assertIn("strict_correct=18", output)
        self.assertEqual(len(fake.calls), 31)

    def test_reject_everything_removes_false_positives_but_loses_recall(self):
        fake = FakeLocalClassifier(all_decline=True)
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("false_positives_vetoed_by_hybrid=12", output)
        self.assertIn("correct_positives_lost_to_hybrid=18", output)
        self.assertEqual(len(fake.calls), 31)

    def test_model_cannot_add_a_python_unknown_positive(self):
        fake = FakeLocalClassifier()
        lines = []
        main(["--live-local", "--group", "novel_pos", "--diagnostics"],
             emit=lines.append, provider_factory=lambda _: fake)
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("strict_correct=0", "\n".join(lines))

    def test_all_24_held_or_preflight_negatives_skip_model(self):
        fake = FakeLocalClassifier()
        lines = []
        main(["--live-local", "--group", "gate_hold_neg"],
             emit=lines.append, provider_factory=lambda _: fake)
        main(["--live-local", "--group", "preflight_neg"],
             emit=lines.append, provider_factory=lambda _: fake)
        self.assertEqual(fake.calls, [])

    def test_local_only_provider_url_rejected(self):
        fake = FakeLocalClassifier(url="https://api.groq.com")
        lines = []
        main(["--live-local", "--case", "p01"], emit=lines.append,
             provider_factory=lambda _: fake)
        self.assertEqual(fake.calls, [])
        self.assertIn("model_unavailable=0", "\n".join(lines))
        self.assertIn("strict_correct=0", "\n".join(lines))

    def test_model_cannot_supply_override_subject(self):
        fake = FakeLocalClassifier(malformed=True)
        lines = []
        main(["--live-local", "--case", "p01"], emit=lines.append,
             provider_factory=lambda _: fake)
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("strict_correct=0", "\n".join(lines))
        self.assertIn("invalid_or_unsupported=1", "\n".join(lines))

    def test_hybrid_may_not_forge_new_fact_in_metrics(self):
        case = subset("novel_pos")[0]
        py = propose_python_only(case.utterance)
        forged = ShadowVerdict("untrusted_proposal", "project", "Fenrir")
        with self.assertRaises(ValueError):
            audit_outcomes([case], [py], [forged])

    def test_hybrid_may_not_change_subject_in_metrics(self):
        case = subset("covered_pos")[0]
        py = propose_python_only(case.utterance)
        forged = ShadowVerdict("untrusted_proposal", py.kind, "untrusted")
        with self.assertRaises(ValueError):
            audit_outcomes([case], [py], [forged])

    def test_python_only_with_held_cases_reports_correct_negative_not_model(self):
        cases = subset("gate_hold_neg")
        report = audit_outcomes(cases, run_cases(cases))
        self.assertEqual(report["python"]["correct_negative"], 12)
        self.assertEqual(report["python"]["model_abstained"], 0)
        self.assertEqual(report["python"]["semantic_review_required"], 12)

    def test_live_fake_sends_only_fixed_utterance(self):
        case = subset("covered_pos")[0]
        fake = FakeLocalClassifier()
        lines = []
        main(["--live-local", "--case", case.ident],
             emit=lines.append, provider_factory=lambda _: fake)
        self.assertEqual(len(fake.calls), 1)
        model, messages, kwargs = fake.calls[0]
        self.assertEqual(model, "qwen3.5:4b-q4_K_M")
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[-1], {"role": "user", "content": case.utterance})
        self.assertEqual(kwargs["format_schema"]["required"], ["kind"])
        self.assertNotIn("tools", kwargs)

    def test_fake_live_never_reads_private_db_or_cloud(self):
        fake = FakeLocalClassifier()
        with patch("sqlite3.connect", side_effect=AssertionError("DB")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            lines = []
            self.assertEqual(main(["--live-local", "--group", "covered_pos"],
                                  emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 18)

    def test_live_diagnostics_do_not_print_source_or_subject(self):
        fake = FakeLocalClassifier()
        lines = []
        main(["--live-local", "--diagnostics"], emit=lines.append,
             provider_factory=lambda _: fake)
        out = "\n".join(lines)
        self.assertIn("Case p01: hybrid=untrusted_proposal", out)
        self.assertNotIn("Aku sedang membuat proyek", out)
        self.assertNotIn("Vireo.", out)
        self.assertNotIn("bercanda kok.", out)

    def test_eligible_trap_cases_are_not_suppressed_in_scoring(self):
        cases = subset("eligible_trap_neg")
        report = audit_outcomes(cases, run_cases(cases))
        self.assertEqual(report["python"]["false_positive"], 12)
        self.assertEqual(report["python"]["correct_negative"], 0)

    def test_hybrid_unavailable_does_not_masquerade_as_accuracy(self):
        class Broken(FakeLocalClassifier):
            def chat(self, *args, **kwargs):
                raise RuntimeError("secret key hidden")
        lines = []
        main(["--live-local", "--case", "p01", "--diagnostics"],
             emit=lines.append, provider_factory=lambda _: Broken())
        out = "\n".join(lines)
        self.assertIn("model_unavailable=1", out)
        self.assertNotIn("secret key hidden", out)

    def test_candidate_subject_still_redacted_from_repr(self):
        v = propose_python_only(subset("covered_pos")[0].utterance)
        self.assertNotIn("Vireo", repr(v))

    def test_score_refuses_count_mismatch(self):
        case = subset("covered_pos")[0]
        with self.assertRaises(ValueError):
            audit_outcomes([case], [], [ShadowVerdict("model_abstained")])


if __name__ == "__main__":
    unittest.main()
