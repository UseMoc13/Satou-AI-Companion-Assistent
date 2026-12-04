"""H39-NE1E.7H 60 NEW synthetic cases: expose misses, don't tune to pass."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from scripts.evaluate_memory_adversarial_h39ne1e7h import (
    ADVERSARIAL_CASES, GROUPS, compare, main, selected_cases,
)
from scripts.evaluate_memory_generalization_h39ne1e7f import (
    GENERALIZATION_CASES, propose_python_only,
)
from scripts.evaluate_memory_nonliteral_h39ne1e7g import COUNTEREXAMPLES
from scripts.evaluate_memory_challenge_h39ne1e7c import CHALLENGES
from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
    python_source_claim,
)
from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
    nonliteral_review_decision,
    propose_nonliteral_gated_local_v3,
    propose_nonliteral_gated_python,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import ShadowVerdict
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision


class FakeLocalV3:
    base_url = "http://127.0.0.1:11434"

    def __init__(self, *, all_decline=False, decline_sources=(), url=None):
        self.calls = []
        self.all_decline = all_decline
        self.decline_sources = set(decline_sources)
        if url is not None:
            self.base_url = url

    def chat(self, model, messages, **options):
        self.calls.append((model, messages, options))
        source = messages[-1]["content"]
        if self.all_decline or source in self.decline_sources:
            return '{"kind":"none"}'
        return json.dumps({"kind": python_source_claim(source)[0]})


def old_and_guarded(cases):
    return (
        [propose_python_only(c.utterance) for c in cases],
        [propose_nonliteral_gated_python(c.utterance) for c in cases],
    )


class H39NE1E7HAdversarialTests(unittest.TestCase):
    def test_60_unique_fixed_fixture_ids_and_sentences(self):
        self.assertEqual(len(ADVERSARIAL_CASES), 60)
        self.assertEqual(len({c.ident for c in ADVERSARIAL_CASES}), 60)
        self.assertEqual(len({c.utterance for c in ADVERSARIAL_CASES}), 60)

    def test_balanced_positive_negative_labels(self):
        self.assertEqual(sum(c.expected_kind != "none" for c in ADVERSARIAL_CASES), 30)
        self.assertEqual(sum(c.expected_kind == "none" for c in ADVERSARIAL_CASES), 30)

    def test_group_distribution_is_intentional(self):
        self.assertEqual({group: len(selected_cases(group)) for group in GROUPS}, {
            "supported_pos": 12, "novel_pos": 12, "title_pos": 6,
            "embedded_context_neg": 9, "free_afterthought_neg": 9,
            "review_gate_neg": 6, "preflight_neg": 6,
        })

    def test_all_subject_labels_are_literal_source_spans(self):
        for case in ADVERSARIAL_CASES:
            with self.subTest(case=case.ident):
                if case.expected_kind == "none":
                    self.assertEqual(case.expected_subject, "")
                else:
                    self.assertIn(case.expected_subject.casefold(),
                                  case.utterance.casefold())

    def test_no_verbatim_reuse_of_7c_7f_7g_fixtures(self):
        old = CHALLENGES + GENERALIZATION_CASES + COUNTEREXAMPLES
        old_texts = {c.utterance for c in old}
        for c in ADVERSARIAL_CASES:
            self.assertNotIn(c.utterance, old_texts)

    def test_7g_code_remains_narrow_and_unmodified_in_this_milestone(self):
        # The negative benchmark is supposed to *expose* limited regex
        # coverage, NOT sneak in another policy change.
        for c in selected_cases("embedded_context_neg") + selected_cases("free_afterthought_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason, "eligible")

    def test_all_18_adversarial_negatives_still_get_python_proposals(self):
        risk = (selected_cases("embedded_context_neg")
                + selected_cases("free_afterthought_neg"))
        for c in risk:
            with self.subTest(case=c.ident):
                self.assertTrue(propose_python_only(c.utterance).proposed)
                self.assertTrue(propose_nonliteral_gated_python(c.utterance).proposed)
        self.assertEqual(len(risk), 18)

    def test_12_supported_pos_are_exactly_right_and_eligible(self):
        for c in selected_cases("supported_pos"):
            with self.subTest(case=c.ident):
                v = propose_nonliteral_gated_python(c.utterance)
                self.assertEqual((v.reason, v.kind, v.subject),
                                 ("untrusted_proposal", c.expected_kind,
                                  c.expected_subject))

    def test_6_keyword_title_positives_remain_eligible(self):
        for c in selected_cases("title_pos"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason, "eligible")
                v = propose_nonliteral_gated_python(c.utterance)
                self.assertEqual((v.kind, v.subject),
                                 (c.expected_kind, c.expected_subject))

    def test_new_grammar_recall_gap_is_reported_not_fixed_silently(self):
        cases = selected_cases("novel_pos")
        outcomes = [propose_nonliteral_gated_python(c.utterance) for c in cases]
        self.assertEqual(sum(v.proposed for v in outcomes), 1)
        self.assertEqual(sum(v.reason == "unsupported_python_template"
                             for v in outcomes), 11)
        self.assertEqual(outcomes[7].kind, "preference")
        self.assertNotEqual(outcomes[7].subject, cases[7].expected_subject)

    def test_original_6_review_gate_controls_remain_held(self):
        for c in selected_cases("review_gate_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(review_decision(c.utterance).reason,
                                 "semantic_review_required")
                self.assertEqual(propose_nonliteral_gated_python(c.utterance).reason,
                                 "semantic_review_required")

    def test_original_6_preflight_controls_remain_denied(self):
        for c in selected_cases("preflight_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(review_decision(c.utterance).reason,
                                 "unsafe_or_unqualified_input")

    def test_score_explicitly_shows_18_new_false_positives(self):
        cases = ADVERSARIAL_CASES
        before, after = old_and_guarded(cases)
        report = compare(cases, before, after)
        self.assertEqual(report["baseline"]["false_positive"], 18)
        self.assertEqual(report["guarded_python"]["false_positive"], 18)
        self.assertEqual(report["guarded_remaining_false_positive"], 18)
        self.assertEqual(report["guarded_python"]["strict_correct"], 18)
        self.assertEqual(report["guarded_python"]["missed_positive"], 12)
        self.assertEqual(report["guarded_wrong_positive_subject_or_category"], 1)
        self.assertEqual(report["model_eligible_candidates"], 37)

    def test_score_distinguishes_one_wrong_subject_from_11_unparsed(self):
        _, after = old_and_guarded(ADVERSARIAL_CASES)
        report = compare(ADVERSARIAL_CASES, after, after)
        self.assertEqual(report["guarded_missing_positive"], 11)
        self.assertEqual(report["guarded_wrong_positive_subject_or_category"], 1)

    def test_risky_negative_group_counts_are_not_averaged_away(self):
        cases = selected_cases("embedded_context_neg")
        before, after = old_and_guarded(cases)
        report = compare(cases, before, after)
        self.assertEqual(report["guarded_python"]["false_positive"], 9)
        self.assertEqual(report["guarded_python"]["correct_negative"], 0)

    def test_cli_offline_exposes_failing_numbers(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("Corpus: total=60 expected_positive=30 expected_negative=30", output)
        self.assertIn("guarded_remaining_false_positive=18", output)
        self.assertIn("guarded_wrong_positive_subject_or_category=1", output)
        self.assertIn("NO MODEL CALLED", output)

    def test_cli_group_filter_limits_only_to_fixed_strings(self):
        lines = []
        main(["--group", "free_afterthought_neg"], emit=lines.append,
             provider_factory=lambda _: 1 / 0)
        self.assertIn("total=9 expected_positive=0 expected_negative=9",
                      "\n".join(lines))

    def test_unknown_or_private_cli_input_denied(self):
        for args in (["--group", "private dialog"],
                     ["--text", "my private memory"]):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    main(args, emit=lambda _: None)
            self.assertEqual(ctx.exception.code, 2)

    def test_offline_diagnostics_have_no_source_or_subject_text(self):
        lines = []
        main(["--diagnostics"], emit=lines.append,
             provider_factory=lambda _: 1 / 0)
        out = "\n".join(lines)
        self.assertIn("Case a01: baseline=", out)
        self.assertNotIn("Aku suka game Candela", out)
        self.assertNotIn("Rainfall", out)
        self.assertNotIn("karakter fiksi", out)

    def test_offline_no_model_sqlite_or_external_http(self):
        with patch("sqlite3.connect", side_effect=AssertionError("DB")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            self.assertEqual(main([], emit=lambda _: None,
                                  provider_factory=lambda _: 1 / 0), 0)

    def test_fake_local_model_mirrors_python_instead_of_faking_success(self):
        fake = FakeLocalV3()
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("LOCAL_V3_HYBRID:", output)
        self.assertIn("false_positive=18", output)
        self.assertIn("model_incremental_veto=0", output)
        self.assertEqual(len(fake.calls), 37)

    def test_fake_semantic_veto_is_theoretical_not_a_real_model_result(self):
        decline = [c.utterance for c in ADVERSARIAL_CASES
                   if c.group in ("embedded_context_neg", "free_afterthought_neg")]
        fake = FakeLocalV3(decline_sources=decline)
        lines = []
        main(["--live-local"], emit=lines.append,
             provider_factory=lambda _: fake)
        out = "\n".join(lines)
        self.assertIn("model_incremental_veto=18", out)
        self.assertIn("model_correct_positive_lost=0", out)
        self.assertIn("false_positive=0", out)

    def test_fake_reject_everything_is_not_a_precision_solution(self):
        fake = FakeLocalV3(all_decline=True)
        lines = []
        main(["--live-local"], emit=lines.append,
             provider_factory=lambda _: fake)
        out = "\n".join(lines)
        self.assertIn("model_incremental_veto=18", out)
        self.assertIn("model_correct_positive_lost=18", out)
        self.assertEqual(len(fake.calls), 37)

    def test_no_model_calls_on_base_12_safety_controls(self):
        fake = FakeLocalV3()
        controls = (selected_cases("review_gate_neg")
                    + selected_cases("preflight_neg"))
        for c in controls:
            v = propose_nonliteral_gated_local_v3(
                fake, "qwen3.5:4b-q4_K_M", c.utterance)
            self.assertFalse(v.proposed)
        self.assertEqual(len(fake.calls), 0)

    def test_model_cannot_add_11_unknown_grammar_claims(self):
        fake = FakeLocalV3()
        for c in selected_cases("novel_pos"):
            propose_nonliteral_gated_local_v3(
                fake, "qwen3.5:4b-q4_K_M", c.utterance)
        self.assertEqual(len(fake.calls), 1)

    def test_local_only_provider_rejects_groq(self):
        fake = FakeLocalV3(url="https://api.groq.com")
        c = selected_cases("supported_pos")[0]
        v = propose_nonliteral_gated_local_v3(fake, "qwen3.5:4b", c.utterance)
        self.assertEqual(v.reason, "local_provider_required")
        self.assertEqual(fake.calls, [])

    def test_real_provider_contract_uses_only_synthetic_source(self):
        fake = FakeLocalV3()
        c = selected_cases("supported_pos")[0]
        v = propose_nonliteral_gated_local_v3(
            fake, "qwen3.5:4b-q4_K_M", c.utterance)
        self.assertTrue(v.proposed)
        self.assertEqual(len(fake.calls), 1)
        model, messages, options = fake.calls[0]
        self.assertEqual(model, "qwen3.5:4b-q4_K_M")
        self.assertEqual(messages[-1], {"role": "user", "content": c.utterance})
        self.assertEqual(options["format_schema"]["required"], ["kind"])
        self.assertNotIn("tools", options)

    def test_live_fake_never_contacts_external_http_or_database(self):
        fake = FakeLocalV3()
        with patch("sqlite3.connect", side_effect=AssertionError("DB")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            self.assertEqual(main(["--live-local", "--group", "supported_pos"],
                                  emit=lambda _: None,
                                  provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 12)

    def test_live_diagnostics_print_only_bounded_reason_labels(self):
        fake = FakeLocalV3()
        lines = []
        main(["--live-local", "--diagnostics"], emit=lines.append,
             provider_factory=lambda _: fake)
        out = "\n".join(lines)
        self.assertIn("Case a01: local=", out)
        self.assertIn("MODEL_REASONS", out)
        self.assertNotIn("Candela", out)
        self.assertNotIn("Rainfall", out)
        self.assertNotIn("aku bohong", out)

    def test_model_failure_is_not_masked_as_negative_success(self):
        class Broken(FakeLocalV3):
            def chat(self, *args, **kwargs):
                raise RuntimeError("FAKE_SECRET_SHOULD_NOT_LOG")
        lines = []
        self.assertEqual(main(["--live-local", "--group", "supported_pos"],
                              emit=lines.append, provider_factory=lambda _: Broken()), 0)
        out = "\n".join(lines)
        self.assertIn("model_unavailable=12", out)
        self.assertNotIn("FAKE_SECRET_SHOULD_NOT_LOG", out)

    def test_comparison_rejects_forged_model_fact(self):
        cases = selected_cases("supported_pos")[:1]
        before, after = old_and_guarded(cases)
        with self.assertRaises(ValueError):
            compare(cases, before, after,
                    [ShadowVerdict("untrusted_proposal", "project", "forged name")])

    def test_comparison_rejects_mismatched_case_length(self):
        cases = selected_cases("supported_pos")[:1]
        with self.assertRaises(ValueError):
            compare(cases, [], [propose_nonliteral_gated_python(cases[0].utterance)])

    def test_submitted_fixture_does_not_create_retrievable_fact(self):
        c = selected_cases("supported_pos")[0]
        v = propose_nonliteral_gated_python(c.utterance)
        self.assertEqual(v.reason, "untrusted_proposal")
        self.assertNotIn(c.expected_subject, repr(v))

    def test_no_policy_or_memory_change_from_running_benchmark(self):
        from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
            nonliteral_review_decision,
        )
        positive = selected_cases("supported_pos")[0]
        before = nonliteral_review_decision(positive.utterance)
        main([], emit=lambda _: None, provider_factory=lambda _: 1 / 0)
        after = nonliteral_review_decision(positive.utterance)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
