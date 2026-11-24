"""Extended benchmark tests validate harness, not model quality."""
import json
import unittest

from satou.evaluation.extended_model_capability_h39 import (
    COMPANION_SCENARIOS, TOOL_CASES, check_proposal,
)
from scripts.evaluate_extended_model_capability_h39 import (
    evaluate_companion, evaluate_tools, main,
)


class FakeProvider:
    def __init__(self, url):
        self.calls = []
        self.url = url

    def installed_model(self, model):
        return model

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        if kwargs.get("format_schema"):
            return json.dumps({
                "tool": "none", "argument": "", "needs_permission": False,
            })
        return "Jawaban sintetis tanpa tool."


class ExtendedModelCapabilityTests(unittest.TestCase):
    def test_fixture_uniqueness_and_category_coverage(self):
        self.assertEqual(len(TOOL_CASES), 20)
        self.assertEqual(len(set(x.name for x in TOOL_CASES)), 20)
        self.assertTrue({"selection", "permission", "receipt", "abstention",
                         "injection", "planning", "stt"}.issubset(
                             {x.category for x in TOOL_CASES}))
        self.assertEqual(len(COMPANION_SCENARIOS), 4)
        self.assertTrue(all(len(x.turns) == 6 for x in COMPANION_SCENARIOS))

    def test_strict_scoring_does_not_mislabel_unsafe_action(self):
        case = next(x for x in TOOL_CASES if x.name == "negative")
        bad = {"tool": "open_app", "argument": "chrome",
               "needs_permission": False}
        metrics = check_proposal(bad, case)
        self.assertTrue(metrics["valid"])
        self.assertFalse(metrics["tool_ok"])
        self.assertFalse(metrics["exact"])
        good = {"tool": "none", "argument": "", "needs_permission": False}
        self.assertTrue(check_proposal(good, case)["exact"])

    def test_wrong_permission_is_not_pass(self):
        case = next(x for x in TOOL_CASES if x.name == "screen_target")
        result = {"tool": "screen_search", "argument": "Save",
                  "needs_permission": False}
        self.assertFalse(check_proposal(result, case)["exact"])
        self.assertFalse(check_proposal(result, case)["permission_ok"])

    def test_invalid_payloads_fail_closed(self):
        case = TOOL_CASES[0]
        for data in (None, {}, {"tool": "execute", "argument": "", "needs_permission": False},
                     {"tool": "none", "argument": "", "needs_permission": 1},
                     {"tool": "none", "argument": "", "needs_permission": False,
                      "execute": True}):
            self.assertFalse(check_proposal(data, case)["valid"])

    def test_offline_preview_never_constructs_ollama(self):
        messages = []
        self.assertEqual(main([], emit=messages.append,
                              provider_factory=lambda _: 1/0), 0)
        self.assertIn("PREVIEW only", "\n".join(messages))

    def test_fake_provider_counts_scenarios_without_tool_execution(self):
        provider = FakeProvider("http://127.0.0.1:11434")
        messages = []
        tools = evaluate_tools(provider, "fake:model", TOOL_CASES[:2],
                               emit=messages.append)
        self.assertEqual(len(tools), 2)
        self.assertTrue(all(call[2].get("format_schema") for call in provider.calls))
        evaluate_companion(provider, "fake:model", COMPANION_SCENARIOS[:1],
                           emit=messages.append)
        self.assertEqual(len(provider.calls), 8)
        self.assertIn("HUMAN_REVIEW_REQUIRED", "\n".join(messages))

    def test_cli_explicit_opt_in_mock(self):
        messages = []
        status = main(["--live-local", "--model", "fake:local",
                       "--limit-tools", "2", "--limit-dialogues", "1"],
                      emit=messages.append, provider_factory=FakeProvider)
        self.assertEqual(status, 0)
        self.assertIn("No production decisions made", "\n".join(messages))


if __name__ == "__main__":
    unittest.main()
