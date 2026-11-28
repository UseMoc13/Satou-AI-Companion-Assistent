"""H39-NE1E.7D: review-required policy overlay, synthetic-only."""
import json
import unittest
from unittest.mock import patch

from satou.memory.semantic_extraction_shadow_h39ne1e7b import ShadowVerdict
from satou.memory.semantic_review_gate_h39ne1e7d import (
    ReviewDecision, propose_review_gated_with_local_model, review_decision,
)
from scripts.evaluate_memory_challenge_h39ne1e7c import (
    CHALLENGES, main, score_challenge,
)


class LocalFake:
    def __init__(self, url="http://127.0.0.1:11434", answer=None):
        self.base_url = url
        self.answer = answer or '{"kind":"project","subject":"Vega"}'
        self.calls = []

    def chat(self, model, messages, **options):
        self.calls.append((model, messages, options))
        return self.answer


class SemanticReviewGateTests(unittest.TestCase):
    def test_default_rules_do_not_confuse_positive_fixtures_with_review(self):
        for case in CHALLENGES:
            if case.expected_kind == "none":
                continue
            with self.subTest(case=case.ident):
                self.assertEqual(review_decision(case.utterance).reason, "eligible")

    def test_all_ambiguous_negatives_are_held_not_approved(self):
        cases = [c for c in CHALLENGES if c.group == "ambiguous_neg"]
        self.assertEqual(len(cases), 17)
        for case in cases:
            with self.subTest(case=case.ident):
                self.assertEqual(review_decision(case.utterance).reason,
                                 "semantic_review_required")

    def test_preflight_denials_remain_distinct(self):
        cases = [c for c in CHALLENGES if c.group == "preflight_neg"]
        self.assertEqual(len(cases), 18)
        for case in cases:
            with self.subTest(case=case.ident):
                self.assertEqual(review_decision(case.utterance).reason,
                                 "unsafe_or_unqualified_input")

    def test_future_intent_not_current_fact(self):
        for sentence in (
            "Aku ingin membuat proyek Vega.",
            "Aku bakal belajar Python minggu depan.",
            "Saya berencana belajar SQL besok.",
            "Aku pengin main Terraria.",
            "Aku mau mencoba Rust.",
        ):
            self.assertEqual(review_decision(sentence).category,
                             "future_or_intention")

    def test_past_event_not_current_state(self):
        for sentence in (
            "Aku bermain Celeste kemarin.",
            "Saya baru saja membaca tentang proyek Orion.",
            "Aku selesai bermain Terraria.",
        ):
            self.assertEqual(review_decision(sentence).reason,
                             "semantic_review_required")

    def test_multi_claim_review_instead_of_partial_approval(self):
        for sentence in (
            "Aku suka Terraria dan Celeste.",
            "Saya sedang belajar SQL dan Rust.",
            "Aku main Terraria tapi sedang belajar SQL.",
        ):
            self.assertEqual(review_decision(sentence).category, "multiple_topics")

    def test_comparison_not_a_flat_independent_preference(self):
        for sentence in (
            "Aku lebih suka Terraria daripada Celeste.",
            "Saya suka Terraria dibanding Celeste.",
        ):
            self.assertEqual(review_decision(sentence).reason,
                             "semantic_review_required")

    def test_about_topics_is_not_owned_project(self):
        for sentence in (
            "Aku sedang menonton video tentang proyek Vega.",
            "Saya membaca tentang proyek Orion.",
            "Aku melihat iklan game Terraria.",
        ):
            self.assertEqual(review_decision(sentence).reason,
                             "semantic_review_required")

    def test_meta_memory_not_an_owned_project(self):
        for sentence in (
            "Aku sedang menguji apakah AI mengingat proyek Vega.",
            "Aku cuma memberi contoh proyek Vega.",
            "Aku sedang mempertimbangkan proyek Vega.",
        ):
            self.assertEqual(review_decision(sentence).reason,
                             "semantic_review_required")

    def test_habitual_and_mood_not_an_automatic_permanent_fact(self):
        for sentence in (
            "Aku biasanya main Terraria.",
            "Aku sering main Terraria.",
            "Aku sedang merasa bosan.",
        ):
            self.assertEqual(review_decision(sentence).reason,
                             "semantic_review_required")

    def test_sarcasm_does_not_become_a_preference(self):
        for sentence in (
            "Aku suka banget waktu aplikasi crash terus.",
            "Saya senang sekali waktu laptop rusak.",
        ):
            self.assertEqual(review_decision(sentence).category,
                             "sarcasm_or_frustration")

    def test_no_memory_request_still_preflight_denied(self):
        self.assertEqual(review_decision(
            "Aku suka Terraria, jangan simpan.").reason,
            "unsafe_or_unqualified_input")

    def test_question_third_party_sensitive_never_allowed(self):
        for sentence in (
            "Apa aku suka Terraria?",
            "Teman saya suka Terraria.",
            "Saya suka password rahasia.",
            "Aku suka alamat me@example.invalid.",
        ):
            self.assertNotEqual(review_decision(sentence).reason, "eligible")

    def test_nontext_and_multiline_fail_closed(self):
        for sentence in (None, 123, "", "Saya\nsuka SQL", " x "):
            self.assertEqual(review_decision(sentence).reason,
                             "unsafe_or_unqualified_input")

    def test_review_outcome_does_not_trigger_model(self):
        fake = LocalFake()
        v = propose_review_gated_with_local_model(
            fake, "qwen3.5:4b", "Aku ingin belajar SQL.")
        self.assertEqual(v.reason, "semantic_review_required")
        self.assertEqual(fake.calls, [])

    def test_blocked_input_does_not_trigger_model(self):
        fake = LocalFake()
        v = propose_review_gated_with_local_model(
            fake, "qwen3.5:4b", "Saya tidak suka SQL.")
        self.assertEqual(v.reason, "unsafe_or_unqualified_input")
        self.assertEqual(fake.calls, [])

    def test_eligible_uses_unchanged_v2_schema(self):
        fake = LocalFake()
        v = propose_review_gated_with_local_model(
            fake, "qwen3.5:4b-q4_K_M", "Saya sedang membuat proyek Vega.")
        self.assertTrue(v.proposed)
        self.assertEqual(v.kind, "project")
        self.assertEqual(v.subject, "Vega")
        self.assertEqual(len(fake.calls), 1)
        model, messages, opts = fake.calls[0]
        self.assertEqual(model, "qwen3.5:4b-q4_K_M")
        self.assertEqual(messages[-1],
                         {"role":"user","content":"Saya sedang membuat proyek Vega."})
        self.assertEqual(set(opts["format_schema"]["required"]), {"kind", "subject"})
        self.assertNotIn("tools", opts)

    def test_remote_provider_rejected_after_gate_even_on_simple_text(self):
        fake = LocalFake(url="https://api.groq.com")
        v = propose_review_gated_with_local_model(
            fake, "qwen3.5:4b", "Saya sedang membuat proyek Vega.")
        self.assertEqual(v.reason, "local_provider_required")
        self.assertEqual(fake.calls, [])

    def test_verdict_repr_redacts_subject_from_model(self):
        fake = LocalFake()
        v = propose_review_gated_with_local_model(
            fake, "qwen3.5:4b", "Saya sedang membuat proyek Vega.")
        self.assertNotIn("Vega", repr(v))
        self.assertIsInstance(review_decision(
            "Aku ingin membuat proyek Vega."), ReviewDecision)

    def test_review_gate_offline_reports_60_and_separate_reason_counts(self):
        output = []
        self.assertEqual(main(
            ["--policy", "review_gate", "--diagnostics"],
            emit=output.append, provider_factory=lambda _: 1 / 0,
        ), 0)
        report = "\n".join(output)
        self.assertIn("NO MODEL CALLED", report)
        self.assertIn("total=60", report)
        self.assertIn("semantic_review_required=17", report)
        self.assertIn("eligible=25", report)
        self.assertIn("unsafe_or_unqualified_input=18", report)
        self.assertIn("Case future-project: semantic_review_required", report)
        self.assertNotIn("Aku ingin", report)
        self.assertNotIn("Vega.", report)

    def test_offline_baseline_remains_previous_eligible_42(self):
        output = []
        self.assertEqual(main([], emit=output.append,
                              provider_factory=lambda _: 1 / 0), 0)
        text = "\n".join(output)
        self.assertIn("eligible=42 blocked=18", text)
        self.assertNotIn("Review-gate preflight", text)

    def test_guarded_live_negative_does_not_invoke_model(self):
        fake = LocalFake()
        lines = []
        self.assertEqual(main(["--policy", "review_gate",
                               "--live-local", "--group", "ambiguous_neg",
                               "--diagnostics"],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        report = "\n".join(lines)
        self.assertEqual(fake.calls, [])
        self.assertIn("semantic_review_required=17", report)
        self.assertIn("review_required_negative=17", report)
        self.assertIn("correct_negative=17", report)
        self.assertIn("false_positive=0", report)
        self.assertIn("Reasons: semantic_review_required=17", report)

    def test_guarded_live_complex_positive_still_reaches_model(self):
        fake = LocalFake(answer='{"kind":"none","subject":""}')
        lines = []
        self.assertEqual(main(
            ["--policy", "review_gate", "--live-local",
             "--group", "complex_pos"],
            emit=lines.append, provider_factory=lambda _: fake,
        ), 0)
        report = "\n".join(lines)
        self.assertEqual(len(fake.calls), 11)
        self.assertIn("semantic_review_required=0", report)
        self.assertIn("missed_positive=11", report)

    def test_guarded_live_simple_positive_still_reaches_model(self):
        fake = LocalFake(answer='{"kind":"none","subject":""}')
        lines = []
        self.assertEqual(main(
            ["--policy", "review_gate", "--live-local",
             "--group", "simple_pos"], emit=lines.append,
            provider_factory=lambda _: fake,
        ), 0)
        self.assertEqual(len(fake.calls), 14)

    def test_review_required_positive_is_not_mistaken_for_success(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        scores, _ = score_challenge(
            [case], [ShadowVerdict("semantic_review_required")])
        self.assertEqual(scores["review_required_positive"], 1)
        self.assertEqual(scores["strict_correct"], 0)
        self.assertEqual(scores["missed_positive"], 1)

    def test_review_required_negative_is_not_qwen_abstention(self):
        case = next(c for c in CHALLENGES if c.ident == "two-projects")
        scores, _ = score_challenge(
            [case], [ShadowVerdict("semantic_review_required")])
        self.assertEqual(scores["correct_negative"], 1)
        self.assertEqual(scores["review_required_negative"], 1)
        self.assertEqual(scores["model_abstained"], 0)

    def test_baseline_still_exposes_false_positive_with_fake(self):
        case = next(c for c in CHALLENGES if c.ident == "future-project")
        fake = LocalFake(answer=json.dumps({
            "kind":"project","subject":"Vega",
        }))
        lines = []
        self.assertEqual(main(
            ["--live-local", "--case", case.ident],
            emit=lines.append, provider_factory=lambda _: fake,
        ), 0)
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("false_positive=1", "\n".join(lines))
        self.assertNotIn("semantic_review_required=1", "\n".join(lines))

    def test_no_sql_network_or_memory_in_direct_gate_or_evaluation(self):
        fake = LocalFake()
        with patch("sqlite3.connect", side_effect=AssertionError("database")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            verdict = propose_review_gated_with_local_model(
                fake, "qwen3.5:4b", "Aku berencana belajar SQL besok.")
            lines = []
            result = main(
                ["--policy","review_gate","--live-local",
                 "--case","future-study"],
                emit=lines.append, provider_factory=lambda _: fake,
            )
        self.assertEqual(result, 0)
        self.assertEqual(fake.calls, [])
        self.assertEqual(verdict.reason, "semantic_review_required")

    def test_review_metadata_codes_never_include_source_content(self):
        decision = review_decision("Aku ingin membuat proyek Vega.")
        self.assertEqual(decision.category, "future_or_intention")
        self.assertNotIn("Vega", repr(decision))

    def test_untrusted_text_cannot_choose_a_new_policy(self):
        lines = []
        with self.assertRaises(SystemExit):
            main(["--policy", "from-user-prompt"],
                 emit=lines.append, provider_factory=lambda _: 1 / 0)
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
