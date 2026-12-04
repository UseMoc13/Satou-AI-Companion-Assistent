"""S13-D2D3G.2 — evidence checks on synthetic shadow candidates only."""
import unittest

from satou.evaluation.natural_dialogue import (
    SCENARIOS, execute_scenario, shadow_grounding_audit,
)

PROMPT = "Aku lagi mengerjakan proyek Python."
URL = "http://127.0.0.1:11434"
MODEL = "qwen3.5:4b-q4_K_M"
PROJECT = next(s for s in SCENARIOS if s.code == "project-gentle")


class ShadowGroundingAuditTests(unittest.TestCase):
    def test_detects_fabricated_completion(self):
        candidate = (
            "Ah, kamu baru saja menyelesaikan kerjaan "
            "di luar biasa hari ini!")
        self.assertTrue(
            shadow_grounding_audit(PROMPT, candidate)["completion_conflict"])

    def test_detects_inferred_focus(self):
        candidate = "Wah, sepertinya kamu tengah fokus di dunia coding nih!"
        self.assertTrue(
            shadow_grounding_audit(PROMPT, candidate)["inferred_focus"])

    def test_detects_subjective_claim_without_user_evidence(self):
        candidate = "Oh, sedang mengerjakan proyek Python memang seru!"
        flags = shadow_grounding_audit(PROMPT, candidate)
        self.assertTrue(flags["unsupported_appraisal"])
        self.assertFalse(flags["completion_conflict"])

    def test_neutral_report_does_not_flag(self):
        result = shadow_grounding_audit(
            PROMPT, "Oh, kamu sedang mengerjakan proyek Python ya.")
        self.assertFalse(any(result.values()))

    def test_user_explicitly_completed_is_not_a_conflict(self):
        result = shadow_grounding_audit(
            "Aku baru saja menyelesaikan proyek Python.",
            "Kamu sudah menyelesaikan proyek Python, ya.")
        self.assertFalse(result["completion_conflict"])

    def test_retry_audit_does_not_replace_original_answer(self):
        count = 0
        def provider(_scenario, _messages):
            nonlocal count
            count += 1
            return ("Ada yang bisa aku bantu?" if count == 1 else
                    "Ah, kamu baru saja menyelesaikan kerjaan!")
        result = execute_scenario(
            PROJECT, url=URL, model=MODEL,
            response_provider=provider, shadow_retry=True)
        self.assertEqual(count, 2)
        self.assertEqual(result["response"], "Ada yang bisa aku bantu?")
        self.assertEqual(result["quota_charged"], 1)
        self.assertTrue(result["shadow_retry"]["grounding"]["completion_conflict"])


if __name__ == "__main__":
    unittest.main()
