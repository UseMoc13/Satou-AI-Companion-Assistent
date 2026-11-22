"""S13-D2D3H3: local-only, mocked A/B/C prompt evaluation regression."""
import unittest

from satou.evaluation.prompt_ab import (
    SCRIPTS, VARIANTS, _balanced_policy, run_variant, variant_messages,
)
from scripts.evaluate_prompt_ab import main, make_parser


URL = "http://127.0.0.1:11434"
MODEL = "gemma3:4b"


class BalancedPromptExperimentTests(unittest.TestCase):
    def test_balanced_policy_mentions_concrete_reply_not_empty_ack(self):
        satou = _balanced_policy("satou")
        capri = _balanced_policy("capri")
        self.assertIn("Satou", satou)
        self.assertIn("Capri", capri)
        self.assertIn("detail nyata", satou)
        self.assertIn("Jangan hanya menjawab", satou)
        self.assertIn("koreksi", satou)
        self.assertIn("persetujuan", satou)
        self.assertNotEqual(satou, capri)

    def test_balanced_variant_copies_without_mutating_original(self):
        incoming = [
            {"role": "system", "content": "ORIGINAL SYSTEM"},
            {"role": "user", "content": "Aku lagi belajar Python."},
        ]
        snapshot = [dict(row) for row in incoming]
        current = variant_messages(incoming, variant="current", character_id="satou")
        balanced = variant_messages(incoming, variant="balanced-policy", character_id="satou")
        self.assertEqual(incoming, snapshot)
        self.assertEqual(current, snapshot)
        self.assertEqual(balanced[1], snapshot[1])
        self.assertNotEqual(balanced[0], snapshot[0])
        self.assertIn("Satou", balanced[0]["content"])
        self.assertIn("tindakan komputer", balanced[0]["content"])

    def test_runner_forwards_all_turns_and_exposes_short_reply_signal(self):
        script = next(s for s in SCRIPTS if s.code == "activity-repeat")
        seen = []
        answers = iter(("Aku dengar kamu belajar Python.", "Oke.", "Loop itu bagian yang sedang kamu coba."))
        def mocked_chat(model, messages, **kwargs):
            self.assertEqual(model, MODEL)
            seen.append([dict(item) for item in messages])
            return next(answers)
        result = run_variant(
            script, variant="balanced-policy", character_id="capri",
            url=URL, model=MODEL, response_provider=mocked_chat,
        )
        self.assertEqual(len(seen), 3)
        self.assertTrue(all("Capri" in call[0]["content"] for call in seen))
        self.assertTrue(all(len(call) >= 2 for call in seen))
        self.assertEqual([row["very_short"] for row in result["rows"]],
                         [False, True, False])
        self.assertEqual([row["question_marks"] for row in result["rows"]],
                         [0, 0, 0])
        self.assertEqual(result["rows"][-1]["user"], script.turns[-1])
        self.assertEqual(result["variant"], "balanced-policy")

    def test_default_cli_remains_h2_two_variant_baseline(self):
        self.assertIsNone(make_parser().parse_args([]).variant)
        emitted = []
        rc = main(["--script", "activity-repeat", "--repeat", "2"],
                  emit=emitted.append)
        self.assertEqual(rc, 0)
        self.assertTrue(any("total model calls=12" in line for line in emitted))

    def test_three_variant_cli_is_opt_in_and_runs_only_mock(self):
        script = next(s for s in SCRIPTS if s.code == "activity-repeat")
        emitted = []
        calls = []
        def mocked_runner(scenario, **kwargs):
            self.assertEqual(scenario, script)
            calls.append(kwargs["variant"])
            return run_variant(
                scenario, response_provider=lambda *_args, **_kwargs: "Oke.",
                **kwargs,
            )
        argv = [
            "--live-local", "--script", "activity-repeat", "--metrics-only",
            "--variant", "current", "--variant", "single-policy",
            "--variant", "balanced-policy",
        ]
        rc = main(argv, emit=emitted.append, runner=mocked_runner)
        self.assertEqual(rc, 0)
        # This H3 test explicitly selects THREE variants. A later stage may
        # extend VARIANTS, but should not make the older explicit selection fail.
        requested = {"current", "single-policy", "balanced-policy"}
        self.assertEqual(set(calls), requested)
        self.assertTrue(requested.issubset(set(VARIANTS)))
        self.assertEqual(len(calls), 3)
        self.assertTrue(any("total model calls=9" in line for line in emitted))
        self.assertTrue(any("very_short=3/3" in line for line in emitted))
        self.assertFalse(any(line.startswith("    AI: ") for line in emitted))


if __name__ == "__main__":
    unittest.main()
