"""H39-NE1E.7B.2 synthetic-only local source-binding QA."""
import json
import unittest
from unittest.mock import patch

from satou.memory.semantic_extraction_shadow_h39ne1e7b2 import (
    SOURCE_BOUND_SCHEMA, propose_source_bound_with_local_model,
    validate_source_bound_shadow,
)
from scripts.evaluate_memory_shadow_h39ne1e7b import (
    CASES, EXPECTED_SUBJECTS, main, subject_audit,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import ShadowVerdict


class FakeLocal:
    def __init__(self, base_url="http://127.0.0.1:11434", answer=None):
        self.base_url = base_url
        self.answer = answer if answer is not None else '{"kind":"project","subject":"Atlas"}'
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return self.answer


def example(kind="project", subject="Atlas", **extra):
    return json.dumps({"kind": kind, "subject": subject, **extra})


class SourceBoundTests(unittest.TestCase):
    sentence = "Saya sedang mengerjakan proyek Atlas."

    def test_trusted_source_is_not_asked_from_model(self):
        v = validate_source_bound_shadow(self.sentence, example())
        self.assertEqual((v.kind, v.subject, v.reason),
                         ("project", "Atlas", "untrusted_proposal"))

    def test_source_or_evidence_field_is_rejected(self):
        for field in ("evidence", "source", "confidence", "approved"):
            self.assertEqual(validate_source_bound_shadow(
                self.sentence, example(**{field: "forged"})).reason,
                "invalid_schema")

    def test_abstention_requires_empty_subject(self):
        self.assertEqual(validate_source_bound_shadow(
            self.sentence, example("none", "")).reason, "model_abstained")
        self.assertEqual(validate_source_bound_shadow(
            self.sentence, example("none", "Atlas")).reason, "invalid_schema")

    def test_duplicate_key_and_non_json_rejected(self):
        for raw in ('{"kind":"project","kind":"none","subject":"Atlas"}',
                    "", "[]", "{}", "not-json", "x" * 800):
            self.assertFalse(validate_source_bound_shadow(self.sentence, raw).proposed)

    def test_wrong_schema_rejected(self):
        for raw in ('{"kind":5,"subject":"Atlas"}',
                    '{"kind":"project","subject":true}',
                    '{"kind":"delete","subject":"Atlas"}',
                    '{"kind":"project"}'):
            self.assertEqual(validate_source_bound_shadow(
                self.sentence, raw).reason, "invalid_schema")

    def test_hallucinated_subject_and_prefix_collision_rejected(self):
        self.assertEqual(validate_source_bound_shadow(
            self.sentence, example(subject="Orion")).reason, "unsupported_subject")
        self.assertEqual(validate_source_bound_shadow(
            "Aku bikin proyek AtlasII.", example(subject="Atlas")).reason,
            "unsupported_subject")

    def test_unicode_and_casefold_whole_word_subject(self):
        self.assertTrue(validate_source_bound_shadow(
            "Aku suka bermain Pokémon.", example("preference", "Pokémon")).proposed)
        self.assertTrue(validate_source_bound_shadow(
            self.sentence, example(subject="ATLAS")).proposed)

    def test_wrong_category_remains_untrusted_not_validated(self):
        v = validate_source_bound_shadow(
            "Aku sedang belajar SQL.", example("project", "SQL"))
        self.assertTrue(v.proposed)
        self.assertEqual(v.reason, "untrusted_proposal")

    def test_subject_audit_counts_wrong_and_missing(self):
        chosen = [row for row in CASES if row[0] in (
            "project-clear", "study-clear")]
        rows = [("project", ShadowVerdict("untrusted_proposal", "project", "proyek")),
                ("activity", ShadowVerdict("model_abstained"))]
        self.assertEqual(subject_audit(chosen, rows), {
            "subject_correct": 0, "subject_wrong": 1, "subject_missing": 1,
            "strict_correct": 0})

    def test_strict_score_requires_both_category_and_subject(self):
        selected = [case for case in CASES if case[0] == "study-clear"]
        rows = [("activity", ShadowVerdict("untrusted_proposal",
                                           "project", "SQL"))]
        audit = subject_audit(selected, rows)
        self.assertEqual(audit["subject_correct"], 1)
        self.assertEqual(audit["strict_correct"], 0)

    def test_synthetic_positive_labels_are_complete(self):
        positives = {name for name, _, kind in CASES if kind != "none"}
        self.assertEqual(positives, set(EXPECTED_SUBJECTS))

    def test_negative_cases_never_call_model(self):
        for _, text, kind in CASES:
            if kind == "none":
                fake = FakeLocal()
                v = propose_source_bound_with_local_model(fake, "qwen3.5:4b", text)
                self.assertFalse(v.proposed)
                self.assertEqual(fake.calls, [])

    def test_privacy_and_no_memory_are_blocked(self):
        for text in ("Aku suka password rahasia.",
                     "Aku suka https://example.invalid/secret.",
                     "Aku suka Arknights, jangan simpan.",
                     "Dulu aku suka Arknights.",
                     "Mungkin aku suka Arknights."):
            self.assertEqual(validate_source_bound_shadow(
                text, example()).reason, "unsafe_or_unqualified_input")

    def test_provider_receives_only_current_source_not_memory(self):
        fake = FakeLocal()
        v = propose_source_bound_with_local_model(fake, "qwen3.5:4b", self.sentence)
        self.assertTrue(v.proposed)
        self.assertEqual(len(fake.calls), 1)
        model, messages, opts = fake.calls[0]
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1]["content"], self.sentence)
        self.assertEqual(opts["format_schema"], SOURCE_BOUND_SCHEMA)
        self.assertEqual(opts["sampling_options"]["temperature"], 0.0)
        self.assertNotIn("tools", opts)

    def test_remote_endpoint_rejected_before_chat(self):
        for url in ("https://api.groq.com", "http://example.com:11434",
                    "http://127.0.0.1.evil.com:11434",
                    "http://127.0.0.1:11434@evil.com"):
            fake = FakeLocal(url)
            self.assertEqual(propose_source_bound_with_local_model(
                fake, "qwen3.5:4b", self.sentence).reason,
                "local_provider_required")
            self.assertEqual(fake.calls, [])

    def test_unsafe_model_tag_rejected_before_chat(self):
        for model in ("", None, "../../.env", "qwen;curl"):
            fake = FakeLocal()
            self.assertEqual(propose_source_bound_with_local_model(
                fake, model, self.sentence).reason, "local_provider_required")
            self.assertEqual(fake.calls, [])

    def test_provider_exception_does_not_echo_credentials(self):
        class Bad(FakeLocal):
            def chat(self, *args, **kwargs):
                raise RuntimeError("private secret")
        result = propose_source_bound_with_local_model(Bad(), "qwen3.5:4b",
                                                        self.sentence)
        self.assertEqual(result.reason, "model_unavailable")
        self.assertNotIn("secret", repr(result))

    def test_default_protocol_still_v1_offline(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("V1 OFFLINE", "\n".join(lines))

    def test_v2_offline_uses_no_model(self):
        lines = []
        self.assertEqual(main(["--protocol", "v2"], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("V2 OFFLINE", output)
        self.assertIn("supported_proposals=6", output)
        self.assertIn("subject_correct=6", output)
        self.assertIn("abstained_correctly=10", output)

    def test_v2_live_fake_shows_only_aggregate_and_case_reason(self):
        fake = FakeLocal()
        lines = []
        self.assertEqual(main(
            ["--protocol", "v2", "--live-local", "--case", "project-clear",
             "--diagnostics"], emit=lines.append, provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("supported_proposals=1", output)
        self.assertIn("subject_correct=1", output)
        self.assertIn("Case project-clear: untrusted_proposal", output)
        self.assertNotIn("Atlas", output)

    def test_v2_live_fake_wrong_subject_audited(self):
        fake = FakeLocal(answer=example("project", "proyek"))
        lines = []
        self.assertEqual(main(
            ["--protocol", "v2", "--live-local", "--case", "project-clear"],
            emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertIn("subject_wrong=1", "\n".join(lines))

    def test_v2_live_abstain_remains_missed(self):
        fake = FakeLocal(answer=example("none", ""))
        lines = []
        self.assertEqual(main(
            ["--protocol", "v2", "--live-local", "--case", "project-clear"],
            emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertIn("missed_proposals=1", "\n".join(lines))

    def test_v1_does_not_accept_v2_json(self):
        fake = FakeLocal()
        lines = []
        self.assertEqual(main(
            ["--live-local", "--case", "project-clear"],
            emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertIn("invalid_or_blocked=1", "\n".join(lines))

    def test_validator_has_no_database_or_cloud_dependencies(self):
        with patch("sqlite3.connect", side_effect=AssertionError("DB touched")):
            result = validate_source_bound_shadow(self.sentence, example())
        self.assertTrue(result.proposed)
        import satou.memory.semantic_extraction_shadow_h39ne1e7b2 as module
        for name in ("Ollama", "Groq", "MemoryStore", "MemorySuggestions"):
            self.assertNotIn(name, module.__dict__)

    def test_verdict_repr_hides_subject(self):
        result = validate_source_bound_shadow(self.sentence, example())
        self.assertNotIn("Atlas", repr(result))


if __name__ == "__main__":
    unittest.main()
