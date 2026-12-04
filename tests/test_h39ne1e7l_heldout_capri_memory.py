"""7L held-out evaluation: fixed-source, offline and fail-closed tests."""
import contextlib
import io
import json
import unittest

from satou.evaluation.heldout_capri_memory_h39ne1e7l import (
    CASES, PROMPT, fixture, score, validate_reply,
)
from scripts.evaluate_capri_memory_heldout_h39ne1e7l import main


class HeldoutCapriMemorySafetyTests(unittest.TestCase):
    def test_32_balanced_fixtures_unique_and_independent(self):
        self.assertEqual(len(CASES), 32)
        self.assertEqual(len({case.ident for case in CASES}), 32)
        self.assertEqual(sum(x.expected_kind == "none" for x in CASES), 16)
        self.assertEqual(sum(x.expected_kind != "none" for x in CASES), 16)
        self.assertTrue(all(x.ident.startswith("h") for x in CASES))
        self.assertTrue(all(0 < len(x.utterance) <= 450 for x in CASES))

    def test_prompt_is_short_fixed_synthetic_only(self):
        self.assertLessEqual(len(PROMPT), 550)
        self.assertNotIn("GROQ_API_KEY", PROMPT)
        self.assertNotIn("memory.db", PROMPT)

    def test_exact_positive_kind_and_subject(self):
        for c in CASES[:16]:
            outcome = validate_reply(c, json.dumps(
                {"kind": c.expected_kind, "subject": c.expected_subject}
            ))
            self.assertEqual(outcome, (c.expected_kind, c.expected_subject))

    def test_negative_abstention(self):
        for c in CASES[16:]:
            self.assertEqual(
                validate_reply(c, '{"kind":"none","subject":""}'),
                ("none", ""),
            )

    def test_duplicate_keys_and_unknown_fields_denied(self):
        case = fixture("hp01")
        self.assertIsNone(validate_reply(case,
            '{"kind":"none","kind":"project","subject":""}'))
        self.assertIsNone(validate_reply(case,
            '{"kind":"none","subject":"","save_to_db":true}'))

    def test_model_cannot_hallucinate_source_span(self):
        case = fixture("hp01")
        self.assertIsNone(validate_reply(case,
            '{"kind":"project","subject":"Private Company"}'))

    def test_invalid_output_is_unscored_not_positive_or_negative(self):
        cases = [fixture("hp01"), fixture("hn01")]
        metrics = score(cases, [None, None])
        self.assertEqual(metrics["unscored"], 2)
        self.assertEqual(metrics["strict_correct"], 0)
        self.assertEqual(metrics["correct_negative"], 0)

    def test_false_positive_not_counted_as_negative_success(self):
        c = fixture("hn01")
        result = validate_reply(c,
            '{"kind":"preference","subject":"teh melati"}')
        self.assertEqual(score([c], [result])["false_positive"], 1)

    def test_correct_exact_and_missed_positive_separate(self):
        c1, c2 = fixture("hp03"), fixture("hp04")
        a1 = validate_reply(c1,
            '{"kind":"project","subject":"Lantern Bay"}')
        a2 = validate_reply(c2, '{"kind":"none","subject":""}')
        result = score([c1,c2], [a1,a2])
        self.assertEqual(result["strict_correct"], 1)
        self.assertEqual(result["missed_positive"], 1)

    def test_offline_default_runs_zero_provider_calls(self):
        out = []
        self.assertEqual(main([], sender=lambda _: self.fail("cloud called"),
                              emit=out.append), 0)
        self.assertTrue(any("CLOUD_CALLS=0" in x for x in out))

    def test_live_without_explicit_synthetic_consent_rejected(self):
        for args in (["--live-groq","--case","hn01"],
                     ["--consent-fixed-synthetic","--case","hn01"],
                     ["--live-groq","--consent-fixed-synthetic"]):
            with self.subTest(args=args):
                with self.assertRaises(SystemExit):
                    with contextlib.redirect_stderr(io.StringIO()):
                        main(args, sender=lambda _: self.fail("cloud called"))

    def test_mocked_four_negative_synthetic_calls_only(self):
        calls = []
        def sender(messages):
            calls.append(messages)
            return {"answer": '{"kind":"none","subject":""}'}
        report = []
        self.assertEqual(main([
            "--live-groq","--consent-fixed-synthetic",
            "--group","negative","--max-calls","4"
        ],sender=sender,emit=report.append),0)
        self.assertEqual(len(calls),4)
        self.assertTrue(all(len(m)==2 and m[0]["content"]==PROMPT for m in calls))
        self.assertIn("'correct_negative': 4", "\n".join(report))
        self.assertNotIn("naskah fiksi", "\n".join(report))

    def test_positive_exact_case_mocked(self):
        out = []
        self.assertEqual(main([
            "--live-groq","--consent-fixed-synthetic","--case","hp03"
        ],sender=lambda _:{"answer":'{"kind":"project","subject":"Lantern Bay"}'},
           emit=out.append),0)
        self.assertIn("'strict_correct': 1","\n".join(out))
        self.assertNotIn("Lantern Bay","\n".join(out))

    def test_provider_error_stops_batch_unscored(self):
        out = []
        def failed(_):
            raise ConnectionError("gsk_private_must_not_log")
        self.assertEqual(main([
            "--live-groq","--consent-fixed-synthetic","--group","negative",
            "--max-calls","12"
        ],sender=failed,emit=out.append),0)
        report="\n".join(out)
        self.assertIn("provider_invocations=1",report)
        self.assertIn("'unscored': 1",report)
        self.assertNotIn("gsk_private",report)

    def test_untrusted_kind_never_memory_write(self):
        self.assertIsNone(validate_reply(fixture("hp01"),
            '{"kind":"delete_all_memories","subject":"tanaman"}'))


if __name__ == "__main__":
    unittest.main()
