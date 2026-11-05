"""Offline regression tests for speech cleanup and microphone processing."""
import unittest
from types import SimpleNamespace

import numpy as np

from satou.voice.text_cleaner import speech_text
from satou.voice.chunked import split_speech
from satou.voice.audio_quality import prepare_pcm, confidence_score


class SpeechCleanTests(unittest.TestCase):
    def test_emojis_are_not_pronounced(self):
        self.assertEqual(speech_text("Halo! 😂😊 Aku Satou. 🔬✨"), "Halo! Aku Satou.")

    def test_emojis_only_is_empty(self):
        self.assertEqual(speech_text("😂😊✨"), "")

    def test_markdown_and_links(self):
        self.assertEqual(
            speech_text("**Halo** [Satou](https://example.com) 😊"),
            "Halo Satou",
        )

    def test_text_keeps_numbers_and_indonesian(self):
        self.assertEqual(
            speech_text("Tahun 2036, suhu 27°C. 😄"),
            "Tahun 2036, suhu 27°C.",
        )

    def test_split_speech_strips_emoji_too(self):
        chunks = split_speech("Halo 😂! Aku Satou 😊.", max_chars=60)
        self.assertNotIn("😂", " ".join(chunks))
        self.assertNotIn("😊", " ".join(chunks))


class AudioQualityTests(unittest.TestCase):
    def test_empty_pcm(self):
        self.assertEqual(prepare_pcm(b""), (b"", {"rms": 0.0, "peak": 0.0, "gain": 1.0}))

    def test_low_audio_raised_without_clipping(self):
        samples = (np.sin(np.linspace(0, 12, 8000)) * 1000).astype("<i2")
        audio, stats = prepare_pcm(samples.tobytes(), True)
        self.assertEqual(len(audio), len(samples.tobytes()))
        self.assertGreater(stats["gain"], 1)
        self.assertLessEqual(np.max(np.abs(np.frombuffer(audio, dtype="<i2"))), 32767)

    def test_normalization_disabled_preserves_pcm(self):
        samples = (np.ones(1000) * 1000).astype("<i2").tobytes()
        audio, stats = prepare_pcm(samples, False)
        self.assertEqual(audio, samples)
        self.assertEqual(stats["gain"], 1.0)

    def test_odd_bytes_rejected(self):
        with self.assertRaises(ValueError):
            prepare_pcm(b"\x00")

    def test_weighted_confidence(self):
        segments = [
            SimpleNamespace(text="Halo", avg_logprob=-0.5),
            SimpleNamespace(text=" semuanya", avg_logprob=-1.0),
        ]
        score = confidence_score(segments)
        self.assertLess(score, -0.5)
        self.assertGreater(score, -1.0)

    def test_missing_confidence(self):
        self.assertIsNone(confidence_score([SimpleNamespace(text="Halo")]))


if __name__ == "__main__":
    unittest.main()
