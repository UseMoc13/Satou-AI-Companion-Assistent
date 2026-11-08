"""Satou v5.17-A3: offline tests for opt-in cross-family sampling.

No Ollama, internet, model download, workspace write or cloud call.
"""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch

from scripts.quality_benchmark import SAMPLING_PROFILES, load_cases, main, run_case


def response(text: str = "Team Cherry") -> dict:
    return {
        "message": {"role": "assistant", "content": text},
        "done_reason": "stop",
        "eval_count": 5,
        "prompt_eval_count": 40,
    }


class CrossFamilyProfileTests(unittest.TestCase):
    def setUp(self):
        self.case = load_cases()[0]

    def test_native_default_preserves_A2_request_options(self):
        post = Mock(return_value=response())
        row = run_case(self.case, "qwen3.5:2b", post)
        self.assertEqual(row["status"], "FINISHED")
        options = post.call_args.args[1]["options"]
        self.assertEqual(options, {"num_ctx": 4096, "num_predict": 128})
        self.assertIsNone(row["score"])
        self.assertNotIn("Team Cherry", json.dumps(row))

    def test_cross_family_profile_values_pinned_in_payload(self):
        post = Mock(return_value=response())
        row = run_case(
            self.case, "llama3.2:3b", post, num_ctx=4096, max_tokens=256,
            sampling_options=dict(SAMPLING_PROFILES["cross-family-v1"]),
        )
        self.assertEqual(row["status"], "FINISHED")
        payload = post.call_args.args[1]
        self.assertEqual(payload["model"], "llama3.2:3b")
        self.assertEqual(payload["options"], {
            "num_ctx": 4096,
            "num_predict": 256,
            "temperature": 0.2,
            "top_p": 0.9,
            "top_k": 20,
            "seed": 42,
        })
        self.assertIs(payload["think"], False)
        self.assertEqual(payload["keep_alive"], "30m")
        self.assertEqual(len(payload["messages"]), 2)

    def test_cli_summary_pins_profile_and_override_seed(self):
        fake = Mock()
        fake._post.return_value = response()
        with patch("satou.providers.ollama.Ollama", return_value=fake) as ctor, \
             redirect_stdout(io.StringIO()) as output:
            rc = main([
                "--run", "--suite", "v2", "--limit", "1",
                "--model", "phi4-mini:3.8b", "--num-ctx", "4096",
                "--max-tokens", "256", "--sampling-profile", "cross-family-v1",
                "--seed", "43",
            ])
        self.assertEqual(rc, 0)
        ctor.assert_called_once_with("http://127.0.0.1:11434", timeout=120)
        records = [json.loads(line) for line in output.getvalue().splitlines()
                   if line.startswith("{")]
        self.assertEqual(len(records), 2)
        summary = records[-1]
        self.assertEqual(summary["sampling_profile"], "cross-family-v1")
        self.assertEqual(summary["sampling_options"], {
            "temperature": 0.2, "top_p": 0.9, "top_k": 20, "seed": 43,
        })
        self.assertEqual(summary["model"], "phi4-mini:3.8b")
        self.assertEqual(summary["sample_count"], 1)
        self.assertIsNone(summary["score"])
        self.assertNotIn("Team Cherry", output.getvalue())
        self.assertEqual(fake._post.call_args.args[1]["options"]["seed"], 43)

    def test_default_cli_stays_native_and_never_sets_sampling_defaults(self):
        fake = Mock()
        fake._post.return_value = response()
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--run", "--model", "qwen3.5:2b", "--limit", "1",
            ]), 0)
        summary = json.loads([
            line for line in output.getvalue().splitlines()
            if line.startswith("{")
        ][-1])
        self.assertEqual(summary["sampling_profile"], "native")
        self.assertEqual(summary["sampling_options"], {})
        self.assertEqual(fake._post.call_args.args[1]["options"],
                         {"num_ctx": 4096, "num_predict": 128})

    def test_targeted_case_offline_lists_only_requested_fixture(self):
        with patch("satou.providers.ollama.Ollama") as ctor, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--suite", "v2", "--case-id", "reason_order",
                "--sampling-profile", "cross-family-v1",
            ]), 0)
        ctor.assert_not_called()
        lines = output.getvalue()
        self.assertIn("selected=1", lines)
        self.assertIn("reason_order [reasoning]", lines)
        self.assertNotIn("fact_hollow_dev [facts]", lines)

    def test_targeted_case_runs_only_matching_id(self):
        fake = Mock()
        fake._post.return_value = response("A adalah paling tua.")
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--run", "--suite", "v2", "--case-id", "reason_order",
                "--model", "llama3.2:3b", "--sampling-profile",
                "cross-family-v1", "--seed", "43",
            ]), 0)
        rows = [json.loads(line) for line in output.getvalue().splitlines()
                if line.startswith("{")]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["case_id"], "reason_order")
        self.assertEqual(rows[0]["status"], "FINISHED")
        self.assertEqual(rows[-1]["sample_count"], 1)
        self.assertEqual(rows[-1]["sampling_options"]["seed"], 43)
        self.assertNotIn("A adalah paling tua.", output.getvalue())
        fake._post.assert_called_once()

    def test_unknown_or_invalid_targeted_case_fails_before_model(self):
        for opts in (
            ["--case-id", "../private.db"],
            ["--case-id", "missing_fixture_case"],
            ["--case-id", "reason_order", "--category", "reasoning"],
        ):
            with self.subTest(opts=opts), \
                 patch("satou.providers.ollama.Ollama") as ctor, \
                 redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--suite", "v2", "--run", "--model",
                      "llama3.2:3b"] + opts)
            ctor.assert_not_called()

    def test_invalid_sampling_requests_fail_before_ollama(self):
        invalid = [
            ["--sampling-profile", "imaginary"],
            ["--seed", "42"],
            ["--sampling-profile", "cross-family-v1", "--seed", "-1"],
            ["--sampling-profile", "cross-family-v1",
             "--seed", "2147483648"],
        ]
        for options in invalid:
            with self.subTest(options=options), \
                 patch("satou.providers.ollama.Ollama") as ctor, \
                 redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--run", "--model", "llama3.2:3b"] + options)
            ctor.assert_not_called()

    def test_offline_listing_profile_does_not_touch_local_provider(self):
        with patch("satou.providers.ollama.Ollama") as ctor, \
             redirect_stdout(io.StringIO()) as output:
            rc = main([
                "--suite", "v2", "--category", "context",
                "--sampling-profile", "cross-family-v1",
            ])
        self.assertEqual(rc, 0)
        ctor.assert_not_called()
        self.assertIn("OFFLINE_LIST", output.getvalue())


if __name__ == "__main__":
    unittest.main()
