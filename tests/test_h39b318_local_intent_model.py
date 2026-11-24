"""H39-B3.18: model-proposed mode classification is never an applied switch."""
import json
import unittest
from types import SimpleNamespace

from satou.evaluation.mode_intent_model_h39 import (
    classify_with_local_model, validate_proposal,
)
from scripts.evaluate_local_mode_intent_h39 import main, summarize


class FakeProvider:
    def __init__(self, url):
        self.url = url
        self.calls = []

    def installed_model(self, model):
        return model

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return json.dumps({"decision": "propose_switch",
                           "target_mode": "assistant"})


class LocalIntentModelTests(unittest.TestCase):
    def test_offline_is_default_and_never_constructs_provider(self):
        def fail(_):
            raise AssertionError("Provider should not be initialized")
        lines = []
        self.assertEqual(main([], emit=lines.append, provider_factory=fail), 0)
        self.assertIn("Offline preview", " ".join(lines))

    def test_schema_and_inconsistent_output_fail_closed(self):
        for raw in ("oops", "{}", '{"decision":"execute","target_mode":"assistant"}',
                    '{"decision":"propose_switch","target_mode":"companion"}',
                    '{"decision":"stay","target_mode":"assistant"}'):
            with self.subTest(raw=raw):
                result = validate_proposal(
                    raw, current_mode="companion", baseline_decision="stay")
                self.assertFalse(result.valid)
                self.assertEqual(result.gated_decision, "stay")

    def test_valid_model_switch_is_only_untrusted_proposal(self):
        raw = '{"decision":"propose_switch","target_mode":"assistant"}'
        proposal = validate_proposal(
            raw, current_mode="companion", baseline_decision="stay")
        self.assertTrue(proposal.valid)
        self.assertTrue(proposal.is_new_switch)
        self.assertEqual(proposal.gated_decision, "stay")

    def test_model_receives_only_synthetic_turn_and_enforced_schema(self):
        provider = FakeProvider("http://127.0.0.1:11434")
        result = classify_with_local_model(
            provider, "test:local", "Tolong buka Chrome.")
        self.assertTrue(result.is_new_switch)
        self.assertEqual(result.gated_decision, "stay")
        self.assertEqual(len(provider.calls), 1)
        _, messages, kwargs = provider.calls[0]
        self.assertEqual(len(messages), 2)
        self.assertIn("Chrome", messages[1]["content"])
        self.assertEqual(kwargs["sampling_options"]["temperature"], 0.0)
        self.assertEqual(kwargs["format_schema"]["type"], "object")

    def test_preview_with_models_is_still_offline(self):
        lines = []
        self.assertEqual(main(["--model", "gemma3:4b"],
                              emit=lines.append,
                              provider_factory=lambda x: 1 / 0), 0)

    def test_live_fake_comparison_reports_but_never_applies(self):
        lines = []
        self.assertEqual(main(["--live-local", "--model", "fake:local",
                               "--limit", "2"], emit=lines.append,
                              provider_factory=FakeProvider), 0)
        self.assertIn("new_switch_proposal=", "\n".join(lines))
        self.assertIn("UNTRUSTED", "\n".join(lines))

    def test_report_marks_risky_false_switchs(self):
        summary = summarize([{
            "expected": "stay", "actual": "propose_switch",
            "valid": True, "new_switch": True, "latency_ms": 10,
        }])
        self.assertEqual(summary["false_switch"], 1)
        self.assertEqual(summary["new_switch_proposal"], 1)


if __name__ == "__main__":
    unittest.main()
