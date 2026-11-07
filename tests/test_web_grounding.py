"""v5.4.2 regression tests: source conflicts and explicit consent for web."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import main
from satou.core.assistant import Assistant
from satou.tools.web_grounding import guard_research_answer, should_offer_web_search
from satou.tools.web_search import SearchResult


SOURCES = [
    SearchResult("Silksong release", "https://example.org/release",
                 "Hollow Knight: Silksong launches worldwide September 4, 2025."),
    SearchResult("DLC speculation", "https://example.org/dlc",
                 "Players discuss the game and possible future content."),
]


class ResearchGroundingTests(unittest.TestCase):
    def test_current_release_question_offers_search(self):
        for question in (
            "Tanggal rilis Hollow Knight Silksong DLC terbaru",
            "Tanggal rilis Silksong menurut search google",
            "Berita game terkini",
        ):
            with self.subTest(question=question):
                self.assertTrue(should_offer_web_search(question))

    def test_normal_conversation_does_not_require_search(self):
        for question in ("Halo!", "Apa nama saya?", "Jelaskan fotosintesis"):
            self.assertFalse(should_offer_web_search(question))

    def test_bad_release_denial_is_replaced_by_source_evidence(self):
        bad = "Belum ada tanggal rilis resmi, masih dalam pengembangan."
        corrected = guard_research_answer("Tanggal rilis Silksong?", SOURCES, bad)
        self.assertIn("September 4, 2025", corrected)
        self.assertIn("https://example.org/release", corrected)
        self.assertNotIn("masih dalam pengembangan", corrected)

    def test_unsupported_date_year_is_not_repeated(self):
        bad = "Silksong rilis sekitar 2036 atau 2037."
        corrected = guard_research_answer("Tanggal rilis Silksong?", SOURCES, bad)
        self.assertNotIn("2036", corrected)
        self.assertIn("2025", corrected)

    def test_dlc_distinguished_from_game_launch(self):
        bad = "Belum ada tanggal rilis Silksong."
        answer = guard_research_answer(
            "Tanggal rilis DLC Silksong terbaru?", SOURCES, bad
        )
        self.assertIn("tidak cukup untuk memastikan tanggal rilis DLC", answer)
        self.assertIn("September 4, 2025", answer)

    def test_grounded_and_unrelated_answers_left_intact(self):
        correct = "Silksong dirilis pada 4 September 2025 [1]."
        self.assertEqual(
            guard_research_answer("Tanggal rilis Silksong?", SOURCES, correct),
            correct,
        )
        self.assertEqual(
            guard_research_answer("Rekomendasikan game", SOURCES, "Jawaban"),
            "Jawaban",
        )

    def test_no_dated_evidence_does_not_fabricate_date(self):
        results = [SearchResult("News", "https://example.org/", "No details")]
        self.assertEqual(
            guard_research_answer("Tanggal rilis game?", results, "Belum ada informasi."),
            "Belum ada informasi.",
        )

    def test_dangling_conclusion_is_removed(self):
        response = "Game sudah dirilis [1].\\n\\n**Kesimpulan:**"
        self.assertEqual(
            guard_research_answer("Tanggal rilis Silksong?", SOURCES, response),
            "Game sudah dirilis [1].",
        )

    def test_dlc_question_without_dlc_answer_gets_qualified(self):
        response = (
            "Silksong dirilis tanggal 4 September 2025 [1]. "
            "Ini adalah tanggal pasti."
        )
        fixed = guard_research_answer(
            "Tanggal rilis DLC Silksong terbaru?", SOURCES, response
        )
        self.assertIn("tidak cukup untuk memastikan tanggal rilis DLC", fixed)
        self.assertIn("September 4, 2025", fixed)

    def test_cli_normal_query_suggests_research_without_calling_llm(self):
        settings = SimpleNamespace(
            web_search_mode="manual", workspace=Path(tempfile.gettempdir()),
            name="Satou",
        )
        fake = Mock()
        fake.settings = settings
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=settings), \
             patch("satou.cli.Assistant", return_value=fake), \
             patch("sys.argv", ["satou"]), \
             patch("builtins.input", side_effect=[
                 "Tanggal rilis Silksong terbaru", "/exit"
             ]), redirect_stdout(output):
            main()
        self.assertIn("/research Tanggal rilis Silksong terbaru", output.getvalue())
        fake.reply.assert_not_called()

    def test_research_prompt_prioritizes_fresh_evidence_over_prior_ai_text(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            name="Satou", companion_memory=False, conversation_log=False,
            chat_model="qwen3.5:2b", num_ctx=4096, max_tokens=128,
            keep_alive="30m",
        )
        ai.memory = Mock()
        ai.memory.search.return_value = []
        ai.local = Mock()
        ai.local.chat.return_value = "Belum ada tanggal rilis resmi."
        ai.history = [
            {"role": "user", "content": "Tanggal rilis Silksong?"},
            {"role": "assistant", "content": "Diumumkan tahun 2036 (halusinasi)."},
        ]
        answer = ai.reply_with_web("Tanggal rilis Silksong?", SOURCES)
        messages = ai.local.chat.call_args.args[1]
        self.assertIn("September 4, 2025", messages[2]["content"])
        self.assertNotIn(
            "Diumumkan tahun 2036",
            "\n".join(str(message["content"]) for message in messages),
        )
        self.assertIn("September 4, 2025", answer)


if __name__ == "__main__":
    unittest.main()
