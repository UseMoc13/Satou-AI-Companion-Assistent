"""S8.3 WAV join and opt-in configuration tests; no ONNX download needed."""
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.supertonic_backend import _assemble_wav, configuration, speak_supertonic


class SupertonicBackendTests(unittest.TestCase):
    def test_wav_join(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.wav", "b.wav"):
                with wave.open(str(root / name), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(24000)
                    audio.writeframes(b"\x01\x00" * 100)
            _assemble_wav([root / "a.wav", root / "b.wav"], root / "out.wav", pause_ms=100)
            with wave.open(str(root / "out.wav"), "rb") as audio:
                self.assertEqual(audio.getnframes(), 100 + 2400 + 100)

    def test_config_missing_fails_closed(self):
        with self.assertRaises(ValueError):
            configuration(SimpleNamespace(supertonic_python="", supertonic_source="", supertonic_assets=""))

    def test_cancel_does_not_launch(self):
        cancel = threading.Event()
        cancel.set()
        with patch("satou.voice.supertonic_backend.WORKER.synthesize") as synth:
            speak_supertonic("Halo Satou", SimpleNamespace(supertonic_language="id", language="id"), cancel)
            synth.assert_not_called()


if __name__ == "__main__":
    unittest.main()
