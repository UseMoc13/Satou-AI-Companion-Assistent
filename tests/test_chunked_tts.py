"""Offline Piper v3 chunk pipeline tests (no audio model, mic or pygame)."""
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace

from satou.voice.chunked import split_speech, stream_piper


class FakePiper:
    def __init__(self, fail_at=None):
        self.calls = []
        self.fail_at = fail_at

    def synthesize(self, text, output, cancel, speed=1.0):
        self.calls.append(text)
        if self.fail_at == len(self.calls):
            raise ValueError("synthesis failed")
        with wave.open(str(output), "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(22050)
            writer.writeframes(b"\x00\x00" * 300)
        return 0.01


def config(**kwargs):
    defaults = dict(tts_chunk_chars=48, piper_speed=1.0, profile=False)
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class PiperChunkTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(split_speech(""), [])
        self.assertEqual(split_speech("   "), [])

    def test_sentence_boundaries_and_order(self):
        self.assertEqual(
            split_speech("Halo semuanya. Apa kabar? Baik sekali!", max_chars=40, min_chars=1),
            ["Halo semuanya.", "Apa kabar?", "Baik sekali!"],
        )

    def test_long_text_splits_on_words(self):
        pieces = split_speech(
            "Satu dua tiga empat lima enam tujuh delapan sembilan sepuluh.",
            max_chars=30, min_chars=1,
        )
        self.assertGreater(len(pieces), 1)
        self.assertEqual(" ".join(pieces), "Satu dua tiga empat lima enam tujuh delapan sembilan sepuluh.")
        self.assertTrue(all(len(part) <= 30 for part in pieces))

    def test_markdown_cleaning(self):
        self.assertEqual(
            split_speech("**Halo** [Satou](https://example.com)!", max_chars=80),
            ["Halo Satou!"],
        )

    def test_pipeline_plays_in_order(self):
        engine = FakePiper()
        played = []
        fired = []
        def player(path, cancel, callback):
            self.assertTrue(Path(path).is_file())
            played.append(Path(path).name)
            if callback:
                callback()
            return 0.02

        result = stream_piper(
            "Halo semuanya. Bagaimana kabarmu hari ini? Aku senang bertemu lagi.",
            config(), threading.Event(), lambda: fired.append(True),
            engine=engine, player=player,
        )
        self.assertEqual(result["chunks"], len(played))
        self.assertGreaterEqual(result["chunks"], 2)
        self.assertEqual(played, sorted(played))
        self.assertEqual(len(fired), 1)
        self.assertGreater(result["first_audio"], 0)

    def test_cancel_during_playback_stops_queue(self):
        cancel = threading.Event()
        engine = FakePiper()
        played = []
        def player(path, event, callback):
            played.append(Path(path).name)
            event.set()
            return 0.01
        result = stream_piper(
            "Kalimat pertama yang cukup panjang. Kalimat kedua juga panjang. Kalimat ketiga.",
            config(), cancel, engine=engine, player=player,
        )
        self.assertEqual(len(played), 1)
        self.assertEqual(result["chunks"], 1)

    def test_synthesis_error_is_reported(self):
        with self.assertRaisesRegex(RuntimeError, "Piper chunk synthesis failed"):
            stream_piper(
                "Satu dua tiga empat lima enam tujuh delapan sembilan.",
                config(),
                threading.Event(),
                engine=FakePiper(fail_at=1),
                player=lambda *args: 0.01,
            )

    def test_playback_exception_does_not_deadlock(self):
        cancel = threading.Event()
        with self.assertRaisesRegex(OSError, "Audio device"):
            stream_piper(
                "Kalimat pertama lebih panjang daripada biasa. "
                "Kalimat kedua disintesis berikutnya.",
                config(), cancel,
                engine=FakePiper(),
                player=lambda *_: (_ for _ in ()).throw(OSError("Audio device error")),
            )
        self.assertTrue(cancel.is_set())

    def test_invalid_split_limits(self):
        with self.assertRaises(ValueError):
            split_speech("Halo", max_chars=10)


if __name__ == "__main__":
    unittest.main()
