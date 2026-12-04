"""Offline tests for incremental sentence/audio pipeline and interruption."""
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace

from satou.voice.live_stream import SentenceAccumulator, speak_token_stream


class FakeVoice:
    def __init__(self):
        self.texts = []

    def synthesize(self, text, path, cancel, speed=1.0):
        self.texts.append(text)
        with wave.open(str(path), "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(22050)
            writer.writeframes(b"\x00\x00" * 80)
        return 0.01


def cfg():
    return SimpleNamespace(tts_chunk_chars=70, piper_speed=1.0, profile=False)


class LiveStreamTests(unittest.TestCase):
    def test_sentence_token_boundaries(self):
        chunks = SentenceAccumulator(70)
        self.assertEqual(chunks.feed("Halo"), [])
        self.assertEqual(chunks.feed(" semuanya. Apa"), ["Halo semuanya."])
        self.assertEqual(chunks.feed(" kabar? Senang"), ["Apa kabar?"])
        self.assertEqual(chunks.finish(), ["Senang"])

    def test_long_sentence_flushes_on_words(self):
        chunks = SentenceAccumulator(40)
        ready = chunks.feed("Satu dua tiga empat lima enam tujuh delapan sembilan sepuluh")
        self.assertTrue(ready)
        self.assertEqual(" ".join(ready + chunks.finish()),
                         "Satu dua tiga empat lima enam tujuh delapan sembilan sepuluh")

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            SentenceAccumulator(4)

    def test_overlaps_tokens_and_audio_preserves_order(self):
        engine = FakeVoice()
        played = []
        first = []
        def play(path, cancel, callback):
            played.append(Path(path).name)
            if callback:
                callback()
            return 0.02
        result = speak_token_stream(
            iter(["Halo ", "teman. ", "Apa kabar? ", "Aku Satou 😊."]),
            cfg(), threading.Event(), lambda: first.append(True),
            engine=engine, player=play,
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["answer"], "Halo teman. Apa kabar? Aku Satou 😊.")
        self.assertGreaterEqual(result["chunks"], 2)
        self.assertEqual(played, sorted(played))
        self.assertEqual(len(first), 1)
        self.assertEqual(engine.texts[-1], "Aku Satou.")  # Emoji removed from spoken audio

    def test_first_sentence_plays_before_next_tokens_arrive(self):
        unlocked = threading.Event()
        engine = FakeVoice()
        def token_source():
            yield "Kalimat pertama sudah siap. "
            if not unlocked.wait(timeout=2.0):
                raise TimeoutError("First audio did not play before second token")
            yield "Kalimat kedua baru dibuat setelah playback."
        def play(path, cancel, callback):
            unlocked.set()
            if callback:
                callback()
            return 0.01
        result = speak_token_stream(
            token_source(), cfg(), threading.Event(),
            engine=engine, player=play,
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["chunks"], 2)
        self.assertTrue(unlocked.is_set())

    def test_esc_stops_remaining_audio(self):
        cancel = threading.Event()
        played = []
        def play(path, event, callback):
            played.append(Path(path).name)
            event.set()
            return 0.01
        result = speak_token_stream(
            iter(["Kalimat pertama. ", "Kalimat kedua. ", "Kalimat ketiga."]),
            cfg(), cancel, engine=FakeVoice(), player=play,
        )
        self.assertEqual(len(played), 1)
        self.assertFalse(result["complete"])

    def test_failure_propagated(self):
        def failed():
            yield "Halo semua. "
            raise ConnectionError("Ollama disconnected")
        with self.assertRaisesRegex(RuntimeError, "Ollama disconnected"):
            speak_token_stream(failed(), cfg(), threading.Event(),
                               engine=FakeVoice(), player=lambda *args: 0.01)

    def test_empty_response_has_no_audio(self):
        engine = FakeVoice()
        result = speak_token_stream(iter([]), cfg(), threading.Event(),
                                    engine=engine, player=lambda *args: 0)
        self.assertEqual(result["answer"], "")
        self.assertEqual(result["chunks"], 0)


if __name__ == "__main__":
    unittest.main()
