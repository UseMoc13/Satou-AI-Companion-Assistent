"""G6.1 environment helper: zero webcam/network and no implicit installs."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import gesture_env_g6_1 as env


class GestureEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.patch_dir = patch.object(env, "VENV_DIR", root / ".venv-gesture")
        self.patch_model = patch.object(env, "MODEL_FILE", root / "hand_landmarker.task")
        self.patch_dir.start()
        self.patch_model.start()
        self.addCleanup(self.patch_dir.stop)
        self.addCleanup(self.patch_model.stop)

    def run_cli(self, args, **kwargs):
        with redirect_stdout(io.StringIO()) as out:
            result = env.main(args, **kwargs)
        return result, out.getvalue()

    def test_supports_64_bit_python_39_to_314(self):
        for minor in range(9, 15):
            with self.subTest(minor=minor):
                self.assertTrue(env.supported_python(version=(3, minor), bits=64))

    def test_refuses_old_future_and_32_bit_python(self):
        for version, bits in (((3, 8), 64), ((3, 15), 64),
                              ((3, 11), 32), ((2, 7), 64)):
            with self.subTest(version=version, bits=bits):
                self.assertFalse(env.supported_python(version=version, bits=bits))

    def test_invalid_version_types_denied(self):
        for version in ("3.13", (3,), (True, 12), (3, "12"), None):
            if version is None:
                continue  # uses actual process and is system-specific
            with self.subTest(version=version):
                self.assertFalse(env.supported_python(version=version, bits=64))

    def test_probe_never_executes_any_process(self):
        def no_process(*args, **kwargs):
            self.fail("probe unexpectedly ran process")
        result, output = self.run_cli(["--probe"],
                                      create_runner=no_process,
                                      verify_runner=no_process)
        self.assertEqual(result, 0)
        self.assertIn("Camera=OFF", output)
        self.assertIn("venv_exists=false", output)

    def test_unknown_cli_does_not_install_or_probe(self):
        for args in ([], ["--install"], ["--camera"], ["--create-venv", "--force"]):
            with self.subTest(args=args):
                rc, _ = self.run_cli(args)
                self.assertEqual(rc, 2)
        self.assertFalse(env.VENV_DIR.exists())

    def test_create_refuses_unsupported_interpreter_without_spawn(self):
        with patch.object(env, "supported_python", return_value=False):
            rc, output = self.run_cli(
                ["--create-venv"],
                create_runner=lambda *args, **kw: self.fail("called"))
        self.assertEqual(rc, 1)
        self.assertIn("Interpreter incompatible", output)

    def test_create_uses_only_python_venv_argv_not_pip(self):
        with patch.object(env, "supported_python", return_value=True):
            calls = []
            def fake_runner(argv, **kwargs):
                calls.append((argv, kwargs))
                self.assertEqual(argv[:3], [env.sys.executable, "-m", "venv"])
                self.assertEqual(argv[3], str(env.VENV_DIR))
                self.assertFalse(kwargs["shell"])
                self.assertTrue(kwargs["timeout"] <= 90)
                # Simulate only the new venv interpreter created.
                target = env.venv_python()
                target.parent.mkdir(parents=True)
                target.write_bytes(b"synthetic")
                return subprocess.CompletedProcess(argv, 0)
            rc, output = self.run_cli(["--create-venv"],
                                      create_runner=fake_runner)
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("isolated_venv_created", output)

    def test_create_existing_venv_is_not_overwritten(self):
        exe = env.venv_python()
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"retain")
        with patch.object(env, "supported_python", return_value=True):
            rc, output = self.run_cli(
                ["--create-venv"], create_runner=lambda *a, **k: self.fail("called"))
        self.assertEqual(rc, 0)
        self.assertEqual(exe.read_bytes(), b"retain")
        self.assertIn("already exists", output)

    def test_create_existing_partial_dir_is_not_removed(self):
        env.VENV_DIR.mkdir()
        (env.VENV_DIR / "private.txt").write_text("keep", encoding="utf-8")
        with patch.object(env, "supported_python", return_value=True):
            rc, _ = self.run_cli(
                ["--create-venv"], create_runner=lambda *a, **k: self.fail("called"))
        self.assertEqual(rc, 1)
        self.assertTrue((env.VENV_DIR / "private.txt").exists())

    def test_create_subprocess_failure_sanitized(self):
        with patch.object(env, "supported_python", return_value=True):
            rc, output = self.run_cli(
                ["--create-venv"],
                create_runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 1))
        self.assertEqual(rc, 1)
        self.assertIn("venv_creation_failed", output)
        self.assertNotIn("PRIVATE", output)

    def test_create_timeout_is_caught_and_no_cleanup_deletion(self):
        with patch.object(env, "supported_python", return_value=True):
            def timeout(argv, **kw):
                env.VENV_DIR.mkdir()
                (env.VENV_DIR / "notes.txt").write_text("PRIVATE", encoding="utf-8")
                raise subprocess.TimeoutExpired(argv, 90, output=b"PRIVATE")
            rc, output = self.run_cli(["--create-venv"], create_runner=timeout)
        self.assertEqual(rc, 1)
        self.assertTrue((env.VENV_DIR / "notes.txt").exists())
        self.assertNotIn("PRIVATE", output)

    def test_verify_missing_venv_fails_without_process(self):
        self.assertFalse(env._verify_installed(
            runner=lambda *a, **k: self.fail("called")))
        rc, out = self.run_cli(["--verify"])
        self.assertEqual(rc, 1)
        self.assertIn("dependencies_ready=false", out)

    def test_verify_runs_only_fixed_import_probe(self):
        exe = env.venv_python()
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"synthetic")
        self.assertTrue(env._verify_installed(
            runner=lambda argv, **kw: self._assert_probe(argv, kw)))

    def _assert_probe(self, argv, kw):
        self.assertEqual(argv[0], str(env.venv_python()))
        self.assertEqual(argv[1], "-c")
        self.assertIn("import sys, cv2, mediapipe as mp", argv[2])
        self.assertNotIn("VideoCapture(", argv[2])
        self.assertFalse(kw["shell"])
        self.assertLessEqual(kw["timeout"], 25)
        return subprocess.CompletedProcess(argv, 0)

    def test_verify_failed_import_does_not_show_stderr(self):
        exe = env.venv_python()
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"x")
        def failed(argv, **kw):
            self.assertEqual(kw["stderr"], subprocess.DEVNULL)
            return subprocess.CompletedProcess(argv, 1, stdout=b"PRIVATE")
        self.assertFalse(env._verify_installed(runner=failed))

    def test_model_missing_and_small_rejected(self):
        self.assertFalse(env.model_present())
        env.MODEL_FILE.write_bytes(b"a" * 99)
        self.assertFalse(env.model_present())

    def test_valid_sized_model_detected(self):
        env.MODEL_FILE.write_bytes(b"a" * 100_000)
        self.assertTrue(env.model_present())

    def test_model_symlink_refused_when_supported(self):
        target = Path(self.tmp.name) / "target.task"
        target.write_bytes(b"a" * 100_001)
        try:
            env.MODEL_FILE.symlink_to(target)
        except (NotImplementedError, OSError):
            self.skipTest("Windows symlinks unavailable")
        self.assertFalse(env.model_present())

    def test_probe_does_not_open_camera(self):
        with patch("subprocess.run", side_effect=AssertionError("subprocess")):
            rc, text = self.run_cli(["--probe"])
        self.assertEqual(rc, 0)
        self.assertIn("Camera=OFF", text)


if __name__ == "__main__":
    unittest.main()
