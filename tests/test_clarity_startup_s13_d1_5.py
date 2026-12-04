"""Regression tests for a bounded early opening and scoped clarity workaround."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import wave

from satou.voice.supertonic_audio import CoalescingAccumulator, TailAwareSentenceAccumulator
from satou.voice.supertonic_live import speak_supertonic_stream
from satou.voice.supertonic_pronunciation import pronunciation_text


OPENING = "Python adalah bahasa pemrograman yang mudah dibaca dan dipelajari,"
TAIL = "sehingga banyak orang menggunakannya untuk pengembangan aplikasi dan otomasi."


def drain(text, fast=True, size=1):
    acc = TailAwareSentenceAccumulator(145, fast_opening=fast)
    parts = []
    for start in range(0, len(text), size):
        parts.extend(acc.feed(text[start:start+size]))
    return parts + acc.finish()


class ClarityStartupTests(unittest.TestCase):
    def test_completed_capri_opens_on_a_short_clause_without_waiting_to_coalesce(self):
        opening = "Satu kali membuka aplikasi cuma menguji startup,"
        tail = "sedangkan fitur kritis masih perlu diuji dengan data normal dan kondisi gagal."
        text = opening + " " + tail
        for completed in (False, True):
            acc = CoalescingAccumulator(145, 70, tail_aware=True,
                                        fast_opening=True, completed_reply=completed)
            parts = acc.feed(text) + acc.finish()
            self.assertEqual(" ".join(parts), text)
            self.assertEqual(parts[0], opening if completed else text)

    def test_first_natural_clause_released_before_end(self):
        acc = TailAwareSentenceAccumulator(145, fast_opening=True)
        self.assertEqual(acc.feed(OPENING + " "), [])
        self.assertEqual(acc.feed("sehingga banyak orang menggunakannya untuk pengembangan "), [OPENING])
        self.assertEqual(acc.feed("aplikasi dan otomasi."), [])
        self.assertEqual(acc.finish(), [TAIL])

    def test_no_premature_cut_without_clause(self):
        text = "Python adalah sebuah bahasa pemrograman yang banyak digunakan."
        self.assertEqual(drain(text), [text])

    def test_no_tiny_remainder(self):
        text = OPENING + " terutama oleh pemula."
        self.assertEqual(drain(text), [text])

    def test_fast_opening_once_and_word_preservation(self):
        text = OPENING + " " + TAIL + " " + OPENING + " " + TAIL
        expected = [OPENING, TAIL, OPENING + " " + TAIL]
        for size in (1, 8, len(text)):
            self.assertEqual(drain(text, size=size), expected)
        self.assertEqual(drain(text, fast=False), [OPENING + " " + TAIL]*2)

    def test_identity_expands_only_matching_capri_sentence(self):
        capri = SimpleNamespace(character_id="capri")
        self.assertEqual(pronunciation_text("Namaku Capri.", "id", capri), "Nama saya Capri.")
        self.assertEqual(pronunciation_text("Namaku, Capri.", "id", capri), "Nama saya Capri.")
        for text, lang in (("Namaku Satou.", "id"), ("Namaku Capri.", "en"),
                           ("Namaku Capri. Halo.", "id"), ("Capri.", "id"),
                           ("Nama saya Capri.", "id")):
            self.assertEqual(pronunciation_text(text, lang, capri), text)

    def test_synthesis_formal_but_subtitle_original(self):
        cfg = SimpleNamespace(character_id="capri", tts_chunk_chars=145,
            supertonic_language="id", language="id", supertonic_volume_gain=1.,
            profile=False)
        spoken, shown = [], []
        def synth(text, lang, path, settings, cancel):
            spoken.append(text)
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x01\x00"*2400)
            return True
        def play(path, cancel, callback):
            if callback:
                callback()
        with patch("satou.voice.runtime_style.preset_for", return_value=None):
            report = speak_supertonic_stream(iter(["Namaku Capri."]), cfg,
                threading.Event(), synth=synth, player=play, on_chunk=shown.append)
        self.assertTrue(report["complete"])
        self.assertEqual(report["answer"], "Namaku Capri.")
        self.assertEqual(shown, ["Namaku Capri."])
        self.assertEqual(spoken, ["Nama saya Capri."])


if __name__ == "__main__":
    unittest.main()
