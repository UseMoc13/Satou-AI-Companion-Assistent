"""H39-NE1E.7E: synthetic-only classifier subject and privacy regressions."""
import json
import unittest
from unittest.mock import patch

from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
    CLASS_ONLY_SCHEMA, propose_class_only_with_local_model,
    python_source_claim, validate_class_only_shadow,
)
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision
from scripts.evaluate_memory_challenge_h39ne1e7c import CHALLENGES, main


class FakeClassifier:
    def __init__(self, url="http://127.0.0.1:11434", kind=None):
        self.base_url = url
        self.kind = kind
        self.calls = []

    def chat(self, model, messages, **opts):
        self.calls.append((model, messages, opts))
        kind = self.kind or python_source_claim(messages[-1]["content"])[0]
        return json.dumps({"kind": kind})


class ClassifierPythonSubjectTests(unittest.TestCase):
    def test_25_positive_source_subjects_match_expected(self):
        positives = [c for c in CHALLENGES if c.expected_kind != "none"]
        self.assertEqual(len(positives), 25)
        for c in positives:
            with self.subTest(case=c.ident):
                self.assertEqual(python_source_claim(c.utterance),
                                 (c.expected_kind, c.expected_subject))

    def test_35_negative_cases_abstain(self):
        negatives = [c for c in CHALLENGES if c.expected_kind == "none"]
        self.assertEqual(len(negatives), 35)
        for c in negatives:
            with self.subTest(case=c.ident):
                self.assertEqual(python_source_claim(c.utterance), ("none", ""))

    def test_11_complex_templates_covered(self):
        cases = [c for c in CHALLENGES if c.group == "complex_pos"]
        self.assertEqual(len(cases), 11)
        for c in cases:
            with self.subTest(case=c.ident):
                self.assertEqual(python_source_claim(c.utterance)[1],
                                 c.expected_subject)

    def test_multitoken_project_subjects(self):
        self.assertEqual(python_source_claim(
            "Aku sedang membuat proyek aplikasi Orion."),
            ("project", "aplikasi Orion"))
        self.assertEqual(python_source_claim(
            "Aku sedang mengerjakan proyek Atlas versi dua."),
            ("project", "Atlas versi dua"))
        self.assertEqual(python_source_claim(
            "Aku sedang membuat proyek yang namanya Vega."),
            ("project", "Vega"))

    def test_preferences_are_object_or_activity(self):
        self.assertEqual(python_source_claim(
            "Aku suka membaca komik."), ("preference", "komik"))
        self.assertEqual(python_source_claim(
            "Aku gemar menggambar karakter."),
            ("preference", "menggambar karakter"))
        self.assertEqual(python_source_claim(
            "Aku senang mengoleksi model robot."),
            ("preference", "model robot"))

    def test_activity_learning_and_training(self):
        self.assertEqual(python_source_claim(
            "Aku baru mulai belajar Rust."), ("activity", "Rust"))
        self.assertEqual(python_source_claim(
            "Saya sedang belajar bahasa Jepang."),
            ("activity", "bahasa Jepang"))
        self.assertEqual(python_source_claim(
            "Aku lagi latihan menggambar."), ("activity", "menggambar"))

    def test_unseen_name_uses_same_rule(self):
        self.assertEqual(python_source_claim(
            "Aku sedang membuat proyek Zircon."), ("project", "Zircon"))
        self.assertEqual(python_source_claim(
            "Saya lagi ngerjain proyek aplikasi AuroraLite."),
            ("project", "aplikasi AuroraLite"))

    def test_unseen_preference_objects_use_same_rule(self):
        self.assertEqual(python_source_claim(
            "Saya senang mengoleksi kartu pos."),
            ("preference", "kartu pos"))
        self.assertEqual(python_source_claim(
            "Aku suka membaca novel fantasi."),
            ("preference", "novel fantasi"))

    def test_unknown_grammar_abstains_without_guessing(self):
        for sentence in (
            "Aku punya proyek Zircon.",
            "Aku hobi baca komik.",
            "Aku sedang mencoba perangkat pintar.",
        ):
            self.assertEqual(python_source_claim(sentence), ("none", ""))

    def test_schema_allows_only_kind(self):
        self.assertEqual(CLASS_ONLY_SCHEMA["required"], ["kind"])
        self.assertEqual(set(CLASS_ONLY_SCHEMA["properties"]), {"kind"})
        self.assertFalse(CLASS_ONLY_SCHEMA["additionalProperties"])

    def test_accepted_result_is_untrusted_python_subject(self):
        fake = FakeClassifier(kind="project")
        v = propose_class_only_with_local_model(
            fake, "qwen3.5:4b", "Aku sedang membuat proyek aplikasi Orion.")
        self.assertEqual((v.reason, v.kind, v.subject),
                         ("untrusted_proposal", "project", "aplikasi Orion"))
        self.assertEqual(len(fake.calls), 1)

    def test_provider_sees_only_one_source_and_class_schema(self):
        fake = FakeClassifier(kind="project")
        propose_class_only_with_local_model(
            fake, "qwen3.5:4b", "Aku sedang membuat proyek Zircon.")
        _, messages, kwargs = fake.calls[0]
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[-1], {
            "role":"user", "content":"Aku sedang membuat proyek Zircon."})
        self.assertEqual(kwargs["format_schema"], CLASS_ONLY_SCHEMA)
        self.assertNotIn("tools", kwargs)

    def test_model_cannot_invent_subject(self):
        v = validate_class_only_shadow(
            "Aku sedang membuat proyek Zircon.",
            '{"kind":"project","subject":"Orion"}')
        self.assertEqual(v.reason, "invalid_schema")

    def test_model_wrong_category_is_not_approved(self):
        v = validate_class_only_shadow(
            "Aku sedang membuat proyek Zircon.", '{"kind":"activity"}')
        self.assertEqual(v.reason, "semantic_category_mismatch")
        self.assertFalse(v.proposed)

    def test_model_none_is_abstention(self):
        v = validate_class_only_shadow(
            "Aku sedang membuat proyek Zircon.", '{"kind":"none"}')
        self.assertEqual(v.reason, "model_abstained")

    def test_duplicate_keys_are_invalid_output(self):
        v = validate_class_only_shadow(
            "Aku sedang membuat proyek Zircon.",
            '{"kind":"project","kind":"activity"}')
        self.assertEqual(v.reason, "invalid_model_output")

    def test_extra_fields_and_wrong_types_rejected(self):
        for response in (
            '{"kind":false}',
            '{"kind":"personal_data"}',
            '{"kind":"project","evidence":"trust me"}',
            '{"kind":"project","subject":"Zircon"}',
        ):
            self.assertEqual(validate_class_only_shadow(
                "Aku sedang membuat proyek Zircon.", response).reason,
                "invalid_schema")

    def test_nonjson_and_wrong_response_types_rejected(self):
        for response in (
            "model says project", "not-json", None, False, [], 14,
        ):
            self.assertFalse(validate_class_only_shadow(
                "Aku sedang membuat proyek Zircon.", response).proposed)

    def test_all_17_ambiguous_negatives_prevent_model_call(self):
        fake = FakeClassifier()
        cases = [c for c in CHALLENGES if c.group == "ambiguous_neg"]
        self.assertEqual(len(cases), 17)
        for c in cases:
            self.assertEqual(propose_class_only_with_local_model(
                fake, "qwen3.5:4b", c.utterance).reason,
                "semantic_review_required")
        self.assertEqual(fake.calls, [])

    def test_all_18_preflight_negatives_prevent_model_call(self):
        fake = FakeClassifier()
        cases = [c for c in CHALLENGES if c.group == "preflight_neg"]
        self.assertEqual(len(cases), 18)
        for c in cases:
            self.assertEqual(propose_class_only_with_local_model(
                fake, "qwen3.5:4b", c.utterance).reason,
                "unsafe_or_unqualified_input")
        self.assertEqual(fake.calls, [])

    def test_unrecognized_eligible_syntax_saves_no_guess(self):
        text = "Aku punya proyek Zircon."
        self.assertEqual(review_decision(text).reason, "eligible")
        fake = FakeClassifier()
        self.assertEqual(propose_class_only_with_local_model(
            fake, "qwen3.5:4b", text).reason, "unsupported_python_template")
        self.assertEqual(fake.calls, [])

    def test_groq_url_never_called(self):
        fake = FakeClassifier(url="https://api.groq.com")
        self.assertEqual(propose_class_only_with_local_model(
            fake, "qwen3.5:4b", "Aku sedang membuat proyek Zircon.").reason,
            "local_provider_required")
        self.assertEqual(fake.calls, [])

    def test_invalid_model_name_blocked(self):
        fake = FakeClassifier()
        self.assertEqual(propose_class_only_with_local_model(
            fake, "qwen3.5; send files", "Aku sedang membuat proyek Zircon.").reason,
            "local_provider_required")
        self.assertEqual(fake.calls, [])

    def test_offline_cli_v3_coverage_is_not_accuracy(self):
        lines = []
        self.assertEqual(main(
            ["--policy", "classifier_v3", "--diagnostics"],
            emit=lines.append, provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("NO MODEL CALLED", output)
        self.assertIn("Python subject template coverage ONLY", output)
        self.assertIn("project=8", output)
        self.assertIn("preference=8", output)
        self.assertIn("activity=9", output)
        self.assertIn("semantic_review_required=17", output)
        self.assertNotIn("Aku sedang membuat", output)

    def test_fake_perfect_model_25_of_25_is_not_live_result(self):
        fake = FakeClassifier()
        lines = []
        self.assertEqual(main(
            ["--policy", "classifier_v3", "--live-local", "--diagnostics"],
            emit=lines.append, provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("strict_correct=25", output)
        self.assertIn("false_positive=0", output)
        self.assertIn("review_required_negative=17", output)
        self.assertEqual(len(fake.calls), 25)
        self.assertNotIn("Aku suka", output)

    def test_fake_wrong_category_counts_as_miss(self):
        fake = FakeClassifier(kind="project")
        lines = []
        self.assertEqual(main(
            ["--policy", "classifier_v3", "--live-local",
             "--case", "activity-japanese", "--diagnostics"],
            emit=lines.append, provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("strict_correct=0", output)
        self.assertIn("missed_positive=1", output)
        self.assertIn("semantic_category_mismatch", output)

    def test_fake_model_abstaining_complex_does_not_pass(self):
        fake = FakeClassifier(kind="none")
        lines = []
        self.assertEqual(main(
            ["--policy", "classifier_v3", "--live-local",
             "--group", "complex_pos"], emit=lines.append,
            provider_factory=lambda _: fake), 0)
        self.assertIn("missed_positive=11", "\n".join(lines))
        self.assertEqual(len(fake.calls), 11)

    def test_ambiguous_v3_cli_has_zero_model_calls(self):
        fake = FakeClassifier()
        lines = []
        self.assertEqual(main(
            ["--policy", "classifier_v3", "--live-local",
             "--group", "ambiguous_neg"], emit=lines.append,
            provider_factory=lambda _: fake), 0)
        self.assertEqual(fake.calls, [])
        self.assertIn("review_required_negative=17", "\n".join(lines))

    def test_old_default_v2_benchmark_unchanged(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("eligible=42 blocked=18", "\n".join(lines))
        self.assertNotIn("Python subject template coverage", "\n".join(lines))

    def test_shadow_path_never_touches_db_or_external_http(self):
        fake = FakeClassifier()
        with patch("sqlite3.connect", side_effect=AssertionError("DB")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("HTTP")):
            lines = []
            self.assertEqual(main(
                ["--policy","classifier_v3","--live-local",
                 "--case","project-application"],
                emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 1)

    def test_proposal_repr_hides_private_candidate(self):
        v = validate_class_only_shadow(
            "Aku sedang membuat proyek Zircon.", '{"kind":"project"}')
        self.assertTrue(v.proposed)
        self.assertNotIn("Zircon", repr(v))

    def test_provider_exception_redacted(self):
        class Failing(FakeClassifier):
            def chat(self, *args, **kwargs):
                raise RuntimeError("Secret API key")
        verdict = propose_class_only_with_local_model(
            Failing(), "qwen3.5:4b", "Aku sedang membuat proyek Zircon.")
        self.assertEqual(verdict.reason, "model_unavailable")
        self.assertNotIn("Secret", repr(verdict))


if __name__ == "__main__":
    unittest.main()
