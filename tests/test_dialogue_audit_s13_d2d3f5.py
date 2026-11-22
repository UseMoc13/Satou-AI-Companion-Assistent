"""S13-D2D3F.5: regression corpus from synthetic Qwen output.

No personal conversation data, model calls or filesystem persistence.
"""
import unittest

from satou.evaluation.natural_dialogue import activity_response_violations


PROMPT = "Aku lagi mengerjakan proyek Python."


class DialogueAuditCoverageTests(unittest.TestCase):
    def test_help_offers_previously_missed_by_heuristics(self):
        for reply in (
            "Kalau perlu aku asistimu sambil kamu coding atau ngomongin ide.",
            "Satou di sini siap membantu kapan saja kalau butuh diskusi.",
            "Aku ada buat bantu kapanpun butuh.",
            "Ada yang bisa aku bantu spesifik terkait kodenya?",
            "Nah, kalau perlu bantuan soal kodenya, tinggal kabari.",
        ):
            with self.subTest(reply=reply):
                flags = activity_response_violations(
                    PROMPT, reply, enabled=True)
                self.assertTrue(flags["activity_policy_active"])
                self.assertTrue(flags["unprompted_help_offer"])

    def test_only_clear_personal_assumptions_are_flagged(self):
        for reply in (
            "Kamu pasti butuh banyak kafe dan kopi.",
            "Aku tahu kamu sedang fokus sama proyeknya!",
        ):
            with self.subTest(reply=reply):
                self.assertTrue(activity_response_violations(
                    PROMPT, reply, enabled=True)["unsupported_personal_assumption"])

    def test_neutral_updates_are_not_incorrectly_flagged(self):
        for reply in (
            "Oh, kamu sedang mengerjakan proyek Python ya. Semoga lancar!",
            "Python memang bisa dipakai untuk berbagai proyek.",
            "Oke, selamat melanjutkan proyekmu.",
        ):
            with self.subTest(reply=reply):
                flags = activity_response_violations(
                    PROMPT, reply, enabled=True)
                self.assertTrue(flags["activity_policy_active"])
                self.assertFalse(flags["unprompted_question"])
                self.assertFalse(flags["unprompted_help_offer"])
                self.assertFalse(flags["unsupported_personal_assumption"])

    def test_request_and_opt_out_do_not_receive_activity_audit(self):
        for utterance, enabled in (
            ("Aku lagi mengerjakan proyek Python, bisa bantu?", True),
            ("Aku lagi mengerjakan proyek Python.", False),
            ("Aku lagi mengerjakan proyek rahasia.", True),
        ):
            with self.subTest(utterance=utterance, enabled=enabled):
                flags = activity_response_violations(
                    utterance, "Aku siap membantu. Kamu pasti butuh kopi?",
                    enabled=enabled)
                self.assertFalse(any(flags.values()))


if __name__ == "__main__":
    unittest.main()
