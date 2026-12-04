"""C6.8.1 bounded natural confirmation wording (local personality only)."""
import unittest
from unittest.mock import patch

from satou.core.personality_profiles import Personality
from satou.voice.confirmation_style import review_message, review_display_text


class ReviewStyleTests(unittest.TestCase):
    def test_capri_variations_rotate_without_invoking_llm(self):
        with patch("satou.voice.confirmation_style.load_personality",
                   return_value=Personality()):
            results = {review_message("capri", "uncertain", "Hallo", i)
                       for i in range(8)}
        self.assertGreaterEqual(len(results), 3)

    def test_formal_personality_changes_voice(self):
        formal = Personality(enabled=True, formality=2, humor=0, mischief=0)
        with patch("satou.voice.confirmation_style.load_personality",
                   return_value=formal):
            phrase = review_message("capri", "uncertain", "tes", 0)
        self.assertIn("Saya", phrase)

    def test_empty_speech_has_no_quoted_transcript(self):
        phrase = review_message("capri", "empty", "", 2)
        rendered = review_display_text(phrase, "")
        self.assertEqual(rendered, phrase)

    def test_full_words_are_inline_not_truncated(self):
        transcript = "Halo ini percobaan yang ingin diperiksa."
        rendered = review_display_text("Aku kurang yakin.", transcript)
        self.assertIn(transcript, rendered)
        self.assertTrue(rendered.startswith("Aku kurang yakin."))

    def test_dialogue_and_transcript_stay_in_same_bubble_paragraph(self):
        text = review_display_text("Aku sepertinya salah dengar, benar?", "Belajar Laravel")
        self.assertNotIn("\\n\\n", text)
        self.assertIn("Aku sepertinya salah dengar, benar?", text)
        self.assertIn("Belajar Laravel", text)

    def test_invalid_personality_file_fails_to_defaults(self):
        with patch("satou.voice.confirmation_style.load_personality",
                   side_effect=ValueError):
            message = review_message("capri", "correction", "tes", 0)
        self.assertTrue(message)
        self.assertLess(len(message), 160)


if __name__ == "__main__":
    unittest.main()
