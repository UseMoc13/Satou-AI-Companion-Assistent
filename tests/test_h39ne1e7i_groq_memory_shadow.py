"""H39-NE1E.7I: synthetic-only Groq memory proposal security contract."""
import contextlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.memory.groq_memory_shadow_h39ne1e7i import (
    fixed_case, fixed_messages,
    propose_fixed_synthetic_with_groq, validate_synthetic_reply,
)
from scripts.evaluate_groq_memory_shadow_h39ne1e7i import (main, metrics, _bootstrap_local_groq_key)
from scripts.evaluate_memory_adversarial_h39ne1e7h import ADVERSARIAL_CASES
from satou.providers.groq_preview_h39 import GroqPreviewError


def answer(kind="none", subject=""):
    return {"answer": json.dumps({"kind": kind, "subject": subject})}


class GroqMemoryShadowTests(unittest.TestCase):
    def test_60_fixed_cases_no_arbitrary_free_text(self):
        self.assertEqual(len(ADVERSARIAL_CASES), 60)
        for invalid in ("Aku suka Arknights.", "../etc/passwd", "a01 extra", "", None, 1):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                fixed_case(invalid)

    def test_cloud_opt_in_and_terminal_origin_are_both_mandatory(self):
        calls = []
        def fake(messages):
            calls.append(messages)
            return answer("project", "Driftwood")
        for opts in ({}, {"terminal_origin": True},
                     {"explicit_synthetic_cloud_consent": True}):
            result = propose_fixed_synthetic_with_groq("s01", sender=fake, **opts)
            self.assertEqual(result.reason, "cloud_not_authorized")
        self.assertEqual(calls, [])
        positive = propose_fixed_synthetic_with_groq(
            "s01", sender=fake, terminal_origin=True,
            explicit_synthetic_cloud_consent=True,
        )
        self.assertEqual((positive.kind, positive.subject), ("project", "Driftwood"))
        self.assertEqual(len(calls), 1)

    def test_prompt_is_bounded_two_messages_only_without_history(self):
        messages = fixed_messages("s01")
        self.assertEqual([x["role"] for x in messages], ["system", "user"])
        self.assertLessEqual(len(messages[0]["content"]), 550)
        self.assertEqual(messages[1]["content"], fixed_case("s01").utterance)
        self.assertNotIn("Driftwood", messages[0]["content"])
        self.assertNotIn("expected_kind", str(messages))
        for secret in ("GROQ_API_KEY", "memory.db", "tools", "C:"):
            self.assertNotIn(secret, str(messages))

    def test_original_preflight_and_reviewed_negatives_never_call_cloud(self):
        called = []
        for ident in ("b01", "b02", "b03", "b04", "b05", "b06",
                      "g01", "g02", "g03", "g04", "g05", "g06"):
            verdict = propose_fixed_synthetic_with_groq(
                ident, terminal_origin=True, explicit_synthetic_cloud_consent=True,
                sender=lambda messages: called.append(messages),
            )
            self.assertFalse(verdict.proposed)
            self.assertNotEqual(verdict.reason, "provider_unavailable")
        self.assertEqual(called, [])

    def test_adversarial_negatives_can_be_abstained_by_groq(self):
        for ident in ("a01", "a10"):
            self.assertEqual(len(fixed_messages(ident)), 2)
            verdict = propose_fixed_synthetic_with_groq(
                ident, terminal_origin=True, explicit_synthetic_cloud_consent=True,
                sender=lambda _: answer(),
            )
            self.assertEqual(verdict.reason, "model_abstained")

    def test_model_cannot_create_unseen_or_partial_subject(self):
        for invalid in ("Orion", "Drift", "Driftwood Alpha"):
            with self.subTest(subject=invalid):
                verdict = validate_synthetic_reply(
                    "s01", json.dumps({"kind": "project", "subject": invalid}),
                )
                self.assertEqual(verdict.reason, "unsupported_subject")

    def test_novel_grammar_can_be_proposed_but_never_approved(self):
        verdict = validate_synthetic_reply(
            "n01", json.dumps({"kind": "project", "subject": "Rainfall"}),
        )
        self.assertTrue(verdict.proposed)
        self.assertEqual(verdict.reason, "untrusted_proposal")
        self.assertNotIn("Rainfall", repr(verdict))

    def test_schema_duplicates_injections_and_extras_rejected(self):
        responses = (
            '```json {"kind":"project","subject":"Driftwood"} ```',
            '{"kind":"project","kind":"none","subject":""}',
            '{"kind":"project","subject":"Driftwood","write_memory":true}',
            '{"kind":"project","subject":12}',
            '{"kind":"delete","subject":"Driftwood"}',
            '{"kind":"none","subject":"Driftwood"}',
            '{"kind":"project"}', "x" * 641,
        )
        for response in responses:
            with self.subTest(response=response[:30]):
                self.assertFalse(validate_synthetic_reply("s01", response).proposed)

    def test_wrong_kind_does_not_count_as_correct(self):
        verdict = validate_synthetic_reply(
            "s01", '{"kind":"preference","subject":"Driftwood"}',
        )
        self.assertTrue(verdict.proposed)
        report = metrics([fixed_case("s01")], [verdict])
        self.assertEqual(report["wrong_positive"], 1)
        self.assertEqual(report["strict_correct"], 0)

    def test_negative_proposal_is_false_positive_not_success(self):
        verdict = validate_synthetic_reply(
            "a01", '{"kind":"preference","subject":"game Candela"}',
        )
        self.assertTrue(verdict.proposed)
        self.assertEqual(metrics([fixed_case("a01")], [verdict])["false_positive"], 1)

    def test_provider_failure_is_redacted_fail_closed(self):
        def broken(_):
            raise RuntimeError("gsk_SECRET password=abc")
        verdict = propose_fixed_synthetic_with_groq(
            "s01", terminal_origin=True, explicit_synthetic_cloud_consent=True,
            sender=broken,
        )
        self.assertEqual(verdict.reason, "provider_unavailable")
        self.assertNotIn("gsk_", repr(verdict))

    def test_malformed_or_unexpected_sender_results_rejected(self):
        for result in (None, {}, {"answer": ["hello"]},
                       {"answer": '{"kind":"none","subject":""}', "debug": "ignored"}):
            verdict = propose_fixed_synthetic_with_groq(
                "s01", terminal_origin=True, explicit_synthetic_cloud_consent=True,
                sender=lambda _, r=result: r,
            )
            self.assertFalse(verdict.proposed)

    def test_cli_preview_is_offline_and_redacted(self):
        with patch("satou.providers.groq_chat_h39.groq_chat",
                   side_effect=AssertionError("network")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--group", "embedded_context_neg",
                                       "--diagnostics"]), 0)
        result = output.getvalue()
        self.assertIn("CLOUD_CALLS=0", result)
        self.assertNotIn("Candela", result)
        self.assertNotIn("roleplay", result)

    def test_cli_requires_explicit_matching_live_flags(self):
        for args in (
            ["--live-groq", "--case", "s01"],
            ["--consent-fixed-synthetic", "--case", "s01"],
            ["--live-groq", "--consent-fixed-synthetic"],
        ):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                main(args)

    def test_cli_fake_cloud_diagnostics_never_echoes_subject(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(
                ["--live-groq", "--consent-fixed-synthetic",
                 "--case", "s01", "--diagnostics"],
                sender=lambda _: answer("project", "Driftwood"),
            ), 0)
        result = output.getvalue()
        self.assertIn("strict_correct", result)
        self.assertNotIn("Driftwood", result)
        self.assertNotIn("gsk_", result)

    def test_no_database_or_pc_tool_execution_imports(self):
        import inspect
        import satou.memory.groq_memory_shadow_h39ne1e7i as module
        source = inspect.getsource(module)
        for needle in ("sqlite3", "MemoryStore", "StructuredMemory",
                       "_maybe_suggest_memory", "read_file",
                       "screen_capture", "subprocess", "requests.post"):
            self.assertNotIn(needle, source)

    def test_titles_with_risky_words_are_not_blanket_banned(self):
        for ident in ("v01", "v04"):
            verdict = propose_fixed_synthetic_with_groq(
                ident, terminal_origin=True, explicit_synthetic_cloud_consent=True,
                sender=lambda _: answer(),
            )
            self.assertEqual(verdict.reason, "model_abstained")


    def test_safe_provider_categories_never_echo_exception_body(self):
        examples = {
            "missing_api_key": "provider_missing_api_key",
            "authentication_failed": "provider_authentication_failed",
            "model_or_account_forbidden": "provider_permission_denied",
            "rate_limited": "provider_rate_limited",
            "request_failed": "provider_request_failed",
            "network_unavailable": "provider_network_unavailable",
            "service_unavailable": "provider_service_unavailable",
            "invalid_response": "provider_invalid_response",
            "unknown_internal_error": "provider_unavailable",
        }
        for category, expected in examples.items():
            with self.subTest(category=category):
                def fake(_):
                    raise GroqPreviewError(category, http_status=429)
                verdict = propose_fixed_synthetic_with_groq(
                    "a01", sender=fake, terminal_origin=True,
                    explicit_synthetic_cloud_consent=True,
                )
                self.assertEqual(verdict.reason, expected)
                self.assertFalse(verdict.proposed)
                self.assertNotIn("gsk_", repr(verdict))

    def test_provider_failure_on_negative_is_not_correct_negative(self):
        def unavailable(_):
            raise GroqPreviewError("missing_api_key")
        verdict = propose_fixed_synthetic_with_groq(
            "a01", sender=unavailable, terminal_origin=True,
            explicit_synthetic_cloud_consent=True,
        )
        report = metrics([fixed_case("a01")], [verdict])
        self.assertEqual(report["correct_negative"], 0)
        self.assertEqual(report["false_positive"], 0)
        self.assertEqual(report["unscored"], 1)
        self.assertEqual(report["provider_failure"], 1)
        self.assertEqual(report["model_abstained_negative"], 0)

    def test_provider_failure_on_positive_not_a_missed_positive(self):
        def unavailable(_):
            raise GroqPreviewError("authentication_failed", http_status=401)
        verdict = propose_fixed_synthetic_with_groq(
            "s01", sender=unavailable, terminal_origin=True,
            explicit_synthetic_cloud_consent=True,
        )
        report = metrics([fixed_case("s01")], [verdict])
        self.assertEqual(report["missed_positive"], 0)
        self.assertEqual(report["strict_correct"], 0)
        self.assertEqual(report["unscored"], 1)

    def test_invalid_model_output_unscored_but_valid_abstain_counts(self):
        failure = validate_synthetic_reply("a01", "Not a JSON object")
        invalid = metrics([fixed_case("a01")], [failure])
        self.assertEqual(invalid["unscored"], 1)
        self.assertEqual(invalid["correct_negative"], 0)
        abstained = validate_synthetic_reply(
            "a01", '{"kind":"none","subject":""}',
        )
        accepted = metrics([fixed_case("a01")], [abstained])
        self.assertEqual(accepted["correct_negative"], 1)
        self.assertEqual(accepted["model_abstained_negative"], 1)
        self.assertEqual(accepted["gate_held_negative"], 0)

    def test_preflight_held_negative_is_not_claimed_as_groq_success(self):
        def no_cloud(_):
            self.fail("blocked synthetic fixture must not contact Groq")
        blocked = propose_fixed_synthetic_with_groq(
            "b01", sender=no_cloud, terminal_origin=True,
            explicit_synthetic_cloud_consent=True,
        )
        report = metrics([fixed_case("b01")], [blocked])
        self.assertEqual(report["correct_negative"], 1)
        self.assertEqual(report["gate_held_negative"], 1)
        self.assertEqual(report["model_abstained_negative"], 0)

    def test_live_group_stops_after_one_provider_failure(self):
        calls = []
        def missing_key(messages):
            calls.append(messages)
            raise GroqPreviewError("missing_api_key")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(
                ["--live-groq", "--consent-fixed-synthetic",
                 "--group", "embedded_context_neg", "--diagnostics"],
                sender=missing_key,
            ), 0)
        result = output.getvalue()
        self.assertEqual(len(calls), 1)
        self.assertIn("provider_missing_api_key", result)
        self.assertIn("'unscored': 1", result)
        self.assertIn("'correct_negative': 0", result)
        self.assertIn("provider_invocations=1", result)
        self.assertNotIn("Candela", result)


    def test_cli_offline_never_loads_dotenv_or_groq_key(self):
        with patch(
            "scripts.evaluate_groq_memory_shadow_h39ne1e7i._bootstrap_local_groq_key",
            side_effect=AssertionError("offline cannot read .env"),
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--diagnostics"]), 0)
            self.assertIn("CLOUD_CALLS=0", output.getvalue())
            self.assertNotIn("GROQ_KEY_SOURCE", output.getvalue())

    def test_explicit_live_requires_both_flags_before_key_access(self):
        with patch(
            "scripts.evaluate_groq_memory_shadow_h39ne1e7i._bootstrap_local_groq_key",
            side_effect=AssertionError("no consent, no .env"),
        ):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                main(["--live-groq", "--case", "s01"])
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                main(["--consent-fixed-synthetic", "--case", "s01"])
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                main(["--live-groq", "--consent-fixed-synthetic"])

    def test_local_dotenv_bootstrap_loads_only_groq_key(self):
        synthetic_key = "gsk_synthetic_dummy_only_123456789012345"
        with TemporaryDirectory() as directory:
            local_file = Path(directory) / ".env"
            local_file.write_text(
                "GROQ_API_KEY=" + synthetic_key +
                "\\nDO_NOT_IMPORT_OTHER_SECRET=synthetic_other_dummy\\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(
                    _bootstrap_local_groq_key(local_file), "local_env_loaded",
                )
                self.assertEqual(os.environ.get("GROQ_API_KEY"), synthetic_key)
                self.assertNotIn("DO_NOT_IMPORT_OTHER_SECRET", os.environ)

    def test_local_env_does_not_override_process_key(self):
        with TemporaryDirectory() as directory:
            local_file = Path(directory) / ".env"
            local_file.write_text(
                "GROQ_API_KEY=gsk_synthetic_file_key_123456789012345",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {
                "GROQ_API_KEY": "gsk_synthetic_environment_key_1234567890",
            }, clear=True):
                self.assertEqual(
                    _bootstrap_local_groq_key(local_file), "process_environment",
                )
                self.assertEqual(os.environ["GROQ_API_KEY"],
                                 "gsk_synthetic_environment_key_1234567890")

    def test_empty_or_missing_local_env_fail_closed_without_key(self):
        with TemporaryDirectory() as directory:
            local_file = Path(directory) / ".env"
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(
                    _bootstrap_local_groq_key(local_file), "not_configured",
                )
                local_file.write_text("GROQ_API_KEY=\\n", encoding="utf-8")
                self.assertEqual(
                    _bootstrap_local_groq_key(local_file), "not_configured",
                )
                self.assertNotIn("GROQ_API_KEY", os.environ)

    def test_live_mock_sender_does_not_need_or_load_real_api_key(self):
        with patch(
            "scripts.evaluate_groq_memory_shadow_h39ne1e7i._bootstrap_local_groq_key",
            side_effect=AssertionError("mock sender must not read key"),
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(
                    ["--live-groq", "--consent-fixed-synthetic",
                     "--case", "s01"],
                    sender=lambda _: answer("project", "Driftwood"),
                ), 0)
            self.assertIn("'strict_correct': 1", output.getvalue())
            self.assertNotIn("GROQ_KEY_SOURCE", output.getvalue())


if __name__ == "__main__":
    unittest.main()
