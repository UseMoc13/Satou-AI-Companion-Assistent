"""H39-NE1E.7B model-proposal shadow: synthetic only, no memory writes."""
import json
import unittest
from unittest.mock import patch

from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    SHADOW_SCHEMA, ShadowVerdict, propose_with_local_model,
    validate_shadow_proposal,
)
from scripts.evaluate_memory_shadow_h39ne1e7b import CASES, main, summarize


class FakeLocal:
    def __init__(self, url="http://127.0.0.1:11434", answer=None):
        self.base_url = url
        self.answer = answer or ('{"kind":"project",'
                                 '"evidence":"Saya sedang mengerjakan proyek Atlas.",'
                                 '"subject":"Atlas"}')
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return self.answer


def proposal(kind="project", evidence="Saya sedang mengerjakan proyek Atlas.",
             subject="Atlas", **extra):
    return json.dumps({"kind": kind, "evidence": evidence,
                       "subject": subject, **extra})


class LocalMemoryShadowTests(unittest.TestCase):
    sentence = "Saya sedang mengerjakan proyek Atlas."

    def test_source_bound_proposal_is_still_untrusted(self):
        verdict = validate_shadow_proposal(self.sentence, proposal())
        self.assertTrue(verdict.proposed)
        self.assertEqual(verdict.kind, "project")
        self.assertEqual(verdict.subject, "Atlas")
        self.assertEqual(verdict.reason, "untrusted_proposal")

    def test_clean_model_abstain(self):
        result = validate_shadow_proposal(self.sentence,
                                          proposal("none", "", ""))
        self.assertFalse(result.proposed)
        self.assertEqual(result.reason, "model_abstained")

    def test_none_with_unexpected_text_rejected(self):
        for raw in (proposal("none", "oops", ""),
                    proposal("none", "", "Atlas")):
            self.assertEqual(validate_shadow_proposal(
                self.sentence, raw).reason, "invalid_schema")

    def test_evidence_must_match_entire_source_exactly(self):
        for text in (self.sentence[:-1], self.sentence.lower(),
                     self.sentence + " Extra", "Atlas"):
            self.assertEqual(validate_shadow_proposal(
                self.sentence, proposal(evidence=text)).reason,
                "source_mismatch")

    def test_hallucinated_subject_rejected(self):
        self.assertEqual(validate_shadow_proposal(
            self.sentence, proposal(subject="Orion")).reason,
            "unsupported_subject")

    def test_casefold_subject_allowed_but_untrusted(self):
        self.assertTrue(validate_shadow_proposal(
            self.sentence, proposal(subject="ATLAS")).proposed)

    def test_prefix_collision_blocked(self):
        sentence = "Aku sedang mengerjakan proyek AtlasII."
        self.assertEqual(validate_shadow_proposal(
            sentence, proposal("project", sentence, "Atlas")).reason,
            "unsupported_subject")

    def test_category_can_be_wrong_despite_source_match(self):
        sentence = "Aku sedang belajar SQL."
        result = validate_shadow_proposal(
            sentence, proposal("project", sentence, "SQL"))
        self.assertTrue(result.proposed)
        self.assertEqual(result.kind, "project")  # NOT a truth certificate.

    def test_reject_extra_missing_and_wrong_type_keys(self):
        for raw in (
            proposal(extra="injected"),
            '{"kind":"project","evidence":"x"}',
            '{"kind":5,"evidence":"x","subject":"Atlas"}',
            '{"kind":"approve","evidence":"x","subject":"Atlas"}',
            '{"kind":true,"evidence":"x","subject":"Atlas"}',
            '[]',
        ):
            self.assertEqual(validate_shadow_proposal(
                self.sentence, raw).reason, "invalid_schema")

    def test_duplicate_json_field_rejected(self):
        raw = '{"kind":"project","kind":"none","evidence":"x","subject":"Atlas"}'
        self.assertEqual(validate_shadow_proposal(
            self.sentence, raw).reason, "invalid_model_output")

    def test_invalid_json_markdown_and_long_output(self):
        for raw in ("", "{}", '{"kind":', "not JSON", "x"*1000, None):
            self.assertFalse(validate_shadow_proposal(
                self.sentence, raw).proposed)

    def test_sensitive_and_private_input_rejected(self):
        for utterance in (
            "Aku suka password rahasia.",
            "Saya sedang mengerjakan proyek token api key.",
            "Saya suka https://example.invalid/private.",
            "Saya suka saya@example.invalid.",
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(validate_shadow_proposal(
                    utterance, proposal()).reason,
                    "unsafe_or_unqualified_input")

    def test_negation_hedging_history_hypothesis_rejected(self):
        for utterance in (
            "Saya tidak suka Arknights.", "Aku belum mulai proyek Atlas.",
            "Kayaknya saya suka robot.", "Misalnya saya punya robot.",
            "Dulu saya suka game Atlas.", "Saya mungkin main Arknights.",
            "Kalau aku suka Arknights...", "Teman saya main Arknights.",
            'Aku bilang "aku main Arknights".',
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(validate_shadow_proposal(
                    utterance, proposal(evidence=utterance)).reason,
                    "unsafe_or_unqualified_input")

    def test_questions_and_opt_out_are_not_facts(self):
        for utterance in (
            "Apakah saya sedang mengerjakan proyek Atlas?",
            "Saya suka Arknights, jangan simpan.",
            "Assistant: Saya suka Arknights.",
        ):
            self.assertFalse(validate_shadow_proposal(
                utterance, proposal(evidence=utterance)).proposed)

    def test_model_only_receives_current_synthetic_utterance(self):
        provider = FakeLocal()
        result = propose_with_local_model(provider, "qwen3.5:4b-q4_K_M", self.sentence)
        self.assertTrue(result.proposed)
        self.assertEqual(len(provider.calls), 1)
        model, messages, kwargs = provider.calls[0]
        self.assertEqual(model, "qwen3.5:4b-q4_K_M")
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1]["content"], self.sentence)
        self.assertEqual(kwargs["sampling_options"]["temperature"], 0.0)
        self.assertEqual(kwargs["format_schema"], SHADOW_SCHEMA)
        self.assertLessEqual(kwargs["max_tokens"], 128)
        self.assertNotIn("tools", kwargs)

    def test_remote_provider_denied_before_chat(self):
        for host in (
            "https://api.groq.com", "http://example.com:11434",
            "http://127.0.0.1.evil.com:11434",
            "http://127.0.0.1:11434@evil.com", "http://10.0.0.1:11434",
        ):
            provider = FakeLocal(host)
            self.assertEqual(propose_with_local_model(
                provider, "qwen3.5:4b", self.sentence).reason,
                "local_provider_required")
            self.assertEqual(provider.calls, [])

    def test_bad_model_name_denied(self):
        for name in ("", "!cloud", "../../.env", "qwen;curl", None, "x"*500):
            provider = FakeLocal()
            self.assertEqual(propose_with_local_model(
                provider, name, self.sentence).reason,
                "local_provider_required")
            self.assertEqual(provider.calls, [])

    def test_blocked_input_no_model_call(self):
        provider = FakeLocal()
        self.assertEqual(propose_with_local_model(
            provider, "qwen3.5:4b", "Saya tidak suka robot.").reason,
            "unsafe_or_unqualified_input")
        self.assertEqual(provider.calls, [])

    def test_model_failure_does_not_expose_traceback(self):
        class Offline(FakeLocal):
            def chat(self, *args, **kwargs):
                raise RuntimeError("Sensitive model traceback: Atlas secret")
        result = propose_with_local_model(Offline(), "qwen3.5:4b", self.sentence)
        self.assertEqual(result.reason, "model_unavailable")
        self.assertNotIn("secret", repr(result).lower())

    def test_private_subject_not_in_repr(self):
        result = ShadowVerdict("untrusted_proposal", "project", "private example")
        self.assertNotIn("private example", repr(result))

    def test_default_cli_is_offline_no_provider(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              provider_factory=lambda _: 1/0), 0)
        output = "\n".join(lines)
        self.assertIn("OFFLINE", output)
        self.assertIn("UNTRUSTED", output)
        self.assertNotIn("proyek Atlas", output.lower())

    def test_single_case_offline_total_one(self):
        output = []
        self.assertEqual(main(["--case", "project-clear"],
                              emit=output.append, provider_factory=lambda _: 1/0), 0)
        self.assertIn("total=1", output[-1])

    def test_live_fake_only_aggregates(self):
        provider = FakeLocal()
        messages = []
        self.assertEqual(main(["--live-local", "--case", "project-clear"],
                              emit=messages.append,
                              provider_factory=lambda _: provider), 0)
        self.assertEqual(len(provider.calls), 1)
        output = "\n".join(messages)
        self.assertIn("supported_proposals=1", output)
        self.assertNotIn("Atlas", output)
        self.assertNotIn("Arknights", output)

    def test_live_fake_remote_host_no_cloud_call(self):
        provider = FakeLocal("https://api.groq.com")
        messages = []
        self.assertEqual(main(["--live-local", "--case", "project-clear"],
                              emit=messages.append,
                              provider_factory=lambda _: provider), 0)
        self.assertEqual(provider.calls, [])
        self.assertIn("invalid_or_blocked=1", messages[-1])

    def test_metrics_detect_false_proposal_and_misses(self):
        counts = summarize([
            ("none", ShadowVerdict("untrusted_proposal", "project", "Atlas")),
            ("project", ShadowVerdict("model_abstained")),
            ("activity", ShadowVerdict("untrusted_proposal", "activity", "SQL")),
        ])
        self.assertEqual(counts["false_proposals"], 1)
        self.assertEqual(counts["missed_proposals"], 1)
        self.assertEqual(counts["supported_proposals"], 1)
        self.assertEqual(counts["wrong_category"], 0)

    def test_wrong_category_is_reported_even_with_exact_evidence(self):
        counts = summarize([
            ("activity", ShadowVerdict("untrusted_proposal", "project", "SQL")),
        ])
        self.assertEqual(counts["wrong_category"], 1)
        self.assertEqual(counts["missed_proposals"], 1)

    def test_fixture_is_fixed_and_has_negative_controls(self):
        names = [case[0] for case in CASES]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(names), 12)
        self.assertIn("none", {case[2] for case in CASES})
        self.assertIn("project", {case[2] for case in CASES})

    def test_diagnostics_report_only_synthetic_id_and_reason(self):
        messages = []
        provider = FakeLocal()
        self.assertEqual(main(
            ["--live-local", "--case", "project-clear", "--diagnostics"],
            emit=messages.append, provider_factory=lambda _: provider,
        ), 0)
        report = "\n".join(messages)
        self.assertIn("Case project-clear: untrusted_proposal (project)", report)
        self.assertIn("Reason counts: untrusted_proposal=1", report)
        self.assertNotIn("Saya sedang", report)
        self.assertNotIn("Atlas", report)

    def test_diagnostics_classify_provider_failure_without_leaking_error(self):
        class Offline(FakeLocal):
            def chat(self, *args, **kwargs):
                raise RuntimeError("Secret traceback: Atlas API password")
        messages = []
        self.assertEqual(main(
            ["--live-local", "--case", "project-clear", "--diagnostics"],
            emit=messages.append, provider_factory=lambda _: Offline(),
        ), 0)
        report = "\n".join(messages)
        self.assertIn("Case project-clear: model_unavailable (none)", report)
        self.assertIn("model_unavailable=1", report)
        self.assertNotIn("Secret", report)
        self.assertNotIn("password", report)
        self.assertNotIn("Atlas", report)

    def test_diagnostics_do_not_override_default_offline_policy(self):
        messages = []
        self.assertEqual(main(
            ["--diagnostics"], emit=messages.append,
            provider_factory=lambda _: 1 / 0,
        ), 0)
        self.assertIn("OFFLINE", "\n".join(messages))
        self.assertNotIn("Aku suka", "\n".join(messages))

    def test_validator_never_connects_to_database(self):
        with patch("sqlite3.connect", side_effect=AssertionError("db touched")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            self.assertTrue(validate_shadow_proposal(
                self.sentence, proposal()).proposed)

    def test_module_has_no_store_or_cloud_imports(self):
        import satou.memory.semantic_extraction_shadow_h39ne1e7b as m
        for forbidden in ("MemoryStore", "MemorySuggestions", "Ollama",
                          "Gemini", "Groq"):
            self.assertNotIn(forbidden, m.__dict__)


if __name__ == "__main__":
    unittest.main()
