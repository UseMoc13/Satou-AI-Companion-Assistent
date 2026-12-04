"""S13-D2D3E.2 — deterministic evaluation of conversational help loops.

Flags are diagnostic only. No user memory, model call, or external service.
"""
import unittest

from satou.evaluation.natural_dialogue import analyze_response


class NaturalDialogueGuardEvaluationTests(unittest.TestCase):
    def test_detects_real_local_qwen_help_offer_variants(self):
        samples = (
            "Kalau butuh ide atau ada masalah, aku siap bantu sesuka mungkin.",
            "Jika kamu perlu referensi, aku bisa membantu.",
            "Mau aku bantu cek kalau ada masalah tertentu?",
            "Aku siap bantu kapan saja.",
            "Kalau butuh inspirasi, kabari aku.",
            "Ada tantangan spesifik atau butuh bantuan tertentu untuk proyekmu?",
            "Kalau butuh bantuan coding atau diskusi ide, tanya aku saja.",
        )
        for response in samples:
            with self.subTest(response=response):
                self.assertTrue(
                    analyze_response(response)["generic_help_offer"])

    def test_does_not_mark_simple_acknowledgements_as_help_offer(self):
        for response in (
            "Oke, semoga pengerjaannya lancar.",
            "Aku dengar kamu sedang mengerjakan proyek Python.",
            "Bagian itu menarik untuk dipelajari.",
        ):
            with self.subTest(response=response):
                self.assertFalse(
                    analyze_response(response)["generic_help_offer"])

    def test_detects_repeated_help_offer_from_latest_cooldown(self):
        first = ("Asik saja kalau lagi coding dengan bahasa favoritnya! "
                 "Ada tantangan spesifik sekarang atau butuh bantuan "
                 "tertentu untuk logika proyekmu?")
        second = ("Ah, sedang ngerjain proyek Python nih! Kalau butuh "
                  "bantuan coding atau diskusi ide, tanya aku saja.")
        self.assertTrue(analyze_response(first)["generic_help_offer"])
        self.assertTrue(analyze_response(second)["generic_help_offer"])

    def test_existing_flags_remain_available(self):
        flags = analyze_response("Oke.")
        self.assertIn("question_marks", flags)
        self.assertIn("generic_help_offer", flags)
        self.assertEqual(flags["question_marks"], 0)


if __name__ == "__main__":
    unittest.main()
