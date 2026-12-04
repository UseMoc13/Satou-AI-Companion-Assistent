"""S8.3-D: loudness gain and portable Supertonic paths; no ONNX needed."""
from array import array
from pathlib import Path
import sys
import tempfile
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.supertonic_backend import _boost_wav, configuration


def write_wav(path, amplitude=5000):
    pcm = array("h", [0, amplitude, -amplitude, amplitude // 2] * 100)
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(pcm.tobytes())


def read_peak(path):
    with wave.open(str(path), "rb") as f:
        assert f.getframerate() == 24000
        pcm = array("h")
        pcm.frombytes(f.readframes(f.getnframes()))
    if sys.byteorder != "little":
        pcm.byteswap()
    return max(abs(v) for v in pcm)


class SupertonicVolumeTests(unittest.TestCase):
    def test_gain_increases_peak_without_changing_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            write_wav(path, amplitude=5000)
            actual = _boost_wav(path, 1.5)
            self.assertAlmostEqual(actual, 1.5)
            self.assertEqual(read_peak(path), 7500)
            with wave.open(str(path), "rb") as audio:
                self.assertEqual(audio.getnframes(), 400)

    def test_peak_is_limited(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            write_wav(path, amplitude=28000)
            actual = _boost_wav(path, 3.0)
            self.assertLess(actual, 3.0)
            self.assertLessEqual(read_peak(path), round(.95 * 32767) + 1)

    def test_invalid_gain_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            write_wav(path)
            for gain in (-1, 0, .5, 3.1):
                with self.subTest(gain=gain), self.assertRaises(ValueError):
                    _boost_wav(path, gain)

    def test_default_gain_preserves_original_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            write_wav(path)
            original = path.read_bytes()
            self.assertEqual(_boost_wav(path, 1), 1)
            self.assertEqual(path.read_bytes(), original)

    def test_portable_relative_configuration_resolves_project_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "env" / "Scripts").mkdir(parents=True)
            (root / "env" / "Scripts" / "python.exe").touch()
            (root / "models" / "runtime" / "py").mkdir(parents=True)
            (root / "models" / "runtime" / "py" / "helper.py").touch()
            (root / "models" / "assets" / "voice_styles").mkdir(parents=True)
            (root / "models" / "assets" / "voice_styles" / "F1.json").touch()
            onnx = root / "models" / "assets" / "onnx"
            onnx.mkdir()
            from satou.voice.supertonic_backend import REQUIRED_ONNX
            for filename in REQUIRED_ONNX:
                (onnx / filename).touch()
            settings = SimpleNamespace(supertonic_python="env/Scripts/python.exe",
                                      supertonic_source="models/runtime",
                                      supertonic_assets="models/assets", supertonic_voice="F1")
            with patch("satou.settings.ROOT", root):
                p, s, a, voice = configuration(settings)
            self.assertEqual(p, (root / "env/Scripts/python.exe").resolve())
            self.assertEqual(s, (root / "models/runtime").resolve())
            self.assertEqual(a, (root / "models/assets").resolve())
            self.assertEqual(voice, "F1")


if __name__ == "__main__":
    unittest.main()
