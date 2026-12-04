"""Regression tests for conservative STT correction and persona behavior."""
import unittest
from satou.voice.transcript_correction import normalize_transcript
from satou.core.persona import system_prompt


class TranscriptCorrectionTests(unittest.TestCase):
    def test_known_misheard_phrase(self):
        self.assertEqual(
            normalize_transcript("para kanalkan dirimu."),
            ("perkenalkan dirimu.", True),
        )

    def test_case_and_punctuation(self):
        self.assertEqual(
            normalize_transcript("Para kanalkan dirimu!"),
            ("Perkenalkan dirimu!", True),
        )

    def test_no_general_guesswork(self):
        self.assertEqual(
            normalize_transcript("para kanalkan lagu itu"),
            ("para kanalkan lagu itu", False),
        )
        self.assertEqual(
            normalize_transcript("perkenalkan dirimu"),
            ("perkenalkan dirimu", False),
        )

    def test_correction_can_be_disabled(self):
        self.assertEqual(
            normalize_transcript("para kanalkan dirimu", enabled=False),
            ("para kanalkan dirimu", False),
        )

    def test_persona_speech_concise(self):
        prompt = system_prompt("Satou")
        self.assertIn('sapaan singkat seperti "Halo"', prompt)
        self.assertIn("Jangan mencampurkan salam", prompt)


if __name__ == "__main__":
    unittest.main()
