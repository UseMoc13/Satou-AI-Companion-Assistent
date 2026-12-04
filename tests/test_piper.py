"""Offline Piper backend tests: no real ONNX model or audio device required."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.piper_backend import PiperEngine


class FakeVoice:
    load_calls = 0

    @classmethod
    def load(cls, path, use_cuda=False):
        cls.load_calls += 1
        assert use_cuda is False
        return cls()

    def synthesize_wav(self, text, writer, syn_config=None):
        assert text
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(22050)
        writer.writeframes(b"\x00\x00" * 200)


class FakeConfig:
    def __init__(self, length_scale):
        self.length_scale = length_scale


class PiperEngineTests(unittest.TestCase):
    def make_model(self, directory):
        model = Path(directory) / "test.onnx"
        model.write_bytes(b"dummy")
        Path(str(model) + ".json").write_text("{}")
        return model

    def test_missing_config_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "test.onnx"
            model.touch()
            with self.assertRaises(FileNotFoundError):
                PiperEngine.validate_model(model)

    def test_model_cached_between_utterances(self):
        with tempfile.TemporaryDirectory() as d:
            model = self.make_model(d)
            FakeVoice.load_calls = 0
            with patch.dict("sys.modules", {"piper": SimpleNamespace(PiperVoice=FakeVoice, SynthesisConfig=FakeConfig)}):
                engine = PiperEngine()
                self.assertGreaterEqual(engine.load(model), 0)
                self.assertEqual(engine.load(model), 0)
                output = Path(d) / "speech.wav"
                elapsed = engine.synthesize("Halo dari Satou", output, threading.Event())
                self.assertGreaterEqual(elapsed, 0)
                self.assertGreater(output.stat().st_size, 44)
                self.assertEqual(FakeVoice.load_calls, 1)

    def test_speed_range(self):
        engine = PiperEngine()
        with self.assertRaises(ValueError):
            engine.synthesize("Halo", Path("unused.wav"), threading.Event(), speed=0.4)

    def test_cancel_does_not_synthesize(self):
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(
            PiperEngine().synthesize("Halo", Path("unused.wav"), cancel),
            0,
        )


if __name__ == "__main__":
    unittest.main()
