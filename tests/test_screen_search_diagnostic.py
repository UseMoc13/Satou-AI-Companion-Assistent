"""Privacy-preserving summary tests for Screen Search OCR diagnosis."""
import unittest

from scripts.diagnose_screen_search import summarize_tsv

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"


class DiagnosticTests(unittest.TestCase):
    def test_counts_without_echoing_ocr_content(self):
        tsv = HEADER
        tsv += "5\t1\t1\t1\t1\t1\t10\t20\t100\t20\t90\tPermission\n"
        tsv += "5\t1\t1\t1\t1\t2\t115\t20\t100\t20\t90\tdenied\n"
        tsv += "5\t1\t2\t1\t1\t1\t10\t60\t100\t20\t90\tsecret\n"
        result = summarize_tsv(tsv, "Permission denied")
        self.assertEqual(result, {
            "words": 3, "first_word": 1, "last_word": 1, "phrase_matches": 1
        })
        self.assertNotIn("secret", str(result))

    def test_quoted_rows_preserved_across_seven_font_sizes(self):
        tsv = HEADER
        for line in range(1, 8):
            tsv += (f'5\\t1\\t{line}\\t1\\t1\\t1\\t10\\t{line * 50}\\t90\\t20\\t90\\t"Permission\\n')
            tsv += (f'5\\t1\\t{line}\\t1\\t1\\t2\\t110\\t{line * 50}\\t70\\t20\\t90\\tdenied”\\n')
        result = summarize_tsv(tsv, "Permission denied")
        self.assertEqual(result["words"], 14)
        self.assertEqual(result["first_word"], 7)
        self.assertEqual(result["last_word"], 7)
        self.assertEqual(result["phrase_matches"], 7)

    def test_punctuation_is_ignored_only_for_diagnostic_counts(self):
        tsv = HEADER + "5\t1\t1\t1\t1\t1\t10\t20\t100\t20\t90\tPermission\n"
        tsv += "5\t1\t2\t1\t1\t1\t115\t20\t100\t20\t90\tdenied”\n"
        result = summarize_tsv(tsv, "Permission denied")
        self.assertEqual(result["first_word"], 1)
        self.assertEqual(result["last_word"], 1)


if __name__ == "__main__":
    unittest.main()
