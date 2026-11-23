"""S8.3-C: progressive playback and startup preload without loading ONNX."""
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.supertonic_backend import speak_supertonic, warmup_supertonic


def create_wav(path):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(b"\\x01\\x00" * 800)


class SupertonicLatencyTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(supertonic_language="auto", language="id",
                                        supertonic_progressive=True, profile=False)

    def test_progressive_plays_each_segment(self):
        produced = []
        played = []
        def synth(text, lang, path, settings, cancel):
            create_wav(path)
            produced.append(lang)
            return True
        def play(path, cancel, callback):
            self.assertTrue(Path(path).is_file())
            played.append(len(produced))
            if callback:
                callback()
            return 0.1
        events = []
        with patch("satou.voice.supertonic_backend.WORKER.synthesize", side_effect=synth):
            speak_supertonic("Hari ini kita lanjut coding Python, then we can play Hollow Knight.",
                            self.settings, threading.Event(),
                            on_speaking=lambda: events.append(True), player=play)
        self.assertEqual(produced, ["id", "en"])
        self.assertEqual(played, [1, 2])
        self.assertEqual(events, [True])

    def test_original_merged_mode_preserved(self):
        from dataclasses import replace
        self.settings.supertonic_progressive = False
        calls = []
        def synth(text, lang, path, settings, cancel):
            create_wav(path)
            return True
        def play(path, cancel, callback):
            calls.append(Path(path).name)
            return 0.1
        with patch("satou.voice.supertonic_backend.WORKER.synthesize", side_effect=synth):
            speak_supertonic("Hari ini kita lanjut coding Python, then we can play Hollow Knight.",
                            self.settings, threading.Event(), player=play)
        self.assertEqual(calls, ["speech.wav"])

    def test_progressive_cancel_stops_next_synthesis(self):
        cancel = threading.Event()
        calls = []
        def synth(text, lang, path, settings, event):
            calls.append(lang)
            create_wav(path)
            return True
        def play(path, event, callback):
            cancel.set()
            return 0.1
        with patch("satou.voice.supertonic_backend.WORKER.synthesize", side_effect=synth):
            speak_supertonic("Hari ini kita lanjut coding Python, then we can play Hollow Knight.",
                            self.settings, cancel, player=play)
        self.assertEqual(calls, ["id"])

    def test_preload_reuses_worker_start(self):
        with patch("satou.voice.supertonic_backend.WORKER._start") as start:
            t = warmup_supertonic(SimpleNamespace(supertonic_timeout=90))
        self.assertGreaterEqual(t, 0)
        start.assert_called_once()


if __name__ == "__main__":
    unittest.main()
