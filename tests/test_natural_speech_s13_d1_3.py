"""Offline checks for sentence-first managed streaming."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import wave

from satou.voice.supertonic_audio import TailAwareSentenceAccumulator, CoalescingAccumulator
from satou.voice.supertonic_live import speak_supertonic_stream


def chunks(text, target=145, token_size=1):
    acc = TailAwareSentenceAccumulator(target)
    output = []
    for start in range(0, len(text), token_size):
        output.extend(acc.feed(text[start:start + token_size]))
    return output + acc.finish()


def synth(text, lang, path, cfg, cancel):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"\x00\x00" * 100)
    return True


class NaturalSpeechTests(unittest.TestCase):
    def test_example_keeps_final_word_with_its_sentence(self):
        text = "Python adalah sebuah bahasa pemrograman yang banyak digunakan."
        self.assertEqual(chunks(text, 50), [text])

    def test_short_tail_after_soft_limit_stays_attached(self):
        prefix = " ".join(["Python dapat membantu"] * 7)
        text = prefix + " setiap hari."
        self.assertGreater(len(text), 145)
        self.assertLessEqual(len(text), 185)
        for size in (1, 7, len(text)):
            self.assertEqual(chunks(text, token_size=size), [text])

    def test_long_sentence_reserves_continuation(self):
        text = " ".join(["Python membantu pengguna"] * 15) + " setiap hari."
        parts = chunks(text)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(p) <= 185 for p in parts))
        self.assertGreaterEqual(len(parts[-1].split()), 4)
        self.assertEqual(" ".join(parts), text)

    def test_clause_boundary_preferred_near_target(self):
        clause = " ".join(["Python membantu pengguna"] * 5) + ","
        text = clause + " " + " ".join(["dan mempermudah pekerjaan"] * 6) + "."
        self.assertEqual(chunks(text)[0], clause)

    def test_complete_sentence_released_before_next_sentence(self):
        acc = TailAwareSentenceAccumulator()
        self.assertEqual(acc.feed("Halo, saya Capri. "), ["Halo, saya Capri."])
        self.assertEqual(acc.feed("Senang bertemu kamu."), [])
        self.assertEqual(acc.finish(), ["Senang bertemu kamu."])

    def test_short_reply_and_legacy_unchanged(self):
        self.assertEqual(chunks("Namaku Capri."), ["Namaku Capri."])
        a = CoalescingAccumulator(50, 0)
        b = CoalescingAccumulator(50, 0, tail_aware=True)
        text = "Python adalah sebuah bahasa pemrograman yang banyak digunakan."
        self.assertTrue(a.feed(text))
        self.assertEqual(b.feed(text), [])
        self.assertEqual(b.finish(), [text])

    def test_maximum_target_retains_hard_bound(self):
        text = " ".join(["bahasa pemrograman"] * 60) + "."
        result = chunks(text, 280)
        self.assertTrue(all(len(p) <= 280 for p in result))
        self.assertEqual(" ".join(result), text)

    def test_managed_runtime_synthesizes_example_once(self):
        text = "Python adalah sebuah bahasa pemrograman yang banyak digunakan."
        settings = SimpleNamespace(character_id="capri", tts_chunk_chars=50,
            supertonic_language="id", language="id", supertonic_volume_gain=1.,
            profile=False)
        spoken = []
        def record(phrase, lang, path, cfg, cancel):
            spoken.append(phrase)
            return synth(phrase, lang, path, cfg, cancel)
        with patch("satou.voice.runtime_style.preset_for", return_value=None):
            report = speak_supertonic_stream(iter(text), settings, threading.Event(),
                synth=record, player=lambda *args: 0)
        self.assertTrue(report["complete"])
        self.assertEqual(report["answer"], text)
        self.assertEqual(spoken, [text])
        self.assertEqual(report["chunks"], 1)

    def test_unbroken_word_not_sliced(self):
        self.assertEqual(chunks("x"*290), ["x"*290])
        with self.assertRaises(ValueError):
            chunks("x"*301)


if __name__ == "__main__":
    unittest.main()
