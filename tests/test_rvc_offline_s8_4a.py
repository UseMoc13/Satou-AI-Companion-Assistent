"""S8.4-A: no-model RVC CLI adapter validation and safety tests."""
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from satou.voice.rvc_offline import RvcOfflineConfig, build_rvc_command, convert_offline


class RvcOfflineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.runtime = root / "rvc-python.exe"
        self.runtime.touch()
        self.source = root / "rvc"
        (self.source / "infer").mkdir(parents=True)
        (self.source / "infer" / "cli.py").touch()
        self.model = root / "trusted.pth"
        self.model.touch()
        self.input = root / "original.wav"
        self.output = root / "result.wav"
        self.write_wav(self.input)
        self.config = RvcOfflineConfig(
            python=self.runtime, source=self.source, model=self.model,
            f0_method="pm", index_rate=0.0, timeout=5,
        )

    @staticmethod
    def write_wav(path):
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(bytes(240))

    def test_builds_shell_free_explicit_cli(self):
        cmd = build_rvc_command(self.config, self.input, self.output)
        self.assertEqual(cmd[0], str(self.runtime.resolve()))
        self.assertEqual(cmd[1:3], ["-m", "infer.cli"])
        self.assertEqual(cmd[cmd.index("--index-rate") + 1], "0.0")
        self.assertEqual(cmd[cmd.index("--f0-method") + 1], "pm")
        self.assertEqual(cmd[cmd.index("--model") + 1], str(self.model.resolve()))
        self.assertNotIn("cli.py", cmd)

    def test_explicit_retrieval_index_and_speaker(self):
        index = Path(self.tmp.name) / "voice.index"
        index.write_bytes(b"index")
        config = RvcOfflineConfig(
            python=self.runtime, source=self.source, model=self.model,
            index_rate=0.5, index=index, speaker_id=0,
        )
        cmd = build_rvc_command(config, self.input, self.output)
        self.assertEqual(cmd[cmd.index("--index") + 1], str(index.resolve()))
        self.assertEqual(cmd[cmd.index("--speaker-id") + 1], "0")

    def test_positive_index_rate_requires_index_file(self):
        with self.assertRaisesRegex(ValueError, "index path"):
            RvcOfflineConfig(
                python=self.runtime, source=self.source, model=self.model,
                index_rate=0.5,
            ).validate()

    def test_invalid_explicit_index_or_speaker_rejected(self):
        with self.assertRaisesRegex(ValueError, "index file"):
            RvcOfflineConfig(
                python=self.runtime, source=self.source, model=self.model,
                index_rate=0.5, index=Path(self.tmp.name) / "missing.index",
            ).validate()
        with self.assertRaisesRegex(ValueError, "speaker ID"):
            RvcOfflineConfig(
                python=self.runtime, source=self.source, model=self.model,
                speaker_id=-1,
            ).validate()

    def test_missing_runtime_and_model_fail_closed(self):
        self.runtime.unlink()
        with self.assertRaisesRegex(ValueError, "runtime"):
            self.config.validate()
        self.runtime.touch()
        self.model.unlink()
        with self.assertRaisesRegex(ValueError, "model"):
            self.config.validate()

    def test_refuses_input_overwrite(self):
        with self.assertRaisesRegex(ValueError, "overwrite"):
            build_rvc_command(self.config, self.input, self.input)

    def test_refuses_existing_output(self):
        self.write_wav(self.output)
        with self.assertRaises(FileExistsError):
            build_rvc_command(self.config, self.input, self.output)

    def test_rejects_invalid_configuration(self):
        variants = [
            dict(f0_method="invalid"), dict(index_rate=-.1),
            dict(index_rate=1.1), dict(pitch=13), dict(timeout=0),
        ]
        for override in variants:
            with self.subTest(override=override), self.assertRaises(ValueError):
                RvcOfflineConfig(python=self.runtime, source=self.source,
                                 model=self.model, **override).validate()

    def test_empty_wav_rejected(self):
        with wave.open(str(self.input), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(24000)
            output.writeframes(b"")
        with self.assertRaisesRegex(ValueError, "invalid"):
            build_rvc_command(self.config, self.input, self.output)

    def test_pre_cancel_does_not_launch(self):
        cancelled = threading.Event()
        cancelled.set()
        with patch("satou.voice.rvc_offline.subprocess.Popen") as popen:
            result = convert_offline(self.input, self.output, self.config, cancelled)
        self.assertEqual(result, 0)
        popen.assert_not_called()

    def test_failed_conversion_preserves_original_and_cleans_output(self):
        original_bytes = self.input.read_bytes()

        class FakeProcess:
            returncode = 1
            def poll(self):
                return self.returncode

        def fake_launch(*args, **kwargs):
            self.output.write_bytes(b"partial")
            return FakeProcess()

        with patch("satou.voice.rvc_offline.subprocess.Popen", side_effect=fake_launch):
            with self.assertRaisesRegex(RuntimeError, "exit 1"):
                convert_offline(self.input, self.output, self.config)
        self.assertEqual(self.input.read_bytes(), original_bytes)
        self.assertFalse(self.output.exists())

    def test_windows_rvc_child_forces_utf8_output(self):
        class FakeProcess:
            returncode = 1
            def poll(self):
                return self.returncode

        captured = {}

        def fake_launch(*args, **kwargs):
            captured.update(kwargs)
            return FakeProcess()

        with patch("satou.voice.rvc_offline.subprocess.Popen", side_effect=fake_launch):
            with self.assertRaisesRegex(RuntimeError, "exit 1"):
                convert_offline(self.input, self.output, self.config)
        self.assertEqual(captured["env"]["PYTHONIOENCODING"], "utf-8")
        self.assertEqual(captured["cwd"], str(self.source.resolve()))

    def test_invalid_success_output_is_removed(self):
        class FakeProcess:
            returncode = 0
            def poll(self):
                return self.returncode

        def fake_launch(*args, **kwargs):
            self.output.write_bytes(b"not-a-wav")
            return FakeProcess()

        with patch("satou.voice.rvc_offline.subprocess.Popen", side_effect=fake_launch):
            with self.assertRaises((ValueError, EOFError, wave.Error)):
                convert_offline(self.input, self.output, self.config)
        self.assertFalse(self.output.exists())
        self.assertTrue(self.input.exists())

    def test_successful_conversion_has_valid_wav(self):
        class FakeProcess:
            returncode = 0
            def poll(self):
                return self.returncode

        def fake_launch(*args, **kwargs):
            self.write_wav(self.output)
            return FakeProcess()

        with patch("satou.voice.rvc_offline.subprocess.Popen", side_effect=fake_launch):
            elapsed = convert_offline(self.input, self.output, self.config)
        self.assertGreaterEqual(elapsed, 0)
        self.assertTrue(self.output.exists())


if __name__ == "__main__":
    unittest.main()
