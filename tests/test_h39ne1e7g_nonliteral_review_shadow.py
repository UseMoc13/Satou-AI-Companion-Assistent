"""H39-NE1E.7G: frozen 7F regression + 24 new synthetic context tests."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from scripts.evaluate_memory_nonliteral_h39ne1e7g import (
    COUNTEREXAMPLES, evaluate, main,
)
from scripts.evaluate_memory_generalization_h39ne1e7f import (
    GENERALIZATION_CASES, propose_python_only,
)
from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
    nonliteral_review_decision, propose_nonliteral_gated_local_v3,
    propose_nonliteral_gated_python,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    ShadowVerdict,
)
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision


class FakeQwen:
    base_url = "http://127.0.0.1:11434"

    def __init__(self, *, decline=False, url=None):
        self.decline = decline
        self.calls = []
        if url is not None:
            self.base_url = url

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        if self.decline:
            return '{"kind":"none"}'
        from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
            python_source_claim,
        )
        return json.dumps({"kind": python_source_claim(
            messages[-1]["content"])[0]})


def group(name):
    return [c for c in GENERALIZATION_CASES + COUNTEREXAMPLES
            if c.group == name]


class NonliteralReviewTests(unittest.TestCase):
    def test_24_new_distinct_fixtures(self):
        self.assertEqual(len(COUNTEREXAMPLES), 24)
        self.assertEqual(len({c.ident for c in COUNTEREXAMPLES}), 24)
        self.assertEqual(len({c.utterance for c in COUNTEREXAMPLES}), 24)
        self.assertEqual(len(group("new_clean_pos")), 12)
        self.assertEqual(len(group("new_nonliteral_neg")), 12)

    def test_no_7f_duplicate_fixture_or_case_id(self):
        old_ids = {c.ident for c in GENERALIZATION_CASES}
        old_texts = {c.utterance for c in GENERALIZATION_CASES}
        for c in COUNTEREXAMPLES:
            self.assertNotIn(c.ident, old_ids)
            self.assertNotIn(c.utterance, old_texts)

    def test_7f_known_12_traps_now_review_without_model(self):
        for c in group("eligible_trap_neg"):
            with self.subTest(case=c.ident):
                before = propose_python_only(c.utterance)
                self.assertTrue(before.proposed)
                decision = nonliteral_review_decision(c.utterance)
                self.assertEqual(decision.category, "nonliteral_context")
                self.assertEqual(decision.reason, "semantic_review_required")
                self.assertFalse(propose_nonliteral_gated_python(c.utterance).proposed)

    def test_new_12_nonliteral_negatives_are_reviewed(self):
        for c in group("new_nonliteral_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(review_decision(c.utterance).reason, "eligible")
                self.assertTrue(propose_python_only(c.utterance).proposed)
                self.assertEqual(nonliteral_review_decision(c.utterance).category,
                                 "nonliteral_context")
                self.assertEqual(propose_nonliteral_gated_python(c.utterance).reason,
                                 "semantic_review_required")

    def test_7f_covered_18_stay_eligible(self):
        for c in group("covered_pos"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason, "eligible")
                v = propose_nonliteral_gated_python(c.utterance)
                self.assertEqual((v.kind, v.subject),
                                 (c.expected_kind, c.expected_subject))

    def test_new_12_clean_positives_not_blocked_by_title_words(self):
        for c in group("new_clean_pos"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason, "eligible")
                v = propose_nonliteral_gated_python(c.utterance)
                self.assertTrue(v.proposed)
                self.assertEqual((v.kind, v.subject),
                                 (c.expected_kind, c.expected_subject))

    def test_positive_subject_can_contain_roleplay_dream_or_simulation(self):
        for s in (
            "Aku suka musik Mimpi Pagi.",
            "Aku suka film Roleplay Chronicles.",
            "Aku sedang belajar teori simulasi.",
            "Aku suka komik Pura Pura Bahagia.",
            "Aku gemar menggambar karakter fiksi.",
        ):
            self.assertEqual(nonliteral_review_decision(s).reason, "eligible")

    def test_plain_preferences_without_qualifiers_remain_eligible(self):
        for s in (
            "Aku suka roleplay.",
            "Aku suka musik drama.",
            "Aku senang bermain simulasi.",
        ):
            self.assertEqual(nonliteral_review_decision(s).reason, "eligible")

    def test_7f_novel_12_still_not_automatically_added(self):
        for c in group("novel_pos"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason, "eligible")
                self.assertEqual(
                    propose_nonliteral_gated_python(c.utterance).reason,
                    propose_python_only(c.utterance).reason)

    def test_old_gate_hold_12_still_held(self):
        for c in group("gate_hold_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason,
                                 "semantic_review_required")
                self.assertNotEqual(nonliteral_review_decision(c.utterance).category,
                                    "nonliteral_context")

    def test_old_preflight_12_preserved(self):
        for c in group("preflight_neg"):
            with self.subTest(case=c.ident):
                self.assertEqual(nonliteral_review_decision(c.utterance).reason,
                                 "unsafe_or_unqualified_input")

    def test_original_privacy_and_optout_still_fail_closed(self):
        for s in (
            "Aku suka password rahasia.",
            "Aku suka game Orion, jangan diingat.",
            'Dia bilang "Aku suka game Orion".',
            "Aku tidak suka simulasi.",
        ):
            self.assertEqual(nonliteral_review_decision(s).reason,
                             "unsafe_or_unqualified_input")

    def test_unknown_grammar_cannot_be_approved_by_guard(self):
        self.assertEqual(
            propose_nonliteral_gated_python("Aku hobi main catur.").reason,
            "unsupported_python_template")

    def test_offline_regression7f_reports_no_false_positives_after_hold(self):
        lines = []
        self.assertEqual(main(["--corpus", "regression7f"],
                              emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("Corpus=regression7f total=66 positives=30 negatives=36", output)
        self.assertIn("false_positives_withheld_by_guard=12", output)
        self.assertIn("additional_review_holds_negative=12", output)
        self.assertIn("additional_review_holds_positive=0", output)
        self.assertIn("strict_positives_withheld_by_guard=0", output)
        self.assertIn("NO MODEL CALLED", output)

    def test_offline_counterexamples_preserve_all_12_clean_positive(self):
        lines = []
        self.assertEqual(main(["--corpus", "counterexamples"],
                              emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("Corpus=counterexamples total=24 positives=12 negatives=12", output)
        self.assertIn("false_positives_withheld_by_guard=12", output)
        self.assertIn("strict_correct=12", output)

    def test_all_offline_counts_are_not_llm_accuracy(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("Corpus=all total=90 positives=42 negatives=48", output)
        self.assertIn("false_positives_withheld_by_guard=24", output)
        self.assertIn("additional_review_holds_negative=24", output)
        self.assertIn("NO MODEL CALLED", output)

    def test_offline_never_constructs_provider(self):
        with patch("sqlite3.connect", side_effect=AssertionError("SQLITE")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            self.assertEqual(main([], emit=lambda _: None,
                                  provider_factory=lambda _: 1 / 0), 0)

    def test_no_user_free_text_cli_input(self):
        for args in (
            ["--corpus", "my conversation"],
            ["--case", "sensitive-personal-message"],
        ):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main(args, emit=lambda _: None)

    def test_diagnostics_never_show_synthetic_utterance(self):
        lines = []
        main(["--diagnostics"], emit=lines.append,
             provider_factory=lambda _: 1 / 0)
        output = "\n".join(lines)
        self.assertIn("Case t01:", output)
        self.assertIn("Case d12:", output)
        self.assertNotIn("Aku suka game", output)
        self.assertNotIn("becanda doang", output)
        self.assertNotIn("pura-pura", output)

    def test_model_is_not_called_for_12_original_traps(self):
        fake = FakeQwen()
        for c in group("eligible_trap_neg"):
            verdict = propose_nonliteral_gated_local_v3(
                fake, "qwen3.5:4b-q4_K_M", c.utterance)
            self.assertEqual(verdict.reason, "semantic_review_required")
        self.assertEqual(fake.calls, [])

    def test_model_is_not_called_for_new_12_traps(self):
        fake = FakeQwen()
        for c in group("new_nonliteral_neg"):
            verdict = propose_nonliteral_gated_local_v3(
                fake, "qwen3.5:4b-q4_K_M", c.utterance)
            self.assertEqual(verdict.reason, "semantic_review_required")
        self.assertEqual(fake.calls, [])

    def test_local_mock_positive_calls_unchanged_v3_schema(self):
        fake = FakeQwen()
        c = group("new_clean_pos")[0]
        v = propose_nonliteral_gated_local_v3(
            fake, "qwen3.5:4b-q4_K_M", c.utterance)
        self.assertTrue(v.proposed)
        self.assertEqual((v.kind, v.subject),
                         (c.expected_kind, c.expected_subject))
        self.assertEqual(len(fake.calls), 1)
        _, messages, kwargs = fake.calls[0]
        self.assertEqual(messages[-1], {"role": "user", "content": c.utterance})
        self.assertEqual(kwargs["format_schema"]["required"], ["kind"])
        self.assertNotIn("tools", kwargs)

    def test_remote_groq_provider_rejected(self):
        fake = FakeQwen(url="https://api.groq.com")
        c = group("new_clean_pos")[0]
        v = propose_nonliteral_gated_local_v3(fake, "qwen3.5:4b", c.utterance)
        self.assertEqual(v.reason, "local_provider_required")
        self.assertEqual(fake.calls, [])

    def test_live_mock_full_benchmark_keeps_all_30_correct(self):
        fake = FakeQwen()
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("V3_CONTEXT_REVIEW_LOCAL", output)
        self.assertIn("false_positive=0", output)
        self.assertIn("strict_correct=30", output)
        self.assertIn("hybrid_correct_positives_lost=0", output)
        self.assertEqual(len(fake.calls), 31)

    def test_fake_reject_all_reveals_recall_cost(self):
        fake = FakeQwen(decline=True)
        lines = []
        main(["--live-local"], emit=lines.append,
             provider_factory=lambda _: fake)
        output = "\n".join(lines)
        self.assertIn("hybrid_correct_positives_lost=30", output)
        self.assertEqual(len(fake.calls), 31)

    def test_fake_model_does_not_improve_unknown_grammar(self):
        fake = FakeQwen()
        lines = []
        main(["--live-local", "--corpus", "regression7f"],
             emit=lines.append, provider_factory=lambda _: fake)
        self.assertIn("missed_positive=12", "\n".join(lines))

    def test_evaluator_does_not_accept_model_created_fact(self):
        c = group("new_clean_pos")[0]
        baseline = [propose_python_only(c.utterance)]
        guarded = [propose_nonliteral_gated_python(c.utterance)]
        with self.assertRaises(ValueError):
            evaluate([c], baseline, guarded,
                     [ShadowVerdict("untrusted_proposal", "project", "fake")])

    def test_evaluator_mismatched_lengths_fail_closed(self):
        c = group("new_clean_pos")[0]
        with self.assertRaises(ValueError):
            evaluate([c], [], [propose_nonliteral_gated_python(c.utterance)])

    def test_no_sqlite_or_external_http_on_local_mock(self):
        fake = FakeQwen()
        with patch("sqlite3.connect", side_effect=AssertionError("SQLITE")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            self.assertEqual(main(["--live-local", "--corpus", "counterexamples"],
                                  emit=lambda _: None,
                                  provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 12)

    def test_live_model_failure_stays_untrusted_and_redacted(self):
        class Broken(FakeQwen):
            def chat(self, *args, **kwargs):
                raise RuntimeError("this is a fake secret key")
        fake = Broken()
        lines = []
        self.assertEqual(main(["--live-local", "--corpus", "counterexamples",
                               "--diagnostics"],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        out = "\n".join(lines)
        self.assertIn("model_unavailable=12", out)
        self.assertNotIn("fake secret key", out)

    def test_python_verdict_hides_subject_in_repr(self):
        v = propose_nonliteral_gated_python(
            "Aku sedang membuat proyek Roleplay Engine.")
        self.assertTrue(v.proposed)
        self.assertNotIn("Roleplay Engine", repr(v))

    def test_review_reason_metadata_does_not_contain_private_content(self):
        v = nonliteral_review_decision(
            "Aku sedang membuat proyek Kestrel, pura pura saja.")
        self.assertEqual(v.category, "nonliteral_context")
        self.assertNotIn("Kestrel", repr(v))

    def test_shipped_v3_model_classification_is_unchanged(self):
        from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
            CLASS_ONLY_SCHEMA,
        )
        self.assertEqual(set(CLASS_ONLY_SCHEMA["properties"]), {"kind"})


if __name__ == "__main__":
    unittest.main()
