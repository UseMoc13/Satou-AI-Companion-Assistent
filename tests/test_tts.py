"""Offline tests for TTS backend policy (no audio device / model required)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from satou.voice.tts import tts_backend, speak


class TextToSpeechTests(unittest.TestCase):
    def test_default_offline_windows(self):
        self.assertEqual(tts_backend("auto", "", "nt"), "windows")

    def test_default_edge_on_other_os_if_model_missing(self):
        self.assertEqual(tts_backend("auto", "", "posix"), "edge")

    def test_auto_detects_piper_model_and_json(self):
        with tempfile.TemporaryDirectory() as directory:
            voice = Path(directory) / "voice.onnx"
            voice.touch()
            self.assertEqual(tts_backend("auto", voice, "nt"), "windows")
            Path(str(voice) + ".json").touch()
            self.assertEqual(tts_backend("auto", voice, "nt"), "piper")

    def test_explicit_backend_selection(self):
        self.assertEqual(tts_backend("edge", "", "nt"), "edge")
        self.assertEqual(tts_backend("piper", "", "nt"), "piper")
        self.assertEqual(tts_backend("windows", "", "nt"), "windows")

    def test_invalid_backend(self):
        with self.assertRaises(ValueError):
            tts_backend("broken", "")

    def test_cancelled_speech_does_not_start_audio(self):
        from threading import Event
        cancel = Event()
        cancel.set()
        settings = SimpleNamespace(tts_backend="windows", piper_model="")
        self.assertEqual(speak("halo", settings, cancel), "none")


if __name__ == "__main__":
    unittest.main()
