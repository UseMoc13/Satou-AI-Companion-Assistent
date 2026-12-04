"""S10.5-D1.2: real English reference phrase and valid small-sample p95."""
from __future__ import annotations

import unittest

from satou.tools.natural_screen_intent import natural_screen_query
from satou.tools.local_screen_intent import explicit_user_label
from satou.tools.structured_router_s10 import route_candidate
from satou.voice.intent_clarity_s10 import needs_screen_target_review
from scripts.benchmark_stt_audio_s10_5 import _percentile
from scripts.benchmark_stt_intents_s10_5 import evaluate_pairs


class EnglishScreenReferenceTests(unittest.TestCase):
    def test_actual_mic_02_reference_has_correct_literal_target(self):
        spoken = "Find text errors on the screen"
        self.assertEqual(route_candidate(spoken), "screen")
        self.assertEqual(natural_screen_query(spoken), "errors")
        self.assertEqual(explicit_user_label(spoken), "errors")
        self.assertFalse(needs_screen_target_review(spoken))

    def test_english_window_and_legacy_indonesian_location(self):
        cases = [
            ("Find text Save in the window", "Save"),
            ("Find text Save on screen", "Save"),
            ("Cari teks Error di layar", "Error"),
            ("Find text Permission denied on the screen", "Permission denied"),
        ]
        for spoken, expected in cases:
            with self.subTest(spoken=spoken):
                self.assertEqual(natural_screen_query(spoken), expected)
                self.assertEqual(route_candidate(spoken), "screen")

    def test_english_target_not_overshadowed_by_location(self):
        report = evaluate_pairs([{
            "id": "mic-02", "language": "en",
            "reference": "Find text errors on the screen",
            "hypothesis": "Find text errors on screen",
        }])
        self.assertEqual(report["gate_changes"], 0)
        self.assertEqual(report["named_target_drift"], 0)

    def test_dangerous_compound_not_parsed_or_routed(self):
        text = "Find text errors on the screen and delete the file"
        self.assertIsNone(natural_screen_query(text))
        self.assertIsNone(explicit_user_label(text))
        self.assertIsNone(route_candidate(text))

    def test_p95_two_samples_is_upper_value_not_lower(self):
        self.assertEqual(_percentile([6970.985, 5251.695], 0.95), 6970.985)
        self.assertEqual(_percentile([2922.807, 2953.449], 0.95), 2953.449)
        self.assertEqual(_percentile([3839.775], 0.95), 3839.775)
        self.assertIsNone(_percentile([], 0.95))
        with self.assertRaises(ValueError):
            _percentile([1.0, 2.0], 1.5)


if __name__ == "__main__":
    unittest.main()
