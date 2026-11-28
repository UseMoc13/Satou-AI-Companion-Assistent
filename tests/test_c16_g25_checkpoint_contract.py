"""G25 freeze gate contract; synthetic-only (no Windows input or camera).

This suite tests the checkpoint RUNNER rather than altering G24.6c's
frozen 1587-test G9 count. May run on Linux or Windows via unittest.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

RUNNER = Path(__file__).resolve().parents[1] / "scripts" / "g25_checkpoint_qa.py"
spec = importlib.util.spec_from_file_location("g25_checkpoint_qa", RUNNER)
assert spec is not None and spec.loader is not None
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def response(args, code=0, stdout=""):
    return subprocess.CompletedProcess(args, code, stdout, "")


def git_fakes(root: Path, *, branch=None, dirty=False, ancestor=True):
    def fake(_root, *argv):
        assert _root == root
        match argv:
            case ("rev-parse", "HEAD"):
                return response(argv, stdout="a" * 40 + "\n")
            case ("branch", "--show-current"):
                return response(argv, stdout=(branch or qa.BRANCH) + "\n")
            case ("rev-parse", "--show-toplevel"):
                return response(argv, stdout=str(root) + "\n")
            # Production calls: git merge-base --is-ancestor <SHA> HEAD.
            # Keep the SHA and fourth argument explicit so the fake
            # exercises the actual Git argv rather than a shorter shape.
            case ("merge-base", "--is-ancestor", sha, "HEAD") if (
                    sha == qa.BASE_COMMIT):
                return response(argv, 0 if ancestor else 1)
            case ("status", "--porcelain", "--untracked-files=no"):
                return response(argv, stdout=" M source.py\n" if dirty else "")
        raise AssertionError(f"Unexpected git call: {argv}")
    return fake


class G25CheckpointContractTests(unittest.TestCase):
    def test_baseline_sha_is_full_and_fixed(self):
        self.assertTrue(re.fullmatch("[0-9a-f]{40}", qa.BASE_COMMIT))
        self.assertEqual(qa.BRANCH,
                         "feature/c16-g25-final-qa-stable-checkpoint")

    def test_unmodified_g9_and_smoke_freeze(self):
        self.assertEqual((qa.EXPECTED_G9, qa.EXPECTED_SMOKE), (1587, 989))

    def test_only_fixed_test_filename_allowlist(self):
        self.assertEqual(len(qa.FOCUSED), 10)
        self.assertEqual(len(set(qa.FOCUSED)), 10)
        self.assertTrue(all(re.fullmatch(r"test_c16_[\w]+\.py", x)
                            for x in qa.FOCUSED))

    def test_plan_has_no_shell_or_injection_commands(self):
        stages = qa.checkpoints()
        self.assertEqual(len(stages), 15)  # syntax+contract+10 focused+3
        self.assertEqual(len(set(stage for stage, _, _ in stages)), 15)
        # The G25 contract runs first; no stage may start the real
        # desktop, camera, microphone or local AI tools.
        for name, command, _ in stages:
            self.assertIsInstance(name, str)
            self.assertTrue(command and isinstance(command, list))
            self.assertFalse(any(x in ("Start-Capri-Full.cmd",
                          "git", "powershell", "ffmpeg", "ollama") for x in command))

    def test_contract_plan_explicitly_includes_mic_preview_hold(self):
        cmds = " ".join(" ".join(argv) for _, argv, _ in qa.checkpoints())
        for suite in ("test_c16_g246c_hold_first_cursor_motion.py",
                      "test_c16_g246b_left_auto_drag.py",
                      "test_c16_g245a_preview_hover_controls.py",
                      "test_c16_g233k_live_hold_to_talk.py"):
            self.assertIn(suite, cmds)

    def test_git_clean_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(qa, "git", side_effect=git_fakes(root)):
                info = qa.read_provenance(root)
            self.assertEqual(info["commit"], "a" * 40)
            self.assertEqual(info["baseline_commit"], qa.BASE_COMMIT)

    def test_wrong_branch_fails_before_any_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(qa, "git", side_effect=git_fakes(
                    root, branch="main")):
                with self.assertRaisesRegex(RuntimeError, "wrong_branch"):
                    qa.read_provenance(root)

    def test_dirty_tracked_worktree_blocks_without_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(qa, "git", side_effect=git_fakes(
                    root, dirty=True)):
                with self.assertRaisesRegex(RuntimeError, "tracked_changes"):
                    qa.read_provenance(root)

    def test_unrelated_git_history_cannot_be_stable_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(qa, "git", side_effect=git_fakes(
                    root, ancestor=False)):
                with self.assertRaisesRegex(RuntimeError, "base_not_ancestor"):
                    qa.read_provenance(root)

    def test_untracked_files_do_not_block_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calls = []
            def fake(_root, *argv):
                calls.append(argv)
                return git_fakes(root)(_root, *argv)
            with patch.object(qa, "git", side_effect=fake):
                qa.read_provenance(root)
            self.assertIn(
                ("status", "--porcelain", "--untracked-files=no"), calls)

    def test_dry_run_does_not_call_subprocess_or_touch_evidence(self):
        with patch.object(qa, "git", side_effect=AssertionError("git called")), \
             patch.object(qa, "create_unique_dir",
                          side_effect=AssertionError("dir created")):
            self.assertEqual(qa.main(["--dry-run"]), 0)

    def test_non_windows_run_is_refused_before_file_creation(self):
        with patch.object(qa.platform, "system", return_value="Linux"), \
             patch.object(qa, "create_unique_dir",
                          side_effect=AssertionError("dir created")):
            self.assertEqual(qa.main([]), 2)

    def test_unique_evidence_folders_do_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1, p2 = qa.create_unique_dir(root), qa.create_unique_dir(root)
            self.assertNotEqual(p1, p2)
            self.assertEqual(p1.parent, p2.parent)
            self.assertTrue(p1.is_dir() and p2.is_dir())

    def test_pass_marker_required_even_if_exit_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_run(*args, **kwargs):
                kwargs["stdout"].write("some unrelated success text\n")
                return response(args[0])
            with patch.object(qa.subprocess, "run", side_effect=fake_run):
                result = qa.run_stage(root, root, "g9", ["python"],
                                      r"PASS: total=1587/1587")
            self.assertEqual(result["status"], "MISSING_PASS_MARKER")

    def test_failed_stage_does_not_mark_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_run(*args, **kwargs):
                kwargs["stdout"].write("FAIL from synthetic unit test\n")
                return response(args[0], code=1)
            with patch.object(qa.subprocess, "run", side_effect=fake_run):
                result = qa.run_stage(root, root, "unit", ["python"], None)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["exit_code"], 1)


if __name__ == "__main__":
    unittest.main()
