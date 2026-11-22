"""D2D3F.4 — bounded opt-in repeated diagnostics, no Ollama in tests."""
import unittest
from unittest.mock import Mock

from scripts.evaluate_natural_dialogue import main, make_parser
from satou.evaluation.natural_dialogue import analyze_response


class RepeatedEvaluationTests(unittest.TestCase):
    def test_repeat_argument_is_bounded(self):
        self.assertEqual(make_parser().parse_args([]).repeat, 1)
        for arg in ("0", "6", "-1", "1000"):
            with self.subTest(arg=arg), self.assertRaises(SystemExit):
                make_parser().parse_args(["--repeat", arg])

    def test_plan_only_never_calls_provider(self):
        run = Mock()
        log = []
        rc = main(["--case", "project-gentle", "--repeat", "3",
                   "--cooldown"], emit=log.append, run=run,
                  run_pair=Mock())
        self.assertEqual(rc, 0)
        run.assert_not_called()
        self.assertTrue(any("jumlah percobaan" in text for text in log))

    def test_three_trials_aggregate_activity_policy(self):
        responses = iter((
            "Ada yang perlu dibantu?",
            "Oh, semoga lancar.",
            "Kalau butuh bantuan, kabari.",
        ))
        run = Mock(side_effect=lambda scenario, **kw: (
            self._result(next(responses))))
        log = []
        rc = main(["--case", "project-gentle", "--repeat", "3",
                   "--live-local", "--metrics-only"],
                  emit=log.append, run=run, run_pair=Mock())
        self.assertEqual(rc, 0)
        self.assertEqual(run.call_count, 3)
        self.assertTrue(any("pelanggaran_pertanyaan=1/3" in x for x in log))
        self.assertTrue(any("pelanggaran_tawaran=2/3" in x for x in log))
        self.assertFalse(any("  Qwen:" in x for x in log))

    def test_cooldown_trials_are_independent_provider_calls(self):
        run_pair = Mock(side_effect=lambda **kw: {
            "steps": [
                {"step": 1, "hint_offered": True, "response": "Halo",
                 "flags": analyze_response("Halo"),
                 "policy": {"activity_policy_active": True,
                            "unprompted_question": True,
                            "unprompted_help_offer": False}},
                {"step": 2, "hint_offered": False, "response": "Oke",
                 "flags": analyze_response("Oke"),
                 "policy": {"activity_policy_active": True,
                            "unprompted_question": False,
                            "unprompted_help_offer": True}},
            ],
            "same_reply": False, "repeated_help_offer": True,
        })
        log = []
        rc = main(["--case", "project-gentle", "--repeat", "2",
                   "--cooldown", "--live-local", "--metrics-only"],
                  emit=log.append,
                  run=lambda scenario, **kw: self._result("Semoga lancar."),
                  run_pair=run_pair)
        self.assertEqual(rc, 0)
        self.assertEqual(run_pair.call_count, 2)
        self.assertTrue(any("cooldown_pertanyaan=2/4" in x for x in log))
        self.assertTrue(any("cooldown_tawaran=2/4" in x for x in log))
        self.assertTrue(any("cooldown_tawaran_berulang=2/2" in x for x in log))

    @staticmethod
    def _result(response):
        from satou.evaluation.natural_dialogue import activity_response_violations
        return {
            "hint_offered": True, "response": response,
            "flags": analyze_response(response),
            "policy": activity_response_violations(
                "Aku lagi mengerjakan proyek Python.", response, enabled=True),
        }


if __name__ == "__main__":
    unittest.main()
