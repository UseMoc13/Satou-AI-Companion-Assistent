"""S6g.0 regression: Faster-Whisper 1.2.1 requires PyAV's metadata_errors kwarg."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest
import wave


class PyAVCompatibilityTests(unittest.TestCase):
    def test_requirements_pin_compatible_pyav(self):
        text = (Path(__file__).resolve().parents[1] / "requirements-voice.txt").read_text(encoding="utf-8")
        self.assertIn("av==18.1.0", text)

    @unittest.skipUnless(importlib.util.find_spec("av"), "PyAV optional dependency not installed")
    def test_av_accepts_metadata_errors_with_local_wav(self):
        import av

        # Exercise the exact open signature used in faster_whisper 1.2.1.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b"\x00\x00" * 1600)
            with av.open(str(path), mode="r", metadata_errors="ignore") as container:
                self.assertTrue(container.streams.audio)


if __name__ == "__main__":
    unittest.main()
