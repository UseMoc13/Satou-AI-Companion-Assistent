"""S8.3-F isolated tests for audio continuity without real pygame or ONNX."""
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.supertonic_audio import CoalescingAccumulator, persistent_wav_player
from satou.voice.supertonic_live import speak_supertonic_stream


def settings(**options):
    data = dict(tts_chunk_chars=80, supertonic_min_chunk_chars=35,
                supertonic_reuse_audio_device=False, supertonic_volume_gain=1,
                supertonic_language="auto", language="id", profile=False)
    data.update(options)
    return SimpleNamespace(**data)


def synth(text, lang, path, cfg, cancel):
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(b"\x00\x00" * 100)
    return True


class CoalescingTests(unittest.TestCase):
    def test_small_opening_waits_for_following_sentence(self):
        acc = CoalescingAccumulator(80, 35)
        self.assertEqual(acc.feed("Halo! "), [])
        self.assertEqual(acc.feed("Aku ingin membantu kamu hari ini. "),
                         ["Halo! Aku ingin membantu kamu hari ini."])
        self.assertEqual(acc.finish(), [])

    def test_final_short_phrase_not_lost(self):
        acc = CoalescingAccumulator(80, 35)
        self.assertEqual(acc.feed("Halo! "), [])
        self.assertEqual(acc.finish(), ["Halo!"])

    def test_limit_prevents_oversized_join(self):
        acc = CoalescingAccumulator(50, 30)
        self.assertEqual(acc.feed("Halo! "), [])
        ready = acc.feed("Sekarang kita akan berbicara mengenai sistem. ")
        self.assertTrue(ready)
        self.assertTrue(all(len(item) <= 50 for item in ready))
        self.assertIn("Halo!", " ".join(ready + acc.finish()))

    def test_invalid_minimum_rejected(self):
        for min_chars in (-1, 81):
            with self.subTest(min_chars=min_chars), self.assertRaises(ValueError):
                CoalescingAccumulator(80, min_chars)

    def test_stream_coalesces_short_sentences(self):
        phrases = []
        def recording_synth(text, lang, path, cfg, cancel):
            phrases.append(text)
            return synth(text, lang, path, cfg, cancel)
        result = speak_supertonic_stream(
            iter(["Halo! ", "Aku ingin membantu kamu hari ini."]),
            settings(), threading.Event(), synth=recording_synth,
            player=lambda *a: 0.01,
        )
        self.assertTrue(result["complete"])
        self.assertEqual(phrases, ["Halo! Aku ingin membantu kamu hari ini."])
        self.assertEqual(result["chunks"], 1)

    def test_legacy_default_emits_short_sentence(self):
        acc = CoalescingAccumulator(80, 0)
        self.assertEqual(acc.feed("Halo! "), ["Halo!"])


class MixerSessionTests(unittest.TestCase):
    def test_context_initializes_and_closes_once(self):
        events = []
        class FakeMusic:
            def load(self, p): events.append("load")
            def play(self): events.append("play")
            def get_busy(self): return False
            def stop(self): events.append("stop")
            def unload(self): events.append("unload")
        class FakeMixer:
            music = FakeMusic()
            def init(self): events.append("init")
            def quit(self): events.append("quit")
        class FakePygame:
            mixer = FakeMixer()
            error = Exception
        with patch.dict("sys.modules", {"pygame": FakePygame()}):
            with persistent_wav_player() as play:
                play(Path("a.wav"), threading.Event())
                play(Path("b.wav"), threading.Event())
        self.assertEqual(events.count("init"), 1)
        self.assertEqual(events.count("quit"), 1)
        self.assertEqual(events.count("play"), 2)


if __name__ == "__main__":
    unittest.main()
