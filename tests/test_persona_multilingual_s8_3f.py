"""S8.3-F persona guardrails for explicit English / bilingual voice requests."""
import unittest

from satou.core.persona import system_prompt


class LanguagePersonaTests(unittest.TestCase):
    def test_default_is_indonesian(self):
        prompt = system_prompt("Satou")
        self.assertIn("bahasa default", prompt)
        self.assertIn("bahasa Indonesia", prompt)

    def test_explicit_english_is_not_forbidden(self):
        prompt = system_prompt("Satou")
        self.assertIn("bahasa Inggris", prompt)
        self.assertIn("jawab dalam bahasa yang diminta", prompt)
        self.assertIn("tanpa mengklaim kamu hanya boleh berbahasa Indonesia", prompt)

    def test_multilingual_code_switch_is_allowed(self):
        prompt = system_prompt("Satou")
        self.assertIn("campuran bahasa Indonesia dan Inggris", prompt)
        self.assertIn("gunakan keduanya secara natural", prompt)


if __name__ == "__main__":
    unittest.main()
