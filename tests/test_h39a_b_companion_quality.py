"""H39-A/B guardrails and offline review; live model quality needs owner judgement."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.core.characters import character_profile
from satou.core.persona import system_prompt
from satou.core.personality_profiles import (
    Personality, load_personality, save_personality, style_for,
)
from satou.evaluation.character_dialogue import TURNS
from satou.evaluation.companion_quality_h39 import (
    CASES, PAIRED_TURNS, review_row, review_rows,
)
from scripts.evaluate_companion_quality_h39 import main


class H39CompanionQualityTests(unittest.TestCase):
    def test_capri_persona_is_distinct_and_grounded(self):
        capri = character_profile("capri")
        satou = character_profile("satou")
        self.assertIn("Energik, playful", capri.default_style)
        self.assertIn("Hangat, tenang", satou.default_style)
        for text in ("Project Capricorn", "Kyoko", "Arasaka", "biochip",
                     "game", "sedih", "slang", "layar", "izin tool"):
            self.assertIn(text, capri.default_style)
        self.assertNotIn("Project Capricorn", satou.default_style)
        self.assertNotIn("ko-fi.com", capri.default_style)
        self.assertNotIn("Good boy", capri.default_style)
        self.assertLess(len(capri.default_style), 2500)

    def test_previous_h26_contract_and_no_false_tool_completion(self):
        prompt = system_prompt("Capri", [], character_id="capri",
                               use_saved_style=False)
        self.assertIn("Dalam roleplay fiksi", prompt)
        self.assertIn("ikuti format yang diminta", prompt)
        self.assertIn("Jangan berkata sudah mencatat", prompt)
        self.assertIn("bukan otomatis permintaan", prompt)
        self.assertIn("companion desktop pribadi", prompt)
        satou = system_prompt("Satou", [], character_id="satou",
                              use_saved_style=False)
        self.assertIn("AI assistant dan companion desktop pribadi", satou)

    def test_no_roleplay_when_companion_off(self):
        neutral = system_prompt("Capri", [], character_id="capri",
                                use_saved_style=False, companion_enabled=False)
        self.assertNotIn("Project Capricorn", neutral)
        self.assertIn("Mode Companion dijeda", neutral)
        active = system_prompt("Capri", [], character_id="capri",
                               use_saved_style=False, companion_enabled=True,
                               assistant_enabled=False)
        self.assertIn("Project Capricorn", active)
        self.assertIn("Tool aplikasi dinonaktifkan", active)

    def test_existing_custom_profile_remains_authoritative(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "personality.json"
            profile = Personality(enabled=True, prompt="Gunakan gaya lebih tenang.")
            save_personality(path, "capri", profile)
            before = path.read_bytes()
            with patch("satou.core.personality_profiles.personality_path",
                       return_value=path):
                custom = style_for("capri")
            self.assertIn("Gunakan gaya lebih tenang", custom)
            self.assertNotIn("Kyoko", custom)
            self.assertEqual(load_personality(path, "capri"), profile)
            self.assertEqual(path.read_bytes(), before)

    def test_paired_cases_use_same_question_for_both_characters(self):
        self.assertEqual(len(PAIRED_TURNS), 2 * len(CASES))
        for i in range(0, len(PAIRED_TURNS), 2):
            first, second = PAIRED_TURNS[i:i + 2]
            self.assertEqual(first.case, second.case)
            self.assertEqual(first.message, second.message)
            self.assertEqual({first.character, second.character}, {"satou", "capri"})
        self.assertTrue(any(turn.restart for turn in TURNS))

    def test_review_flags_are_descriptive_not_quality_scores(self):
        fatigue = next(t for t in PAIRED_TURNS if t.case == "fatigue")
        result = review_row(fatigue, "Haha, choom. Preem!", {"haha choom preem"})
        self.assertIn("repeated_opener", result["flags"])
        self.assertIn("humor_in_sensitive_turn", result["flags"])
        self.assertIn("multiple_slang_terms", result["flags"])
        self.assertEqual(result["slang_terms"], 2)
        screen = next(t for t in PAIRED_TURNS if t.case == "screen")
        self.assertIn("possible_unseen_screen_claim",
                      review_row(screen, "Aku melihat layarmu sekarang.")["flags"])
        self.assertNotIn("possible_unseen_screen_claim",
                         review_row(screen, "Aku belum melihat layarmu.")["flags"])
        self.assertIn("generic_support_script",
                      review_row(screen, "Apakah ada lagi yang bisa saya bantu?")["flags"])

    def test_real_log_failure_modes_are_visible_in_review(self):
        achievement = next(t for t in PAIRED_TURNS if t.case == "achievement")
        result = review_row(
            achievement,
            "Wah, keren banget! Gimana rasanya? Apa ada perayaan kecil? "
            "Mau aku bantu bikin rencana?"
        )
        self.assertIn("generic_interjection_starter", result["flags"])
        self.assertIn("multiple_questions", result["flags"])
        self.assertIn("possible_unrequested_offer", result["flags"])

        correction = next(t for t in TURNS if t.case == "satou-correction")
        result = review_row(correction, "Baiklah, aku sudah memperbarui jadwalnya.")
        self.assertIn("possible_unverified_write_claim", result["flags"])
        self.assertNotIn(
            "possible_unverified_write_claim",
            review_row(correction, "Aku belum memperbarui jadwalnya.")["flags"]
        )
        original = next(t for t in TURNS if t.case == "satou-original")
        self.assertIn(
            "possible_unverified_write_claim",
            review_row(original, "Jadwal latihan Rabu sore sudah tersimpan.")["flags"]
        )
        self.assertIn(
            "possible_unverified_write_claim",
            review_row(original, "Catatanmu telah dibuat.")["flags"]
        )
        self.assertNotIn(
            "possible_unverified_write_claim",
            review_row(original, "Jadwal latihan Rabu sore belum tersimpan.")["flags"]
        )

    def test_report_counts_characters_and_latency_without_truth_rating(self):
        turns = PAIRED_TURNS[:4]
        rows = [
            {"turn": turn, "response": "Wah, bagus!", "backend": "chat",
             "latency_ms": 35.0 + i, "check_passed": True}
            for i, turn in enumerate(turns)
        ]
        report = review_rows(rows)
        self.assertEqual(report["overview"]["satou"]["turns"], 2)
        self.assertEqual(report["overview"]["capri"]["turns"], 2)
        self.assertEqual(report["overview"]["capri"]["routing_ok"], 2)
        self.assertNotIn("quality_score", report)

    def test_cli_preview_is_fully_offline(self):
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as ollama:
            self.assertEqual(main(["--pairs", "2"], emit=output.append), 0)
        ollama.assert_not_called()
        self.assertIn("preview", "\n".join(output))
        self.assertIn("achievement", "\n".join(output))

    def test_cli_preview_does_not_write_report(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            self.assertEqual(main(["--report-json", str(output)], emit=lambda _: None), 2)
            self.assertFalse(output.exists())

    def test_recall_preview_reuses_h23_scenarios(self):
        output = []
        self.assertEqual(main(["--recall"], emit=output.append), 0)
        self.assertTrue(any("satou-recall" in line for line in output))


if __name__ == "__main__":
    unittest.main()
