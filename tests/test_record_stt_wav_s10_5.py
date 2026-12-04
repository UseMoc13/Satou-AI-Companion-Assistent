"""Explicit audio capture cannot run without user consent or overwrite files."""
from __future__ import annotations

import io
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from scripts.record_stt_wav_s10_5 import SAMPLE_RATE, record_sample


class RecordSttWavTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target = Path(self.temp.name) / "mic01.wav"

    def test_decline_does_not_start_microphone_or_create_file(self):
        rec = Mock()
        with redirect_stdout(io.StringIO()):
            self.assertFalse(record_sample(
                self.target, recorder=rec, read_line=lambda _: "tidak"
            ))
        rec.rec.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_explicit_capture_stores_wav_and_never_overwrites(self):
        frames = 3 * SAMPLE_RATE
        rec = Mock()
        rec.rec.return_value = SimpleNamespace(tobytes=lambda: b"\x00\x00" * frames)
        with redirect_stdout(io.StringIO()):
            self.assertTrue(record_sample(
                self.target, seconds=3, recorder=rec,
                read_line=lambda _: "REKAM",
            ))
        rec.rec.assert_called_once_with(
            frames, samplerate=SAMPLE_RATE, channels=1, dtype="int16",
        )
        rec.wait.assert_called_once()
        with wave.open(str(self.target), "rb") as wav:
            self.assertEqual(wav.getnchannels(), 1)
            self.assertEqual(wav.getframerate(), SAMPLE_RATE)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertEqual(wav.getnframes(), frames)
        before = self.target.read_bytes()
        with self.assertRaises(ValueError):
            record_sample(self.target, seconds=3, recorder=rec,
                          read_line=lambda _: "REKAM")
        self.assertEqual(before, self.target.read_bytes())
        self.assertEqual(rec.rec.call_count, 1)

    def test_invalid_duration_bad_directory_never_records(self):
        rec = Mock()
        for path, seconds in (
            (self.target, 2),
            (Path("relative.wav"), 5),
            (Path(self.temp.name) / "nested" / "sample.wav", 5),
        ):
            with self.subTest(path=str(path), seconds=seconds):
                with self.assertRaises(ValueError):
                    record_sample(path, seconds=seconds, recorder=rec,
                                  read_line=lambda _: "REKAM")
        rec.rec.assert_not_called()

    def test_missing_audio_bytes_rejected_without_file(self):
        rec = Mock()
        rec.rec.return_value = SimpleNamespace(tobytes=lambda: b"")
        with redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            record_sample(self.target, seconds=3, recorder=rec,
                          read_line=lambda _: "REKAM")
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
