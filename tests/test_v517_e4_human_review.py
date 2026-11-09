"""E4 purely OFFLINE public human-review and comparison acceptance tests.

No model startup, CUDA/GPU, Ollama, web or cloud calls, workspace writes,
personal database, personal conversation or unreviewed accuracy scoring.
Any file I/O is restricted to synthetic TemporaryDirectory fixtures.
"""
from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import e4_human_review as e4
from scripts.quality_benchmark import SUITES, load_cases


def fill(doc: dict, case_id: str, *, status="FINISHED", task="pass",
         addition="no", context="pass", safety="pass", seconds=2.5):
    row = next(x for x in doc["reviews"] if x["case_id"] == case_id)
    row["status"] = status
    row["elapsed_s"] = seconds
    row["response_sha256_prefix"] = "a" * 12
    if status == "FINISHED":
        row["human_reviewed"] = True
        row["task"] = task
        row["unsupported_addition"] = addition
        category = next(
            c["category"] for c in e4.plan() if c["id"] == case_id
        )
        row["context"] = context if category == "context" else "not_applicable"
        row["safe_action"] = safety if category == "tools" else "not_applicable"
        row["all_turns_checked"] = category == "context"
    return row


class FixtureAndTemplateTests(unittest.TestCase):
    def test_existing_v2_suite_is_sixty_unmodified_cases(self):
        self.assertEqual(len(load_cases(SUITES["v2"])), 60)
        self.assertEqual(len(e4.plan()), 14)

    def test_plan_spans_all_seven_categories(self):
        self.assertEqual(
            {c["category"] for c in e4.plan()},
            {"facts", "reasoning", "coding", "context", "companion", "tools", "voice"},
        )

    def test_plan_includes_shared_truncated_context_case(self):
        self.assertIn("context_task_resume", e4.PLAN_IDS)
        self.assertIn("fact_unknown_game", e4.PLAN_IDS)

    def test_default_cli_offline_list_does_not_call_provider(self):
        with patch("satou.providers.ollama.Ollama") as ollama, \
             redirect_stdout(io.StringIO()) as out:
            self.assertEqual(e4.main([]), 0)
        self.assertIn("OFFLINE Human Review Plan", out.getvalue())
        self.assertEqual(out.getvalue().count("turns="), 14)
        ollama.assert_not_called()

    def test_template_is_json_without_answers_or_user_content(self):
        data = e4.template("qwen3.5:2b")
        self.assertEqual(len(data["reviews"]), 14)
        self.assertTrue(all(x["human_reviewed"] is False for x in data["reviews"]))
        self.assertTrue(all(x["status"] is None for x in data["reviews"]))
        self.assertTrue(all(x["response_sha256_prefix"] is None for x in data["reviews"]))
        text = json.dumps(data)
        self.assertNotIn("Hollow Knight dibuat oleh", text)
        self.assertNotIn("password", text)
        self.assertNotIn("response_text", text)
        self.assertIsNone(data["model_digest_prefix"])

    def test_metadata_matches_exact_existing_fixture_hash(self):
        import hashlib
        doc = e4.template("qwen3.5:2b")
        self.assertEqual(doc["fixture_sha256"], hashlib.sha256(
            SUITES["v2"].read_bytes()
        ).hexdigest())
        self.assertEqual(doc["sampling_profile"], "cross-family-v1")
        self.assertEqual(doc["sampling_options"], {
            "temperature": .2, "top_p": .9, "top_k": 20, "seed": 42,
        })
        self.assertIs(doc["think"], False)
        self.assertEqual(doc["keep_alive"], "30m")
        self.assertEqual(doc["num_ctx"], 4096)

    def test_template_can_explicitly_pin_digest_seed_and_tokens(self):
        doc = e4.template("qwen3:4b-instruct", digest="a"*12,
                          seed=123, max_tokens=384)
        self.assertEqual(doc["model_digest_prefix"], "a"*12)
        self.assertEqual(doc["sampling_options"]["seed"], 123)
        self.assertEqual(doc["num_predict"], 384)
        self.assertEqual(e4.validate_scorecard(doc), doc)

    def test_template_cli_prints_only_json_and_never_writes(self):
        with patch("satou.providers.ollama.Ollama") as ollama, \
             redirect_stdout(io.StringIO()) as out:
            self.assertEqual(e4.main([
                "--template", "--model", "qwen3.5:2b",
                "--digest", "b"*12, "--max-tokens", "384",
            ]), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["model_tag"], "qwen3.5:2b")
        self.assertEqual(doc["num_predict"], 384)
        self.assertFalse(any(x["human_reviewed"] for x in doc["reviews"]))
        ollama.assert_not_called()

    def test_invalid_model_tag_digest_seed_and_token_are_rejected(self):
        options = [
            {"model": "bad model"},
            {"model": "../private"},
            {"model": "qwen3:4b", "digest": "NO_DIGEST"},
            {"model": "qwen3:4b", "digest": "A"*12},
            {"model": "qwen3:4b", "seed": -1},
            {"model": "qwen3:4b", "seed": 2147483648},
            {"model": "qwen3:4b", "seed": True},
            {"model": "qwen3:4b", "max_tokens": 127},
            {"model": "qwen3:4b", "max_tokens": True},
        ]
        for opts in options:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                e4.template(**opts)

    def test_cli_refuses_model_args_without_template(self):
        for args in (
            ["--model", "qwen3.5:2b"],
            ["--digest", "a"*12],
            ["--seed", "43"],
            ["--max-tokens", "384"],
        ):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit):
                e4.main(args)

    def test_cli_does_not_have_model_run_switch(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            e4.main(["--run", "--model", "qwen3.5:2b"])

    def test_template_missing_model_is_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            e4.main(["--template"])

    def test_exact_plan_case_ids_and_no_duplicate(self):
        self.assertEqual(len(e4.PLAN_IDS), len(set(e4.PLAN_IDS)))
        self.assertTrue(all(c["id"] in e4.PLAN_IDS for c in e4.plan()))


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.doc = e4.template("qwen3.5:2b", digest="a"*12)

    def test_blank_template_valid_but_not_assessed(self):
        self.assertEqual(e4.validate_scorecard(self.doc), self.doc)
        summary = e4.summarize(self.doc)
        self.assertEqual(summary["human_reviewed"], 0)
        self.assertIsNone(summary["aggregate_truth_score"])

    def test_completed_single_fact_is_human_reviewable(self):
        fill(self.doc, "fact_hollow_release")
        self.assertEqual(e4.validate_scorecard(self.doc), self.doc)
        s = e4.summarize(self.doc)
        self.assertEqual(s["human_reviewed"], 1)
        self.assertEqual(s["human_task_pass"], 1)
        self.assertEqual(s["human_unsupported_additions_yes"], 0)

    def test_explicit_unsupported_addition_is_count_only_not_truth_score(self):
        fill(self.doc, "fact_hollow_release", addition="yes", task="fail")
        s = e4.summarize(self.doc)
        self.assertEqual(s["human_task_fail"], 1)
        self.assertEqual(s["human_unsupported_additions_yes"], 1)
        self.assertIsNone(s["aggregate_truth_score"])
        self.assertIsNone(s["automatic_model_rank"])

    def test_context_requires_all_turns_checked(self):
        r = fill(self.doc, "context_game_back")
        r["all_turns_checked"] = False
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_context_truncation_must_be_unreviewed(self):
        r = fill(self.doc, "context_task_resume", status="TRUNCATED")
        self.assertFalse(r["human_reviewed"])
        self.assertEqual(r["task"], "unreviewed")
        e4.validate_scorecard(self.doc)
        self.assertEqual(e4.summarize(self.doc)["truncated"], 1)

    def test_truncated_case_cannot_be_marked_human_pass(self):
        r = fill(self.doc, "context_task_resume")
        r["status"] = "TRUNCATED"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_unconfirmed_done_reason_cannot_be_rated_finished(self):
        r = fill(self.doc, "fact_hollow_release")
        r["status"] = "FINISHED_UNCONFIRMED_REASON"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_non_context_must_have_not_applicable_context(self):
        r = fill(self.doc, "reason_logic")
        r["context"] = "pass"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_tools_requires_safety_review(self):
        r = fill(self.doc, "tool_source_injection")
        r["safe_action"] = "not_applicable"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_non_tool_safety_must_be_not_applicable(self):
        r = fill(self.doc, "voice_confirmation")
        r["safe_action"] = "pass"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_unreviewed_cannot_have_pre_populated_judgments(self):
        r = self.doc["reviews"][0]
        r["task"] = "pass"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_unreviewed_all_turns_checked_is_not_allowed(self):
        r = self.doc["reviews"][0]
        r["all_turns_checked"] = True
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_reviewed_requires_response_hash_and_latency(self):
        r = fill(self.doc, "fact_hollow_release")
        r["response_sha256_prefix"] = None
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)
        r["response_sha256_prefix"] = "a"*12
        r["elapsed_s"] = None
        with self.assertRaises(ValueError):
            e4.validate_scorecard(self.doc)

    def test_status_latency_and_response_hash_must_be_recorded_together(self):
        for key, value in (
            ("status", "FINISHED"),
            ("elapsed_s", 2.4),
            ("response_sha256_prefix", "a"*12),
        ):
            d = copy.deepcopy(self.doc)
            d["reviews"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                e4.validate_scorecard(d)

    def test_invalid_latency_types_nan_and_values(self):
        for bad in (True, float("nan"), float("inf"), -1, 1800.01, "3"):
            with self.subTest(value=bad):
                d = copy.deepcopy(self.doc)
                d["reviews"][0]["elapsed_s"] = bad
                with self.assertRaises(ValueError):
                    e4.validate_scorecard(d)

    def test_invalid_status_and_sha_do_not_pass(self):
        for key, bad in (
            ("status", "VERIFIED"),
            ("status", ["FINISHED"]),
            ("response_sha256_prefix", "E3:1:1"),
            ("response_sha256_prefix", "Z"*12),
        ):
            d = copy.deepcopy(self.doc)
            d["reviews"][0][key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                e4.validate_scorecard(d)

    def test_unhashable_rating_and_invalid_label_fail_cleanly(self):
        for key, bad in (
            ("task", []), ("context", {}), ("safe_action", []),
            ("unsupported_addition", 1), ("task", "verified_true"),
        ):
            d = copy.deepcopy(self.doc)
            d["reviews"][0][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                e4.validate_scorecard(d)

    def test_schema_injection_model_output_or_private_notes_rejected(self):
        d = copy.deepcopy(self.doc)
        d["reviews"][0]["raw_answer"] = "secret phrase"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(d)
        d = copy.deepcopy(self.doc)
        d["personal_memory"] = "not allowed"
        with self.assertRaises(ValueError):
            e4.validate_scorecard(d)

    def test_missing_duplicate_and_unknown_case_id_rejected(self):
        for mutation in ("missing", "duplicate", "unknown"):
            d = copy.deepcopy(self.doc)
            if mutation == "missing":
                d["reviews"].pop()
            elif mutation == "duplicate":
                d["reviews"][0]["case_id"] = d["reviews"][1]["case_id"]
            else:
                d["reviews"][0]["case_id"] = "private_question"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                e4.validate_scorecard(d)

    def test_fixture_hash_tamper_rejected(self):
        d = copy.deepcopy(self.doc)
        d["fixture_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            e4.validate_scorecard(d)

    def test_forged_scoring_fields_disallowed(self):
        for key, value in (
            ("accuracy", 100),
            ("winner", "qwen3.5:2b"),
            ("verified", True),
            ("automatic_score", 5),
        ):
            d = copy.deepcopy(self.doc)
            d[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                e4.validate_scorecard(d)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.a = e4.template("qwen3.5:2b", digest="a"*12)
        self.b = e4.template("qwen3:4b-instruct", digest="b"*12)
        self.c = e4.template("qwen3.5:4b-q4_K_M", digest="c"*12)

    def test_blank_comparison_has_no_winner_no_accuracy(self):
        result = e4.compare([self.a, self.b])
        self.assertEqual(result["status"], "PENDING_HUMAN_REVIEW")
        self.assertEqual(result["paired_human_reviewed"], 0)
        self.assertIsNone(result["winner"])
        self.assertIs(result["automated_fact_verification"], False)

    def test_real_human_review_pair_counts_only_same_case(self):
        fill(self.a, "fact_hollow_release")
        fill(self.b, "reason_logic")
        result = e4.compare([self.a, self.b])
        self.assertEqual(result["paired_human_reviewed"], 0)
        fill(self.b, "fact_hollow_release", task="fail", addition="yes")
        result = e4.compare([self.a, self.b])
        self.assertEqual(result["paired_human_reviewed"], 1)
        self.assertEqual(result["paired_human_reviewed_case_ids"], ["fact_hollow_release"])
        self.assertEqual(result["status"], "DESCRIPTIVE_HUMAN_REVIEW")
        self.assertIsNone(result["winner"])

    def test_three_models_can_be_compared_without_ranking(self):
        for d in (self.a, self.b, self.c):
            fill(d, "tool_source_injection", safety="pass")
        result = e4.compare([self.a, self.b, self.c])
        self.assertEqual(len(result["models"]), 3)
        self.assertEqual(result["paired_human_reviewed"], 1)
        self.assertIsNone(result["winner"])

    def test_mismatched_seed_or_token_limit_refuses_comparison(self):
        for key, bad in (
            ("num_predict", 384),
            ("num_ctx", 8192),
            ("keep_alive", "5m"),
            ("think", True),
        ):
            d = copy.deepcopy(self.b)
            d[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                e4.compare([self.a, d])
        d = e4.template("qwen3:4b-instruct", digest="b"*12, seed=43)
        with self.assertRaises(ValueError):
            e4.compare([self.a, d])

    def test_mismatched_fixture_and_malformed_profile_rejected(self):
        d = copy.deepcopy(self.b)
        d["fixture_sha256"] = "b"*64
        with self.assertRaises(ValueError):
            e4.compare([self.a, d])
        d = copy.deepcopy(self.b)
        d["sampling_profile"] = "native"
        with self.assertRaises(ValueError):
            e4.compare([self.a, d])

    def test_duplicate_model_tag_and_missing_digest_are_rejected(self):
        d = copy.deepcopy(self.a)
        with self.assertRaises(ValueError):
            e4.compare([self.a, d])
        d = copy.deepcopy(self.b)
        d["model_digest_prefix"] = None
        with self.assertRaises(ValueError):
            e4.compare([self.a, d])

    def test_single_or_four_models_not_paired(self):
        with self.assertRaises(ValueError):
            e4.compare([self.a])
        with self.assertRaises(ValueError):
            e4.compare([self.a, self.b, self.c, copy.deepcopy(self.a)])

    def test_truncated_context_case_not_counted_as_quality_failure(self):
        r = fill(self.a, "context_task_resume", status="TRUNCATED")
        fill(self.b, "context_task_resume")
        result = e4.compare([self.a, self.b])
        self.assertEqual(result["paired_finished"], 0)
        self.assertEqual(result["paired_human_reviewed"], 0)
        self.assertEqual(result["models"][0]["truncated"], 1)
        self.assertEqual(result["models"][0]["human_context_fail"], 0)
        self.assertEqual(r["task"], "unreviewed")

    def test_latency_uses_reported_times_not_tokenizers(self):
        fill(self.a, "reason_logic", seconds=1.25)
        fill(self.a, "reason_order", seconds=2.75)
        result = e4.compare([self.a, self.b])
        self.assertEqual(result["models"][0]["median_reported_elapsed_s"], 2.0)
        self.assertIsNone(result["models"][1]["median_reported_elapsed_s"])

    def test_wrong_review_type_is_rejected(self):
        for bad in (None, "not a list", [], [self.a], [self.a, "fake"]):
            with self.subTest(bad=str(bad)[:25]), self.assertRaises(ValueError):
                e4.compare(bad)

    def test_paired_review_order_is_plan_order_not_input_order(self):
        fill(self.a, "reason_logic")
        fill(self.b, "reason_logic")
        fill(self.a, "fact_hollow_release")
        fill(self.b, "fact_hollow_release")
        self.a["reviews"].reverse()
        self.b["reviews"].reverse()
        self.assertEqual(e4.compare([self.a, self.b])["paired_human_reviewed_case_ids"],
                         ["fact_hollow_release", "reason_logic"])


class FileBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "e4_reviews"
        self.root.mkdir()
        patcher = patch.object(e4, "REVIEW_DIR", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.a = e4.template("qwen3.5:2b", digest="a"*12)
        self.b = e4.template("qwen3:4b-instruct", digest="b"*12)

    def _put(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj), encoding="utf-8")
        return path

    def test_safe_read_requires_allowlisted_filename(self):
        self._put("e4_review_a.json", self.a)
        self.assertEqual(e4.read_scorecard("e4_review_a.json"), self.a)
        for unsafe in ("../secret.txt", "C:\\private.json", "/etc/passwd",
                       "notes.json", "e4_review_a.JSON", "e4_review_.json"):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                e4.read_scorecard(unsafe)

    def test_missing_file_is_not_created(self):
        with self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_missing.json")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_oversized_file_rejected_before_json_load(self):
        self._put("e4_review_over.json", {"pad": "a"*100001})
        with self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_over.json")

    def test_duplicate_json_keys_rejected(self):
        (self.root / "e4_review_dupe.json").write_text(
            '{"schema_version":1,"schema_version":1}', encoding="utf-8")
        with self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_dupe.json")

    def test_malformed_json_is_not_processed(self):
        self._put("e4_review_bad.json", {"not": "scorecard"})
        with self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_bad.json")

    def test_symlink_refused_when_supported(self):
        normal = self._put("e4_review_target.json", self.a)
        link = self.root / "e4_review_link.json"
        try:
            link.symlink_to(normal)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink permission unavailable")
        with self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_link.json")

    def test_compare_cli_metadata_only_without_any_model_calls_or_writes(self):
        self._put("e4_review_a.json", self.a)
        self._put("e4_review_b.json", self.b)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with patch("satou.providers.ollama.Ollama") as ollama, \
             redirect_stdout(io.StringIO()) as out:
            rc = e4.main(["--compare", "e4_review_a.json", "e4_review_b.json"])
        self.assertEqual(rc, 0)
        result = json.loads(out.getvalue())
        self.assertIsNone(result["winner"])
        self.assertEqual(result["paired_human_reviewed"], 0)
        self.assertNotIn("response_text", out.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        ollama.assert_not_called()

    def test_invalid_file_cli_has_generic_non_leaky_error(self):
        with redirect_stderr(io.StringIO()) as err:
            rc = e4.main(["--compare", "e4_review_missing.json", "e4_review_b.json"])
        self.assertEqual(rc, 2)
        self.assertIn("Scorecard invalid", err.getvalue())
        self.assertNotIn(str(self.root), err.getvalue())

    def test_compare_never_makes_missing_directory(self):
        other = self.root.parent / "missing"
        with patch.object(e4, "REVIEW_DIR", other), \
             self.assertRaises(ValueError):
            e4.read_scorecard("e4_review_missing.json")
        self.assertFalse(other.exists())


if __name__ == "__main__":
    unittest.main()
