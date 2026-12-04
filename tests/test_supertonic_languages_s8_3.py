"""S8.3 offline language routing. Tests require neither ONNX nor audio devices."""
import unittest
from satou.voice.supertonic_languages import segment_languages


class SupertonicLanguageTests(unittest.TestCase):
    def test_indonesian(self):
        self.assertEqual(segment_languages("Halo, aku bisa bantu hari ini."), [("id", "Halo, aku bisa bantu hari ini.")])

    def test_english(self):
        self.assertEqual(segment_languages("Hello, I can help you today."), [("en", "Hello, I can help you today.")])

    def test_switch_after_comma(self):
        self.assertEqual(segment_languages("Hari ini kita lanjut coding Python, then we can play Hollow Knight."),
                         [("id", "Hari ini kita lanjut coding Python,"), ("en", "then we can play Hollow Knight.")])

    def test_technical_words_do_not_switch(self):
        self.assertEqual(segment_languages("Aku mau coding Python hari ini."), [("id", "Aku mau coding Python hari ini.")])

    def test_forced_mode(self):
        self.assertEqual(segment_languages("Hello, aku Satou.", "na"), [("na", "Hello, aku Satou.")])

    def test_empty(self):
        self.assertEqual(segment_languages("   "), [])

    def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            segment_languages("Halo", "auto-run")


if __name__ == "__main__":
    unittest.main()
