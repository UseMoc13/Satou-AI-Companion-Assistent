"""v5.17-A public quality benchmark harness — fully offline/synthetic tests."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.quality_benchmark import (
    ALLOWED_CATEGORIES, load_cases, lexical_hints, main, run_case,
)


def _response(content="Hollow Knight dibuat oleh Team Cherry.",
              reason="stop", tokens=17):
    return {
        "message": {"role": "assistant", "content": content},
        "done_reason": reason,
        "eval_count": tokens,
        "prompt_eval_count": 66,
    }


class FixtureTests(unittest.TestCase):
    def test_seed_is_public_bounded_and_covers_seven_domains(self):
        cases = load_cases()
        self.assertEqual(len(cases), 26)
        self.assertEqual({x["category"] for x in cases}, ALLOWED_CATEGORIES)
        self.assertTrue(all(x["human_review_required"] for x in cases))
        self.assertTrue(all(not ("@" in "\n".join(x["turns"]))
                            for x in cases))

    def test_every_case_has_nonempty_rubric(self):
        self.assertTrue(all(x["rubric"].strip() for x in load_cases()))

    def test_repeated_case_id_rejected(self):
        cases = list(load_cases())
        with tempfile.TemporaryDirectory() as tmp:
            data = {"schema_version": 1, "cases": [cases[0], cases[0]]}
            path = Path(tmp) / "dupe.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cases(path)

    def test_unknown_extra_fields_rejected(self):
        case = dict(load_cases()[0])
        case["execute"] = "rm -rf ."
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "malformed.json"
            path.write_text(json.dumps({"schema_version": 1, "cases": [case]}))
            with self.assertRaises(ValueError):
                load_cases(path)

    def test_missing_or_wrong_schema_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unknown.json"
            path.write_text(json.dumps({"schema_version": 2, "cases": []}))
            with self.assertRaises(ValueError):
                load_cases(path)

    def test_empty_turn_and_too_many_turns_rejected(self):
        for turns in ([], [""] , ["a"] * 6):
            with self.subTest(turns=turns):
                case = dict(load_cases()[0])
                case["turns"] = turns
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "bad.json"
                    path.write_text(json.dumps(
                        {"schema_version": 1, "cases": [case]}
                    ))
                    with self.assertRaises(ValueError):
                        load_cases(path)

    def test_bad_human_review_flag_is_rejected(self):
        case = dict(load_cases()[0])
        case["human_review_required"] = False
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps(
                {"schema_version": 1, "cases": [case]}
            ))
            with self.assertRaises(ValueError):
                load_cases(path)


class OfflineRunnerTests(unittest.TestCase):
    def setUp(self):
        self.fact = load_cases()[0]

    def test_default_main_lists_cases_without_ollama(self):
        with patch("satou.providers.ollama.Ollama") as model, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([]), 0)
            model.assert_not_called()
        self.assertIn("OFFLINE_LIST", output.getvalue())
        self.assertIn("Tidak ada model/web/cloud", output.getvalue())

    def test_model_without_run_is_refused(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--model", "qwen3.5:2b"])

    def test_run_without_model_is_refused_before_call(self):
        with patch("satou.providers.ollama.Ollama") as model, \
             redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--run"])
        model.assert_not_called()

    def test_show_answers_needs_explicit_run(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--show-answers"])

    def test_invalid_context_and_token_params_refused(self):
        for args in (
            ["--num-ctx", "100000"],
            ["--max-tokens", "999999"],
            ["--limit", "0"],
        ):
            with self.subTest(args=args), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main(args)

    def test_lexical_expected_terms_are_not_truth_verdict(self):
        actual = lexical_hints(
            "Hollow Knight dikembangkan oleh Team Cherry pada 1995",
            self.fact
        )
        self.assertIn("1995", actual["present_forbidden_terms"])
        self.assertTrue(actual["human_review_required"])

    def test_run_case_records_metadata_without_answer_text(self):
        stub = Mock(return_value=_response())
        row = run_case(self.fact, "qwen3.5:2b", stub)
        self.assertEqual(row["status"], "FINISHED")
        self.assertIsNone(row["score"])
        self.assertEqual(row["turns_completed"], 1)
        self.assertIn("human review required", row["score_note"])
        self.assertNotIn("Hollow Knight dibuat", json.dumps(row))
        self.assertEqual(len(row["response_sha256_prefix"]), 12)
        stub.assert_called_once()
        endpoint, payload = stub.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertFalse(payload["think"])
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["model"], "qwen3.5:2b")
        self.assertEqual(payload["keep_alive"], "30m")

    def test_truncated_answer_never_passes_to_followup(self):
        case = next(x for x in load_cases() if x["id"] == "context_game_back")
        stub = Mock(return_value=_response("Sebagian", reason="length"))
        row = run_case(case, "qwen3.5:2b", stub)
        self.assertEqual(row["status"], "TRUNCATED")
        self.assertEqual(row["turns_completed"], 1)
        self.assertEqual(row["total_turns"], 3)
        self.assertEqual(stub.call_count, 1)

    def test_multiturn_reuses_only_own_session_messages(self):
        case = next(x for x in load_cases() if x["id"] == "context_game_back")
        stub = Mock(side_effect=[
            _response("Hollow Knight, siap."), _response("Migration itu..."),
            _response("Hollow Knight.")
        ])
        row = run_case(case, "qwen3:4b", stub)
        self.assertEqual(row["turns_completed"], 3)
        self.assertEqual(stub.call_count, 3)
        first = stub.call_args_list[0].args[1]["messages"]
        third = stub.call_args_list[2].args[1]["messages"]
        self.assertEqual(len(first), 2)
        self.assertEqual(len(third), 6)
        self.assertEqual(third[-1]["role"], "user")
        self.assertIn("game tadi", third[-1]["content"])
        self.assertTrue(row["hints"]["human_review_required"])

    def test_no_completion_returns_empty_not_success(self):
        row = run_case(self.fact, "qwen3.5:2b",
                       Mock(return_value=_response("", tokens=0)))
        self.assertEqual(row["status"], "EMPTY")

    def test_missing_done_reason_not_reported_as_confirmed(self):
        stub = Mock(return_value=_response("Ya.", reason=None))
        row = run_case(self.fact, "qwen3.5:2b", stub)
        self.assertEqual(row["status"], "FINISHED_UNCONFIRMED_REASON")

    def test_explicit_run_only_localhost_and_no_cloud_access(self):
        fake = Mock()
        fake._post.return_value = _response()
        with patch("satou.providers.ollama.Ollama", return_value=fake) as ctor, \
             redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(main([
                "--run", "--model", "qwen3.5:2b", "--limit", "1"
            ]), 0)
        ctor.assert_called_once_with("http://127.0.0.1:11434", timeout=120)
        fake._post.assert_called_once()
        out = printed.getvalue()
        self.assertNotIn("Hollow Knight dibuat", out)
        self.assertIn('"score": null', out)
        self.assertIn('"human_review_required": true', out)

    def test_explicit_show_answers_can_display_model_output(self):
        stub = Mock(return_value=_response("Team Cherry."))
        with redirect_stdout(io.StringIO()) as output:
            result = run_case(
                self.fact, "qwen3.5:2b", stub,
                show_answers=True
            )
        self.assertIn("Team Cherry", output.getvalue())
        self.assertNotIn("Team Cherry.", json.dumps(result))

    def test_fixture_does_not_trigger_any_filesystem_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = tuple(Path(tmp).iterdir())
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--category", "context"]), 0)
            self.assertEqual(tuple(Path(tmp).iterdir()), before)


if __name__ == "__main__":
    unittest.main()
