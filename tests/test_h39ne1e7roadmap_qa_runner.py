"""H39 roadmap QA automation: no cloud, no secret log, fail-closed unit tests."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.run_h39_memory_roadmap_qa import commands, main


class H39RoadmapQaRunnerTests(unittest.TestCase):
    def test_quick_single_group_no_repeated_specific_runs(self):
        steps = commands("quick", python="python")
        self.assertEqual(len(steps), 1)
        cmd = steps[0][1]
        self.assertIn("test_h39ne1e7*.py", cmd)
        self.assertIn("-q", cmd)

    def test_final_contains_full_suite_once(self):
        steps = commands("final", python="python")
        self.assertEqual(len(steps), 3)
        self.assertEqual(steps[0][1][2], "unittest")
        self.assertIn("discover", steps[0][1])
        self.assertNotIn("-p", steps[0][1])
        self.assertEqual(steps[2][1][0:2], ["dotnet", "build"])

    def test_no_live_groq_any_mode(self):
        for mode in ("quick", "final"):
            with self.subTest(mode=mode):
                for _title, cmd in commands(mode, python="python"):
                    full = " ".join(cmd)
                    for forbidden in (
                        "--live-groq", "--consent-fixed-synthetic",
                        "GROQ_API_KEY", "openai.com", "groq.com",
                    ):
                        self.assertNotIn(forbidden, full)

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            commands("ship", python="python")

    def test_dry_run_never_spawns_child_process(self):
        output = []
        def forbidden(*a, **kw):
            self.fail("Dry run should never invoke subprocess")
        self.assertEqual(main(["--mode", "final", "--dry-run"],
                              runner=forbidden, emit=output.append,
                              python="python"), 0)
        self.assertEqual(sum(x.startswith("DRY_RUN") for x in output), 3)
        self.assertTrue(any("MANUAL_GATES_NOT_EVALUATED" in x for x in output))

    def test_quick_success_reports_one_pass(self):
        called = []
        def success(cmd, **kwargs):
            called.append(cmd)
            self.assertFalse(kwargs["check"])
            return SimpleNamespace(returncode=0)
        output = []
        self.assertEqual(main(["--mode", "quick"], runner=success,
                              emit=output.append, python="python"), 0)
        self.assertEqual(len(called), 1)
        self.assertIn("steps=1 failed=0 cloud_calls=0", output[-1])

    def test_final_success_is_not_claimed_as_ui_approval(self):
        output = []
        self.assertEqual(main(["--mode", "final"],
                              runner=lambda *a, **k:
                              SimpleNamespace(returncode=0),
                              emit=output.append, python="python"), 0)
        self.assertTrue(any("MANUAL_GATES_NOT_EVALUATED" in x for x in output))

    def test_regression_failure_is_fatal_even_if_others_pass(self):
        idx = [0]
        def fail_first(*a, **kw):
            idx[0] += 1
            return SimpleNamespace(returncode=1 if idx[0] == 1 else 0)
        output = []
        self.assertEqual(main(["--mode", "final"], runner=fail_first,
                              emit=output.append, python="python"), 1)
        self.assertTrue(any("failed=1" in x for x in output))

    def test_missing_dotnet_does_not_silently_pass(self):
        def missing_dotnet(cmd, **kw):
            if cmd[0] == "dotnet":
                raise FileNotFoundError("dotnet")
            return SimpleNamespace(returncode=0)
        output = []
        self.assertEqual(main(["--mode", "final"], runner=missing_dotnet,
                              emit=output.append, python="python"), 1)
        self.assertTrue(any(x.startswith("FAIL: Desktop") for x in output))

    def test_cloud_key_not_passed_to_subprocess_env(self):
        def validate_env(cmd, **kw):
            self.assertNotIn("GROQ_API_KEY", kw["env"])
            return SimpleNamespace(returncode=0)
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_synthetic_dummy_not_real"}):
            output = []
            self.assertEqual(main(["--mode", "quick"], runner=validate_env,
                                  emit=output.append, python="python"), 0)

    def test_qa_does_not_change_cwd_or_log_private_text(self):
        output = []
        def check(cmd, **kw):
            self.assertTrue(kw["cwd"].is_dir())
            return SimpleNamespace(returncode=0)
        self.assertEqual(main([], runner=check, emit=output.append,
                              python="python"), 0)
        text = "\n".join(output)
        self.assertNotIn("gsk_", text)
        self.assertNotIn("Rainfall", text)


if __name__ == "__main__":
    unittest.main()
