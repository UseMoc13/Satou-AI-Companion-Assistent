"""S13-D2D3F.2: policy compliance metrics are diagnostic, not filters."""
import unittest

from satou.evaluation.natural_dialogue import activity_response_violations


class ActivityResponseQualityTests(unittest.TestCase):
    def test_detects_unprompted_questions_and_help_offers(self):
        message = "Aku sedang mengerjakan proyek Python."
        for reply in (
            "Ada yang perlu dibantu atau sekadar berbagi progress?",
            "Ada yang bisa aku bantu saat coding?",
            "Mau aku bantu debugging?",
            "Kalau butuh bantuan coding, kabari aku.",
        ):
            with self.subTest(reply=reply):
                flags = activity_response_violations(
                    message, reply, enabled=True)
                self.assertTrue(flags["activity_policy_active"])
                self.assertTrue(flags["unprompted_help_offer"])
        flags = activity_response_violations(
            message, "Ada yang perlu dibantu?", enabled=True)
        self.assertTrue(flags["unprompted_question"])

    def test_simple_acknowledgement_has_no_violation(self):
        flags = activity_response_violations(
            "Aku sedang mengerjakan proyek Python.",
            "Oh, lagi mengerjakan proyek Python ya. Semoga lancar!",
            enabled=True)
        self.assertTrue(flags["activity_policy_active"])
        self.assertFalse(flags["unprompted_question"])
        self.assertFalse(flags["unprompted_help_offer"])

    def test_explicit_help_and_questions_are_not_flagged(self):
        for utterance in (
            "Aku sedang mengerjakan proyek Python, bisa bantu?",
            "Bagaimana cara memperbaiki error Python?",
        ):
            with self.subTest(utterance=utterance):
                flags = activity_response_violations(
                    utterance, "Ada bagian yang bisa aku bantu?",
                    enabled=True)
                self.assertFalse(flags["activity_policy_active"])
                self.assertFalse(flags["unprompted_question"])
                self.assertFalse(flags["unprompted_help_offer"])

    def test_opt_out_and_private_are_not_flagged(self):
        for utterance, enabled in (
            ("Aku sedang mengerjakan proyek Python.", False),
            ("Aku sedang mengerjakan proyek rahasia.", True),
        ):
            with self.subTest(utterance=utterance, enabled=enabled):
                flags = activity_response_violations(
                    utterance, "Ada yang perlu dibantu?", enabled=enabled)
                self.assertFalse(any(flags.values()))

    def test_questions_without_offer_are_distinct(self):
        flags = activity_response_violations(
            "Aku sedang belajar Python.",
            "Kamu sedang belajar bagian apa?", enabled=True)
        self.assertTrue(flags["activity_policy_active"])
        self.assertTrue(flags["unprompted_question"])
        self.assertFalse(flags["unprompted_help_offer"])


if __name__ == "__main__":
    unittest.main()
