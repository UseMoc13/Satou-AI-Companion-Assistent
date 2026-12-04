"""v5.7.4 live-log regressions: colloquial intro and banner source grounding."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.tools.game_intro import game_intro_reply
from satou.tools.web_router import needs_web_search
from satou.tools.web_schedule import banner_schedule_reply
from satou.tools.web_search import SearchResult


WIKI = SearchResult(
    "Upcoming headhunting banners - Arknights Terra Wiki",
    "https://arknights.wiki.gg/wiki/Headhunting/Banners/Upcoming",
    "| [Standard Headhunting] Joint Operation #24 CN Joint Operation 24 banner.png "
    "CN date: 2026/11/15 – 2026/11/29 | Only the following 6★ and 5★ Operators "
    "will appear in a pull on this banner. Lin Ch'en the Dawnstreak Reed the "
    "Flame Shadow Closure Wulfenite Pedro Vendela Nowell Fang the Fire-Sharpened "
    "Poncirus | [...] | [Standard Headhunting] Stronghold Headhunting CN "
    "Stronghold Headhunting banner.png CN date: 2026/11/08 – 2026/12/02 | "
    "Only the following 6★ will appear in a pull on this banner. "
    "Młynar Stainless Ulpianus Mon3tr Thorns the Lodestar"
)
NO_DATES = SearchResult(
    "Arknights banner commentary",
    "https://example.org/arknights",
    "The next banner may be released later; no confirmed date."
)


class ColloquialGameIntroTests(unittest.TestCase):
    def test_kau_tau_is_recognized(self):
        text = game_intro_reply("apa kau tau game Arknights")
        self.assertIn("game Arknights", text)
        self.assertNotIn("14 jenis senjata", text)

    def test_apa_kau_tahu_with_question_mark(self):
        self.assertIn("Arknights", game_intro_reply("apa kau tahu game Arknights?"))

    def test_colloquial_game_intro_never_calls_router_model(self):
        local = Mock()
        self.assertFalse(needs_web_search(local, "qwen3.5:2b", "apa kau tau game Arknights"))
        local._post.assert_not_called()

    def test_text_and_voice_bypass_llm(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            name="Satou", enable_cloud=False, companion_memory=False,
            conversation_log=False,
        )
        ai.memory = Mock()
        ai.memory.search.return_value = []
        ai.local = Mock()
        ai.history = []
        response, backend = ai.reply("apa kau tau game Arknights")
        self.assertEqual(backend, "game-intro")
        self.assertIn("Arknights", response)
        stream = "".join(ai.reply_stream("apa kau tahu game Arknights"))
        self.assertIn("Arknights", stream)
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()


class SourceBasedBannerScheduleTests(unittest.TestCase):
    def test_source_has_two_distinct_labelled_cn_banners(self):
        result = banner_schedule_reply(
            "ya saya sedang bermain, saya ingin tau banner operator berikutnya "
            "untuk bulan november 2026",
            [NO_DATES, WIKI],
        )
        self.assertIn("Stronghold Headhunting", result)
        self.assertIn("8 November–2 Desember 2026 [2]", result)
        self.assertIn("Joint Operation #24", result)
        self.assertIn("15 November–29 November 2026 [2]", result)
        self.assertNotIn("1 Desember 2026", result)
        self.assertNotIn("12 Desember", result)

    def test_region_and_operator_roster_not_invented(self):
        result = banner_schedule_reply(
            "jadwal banner operator November 2026", [WIKI]
        )
        self.assertIn("server CN", result)
        self.assertIn("Global belum dapat dipastikan", result)
        self.assertIn("Daftar operator belum aku pastikan", result)
        self.assertNotIn("Wulfenite", result)
        self.assertNotIn("5★", result)

    def test_only_requested_month_overlaps_returned(self):
        result = banner_schedule_reply("banner Januari 2027", [WIKI])
        self.assertIn("belum dapat memastikan", result)
        self.assertNotIn("Joint Operation #24", result)

    def test_global_request_does_not_treat_cn_entry_as_global_evidence(self):
        result = banner_schedule_reply("jadwal banner server Global November 2026", [WIKI])
        self.assertIn("belum dapat memastikan", result)
        self.assertIn("server Global", result)
        self.assertNotIn("Joint Operation #24", result)

    def test_global_request_retains_traceable_global_source(self):
        global_source = SearchResult("Banner list", "https://example.org/global",
                                     "| [Banner] Aurora Global date: 2026/11/22 – 2026/12/02")
        result = banner_schedule_reply("jadwal banner server Global November 2026", [WIKI, global_source])
        self.assertIn("Aurora — server Global, 22 November–2 Desember 2026 [2]", result)
        self.assertNotIn("Joint Operation #24", result)

    def test_no_structured_dates_returns_uncertainty(self):
        result = banner_schedule_reply("kapan jadwal banner berikutnya?", [NO_DATES])
        self.assertIn("belum dapat memastikan", result)

    def test_non_banner_question_is_not_intercepted(self):
        self.assertIsNone(banner_schedule_reply("kapan Arknights dirilis?", [WIKI]))
        self.assertIsNone(banner_schedule_reply("bagaimana sistem banner?", [WIKI]))

    def test_invalid_calendar_range_not_repeated(self):
        bad = SearchResult(
            "Banner list", "https://example.org",
            "| [Banner] Broken CN date: 2026/11/99 – 2026/12/04",
        )
        result = banner_schedule_reply("banner November 2026", [bad])
        self.assertIn("belum dapat memastikan", result)

    def test_assistant_research_uses_source_schedule_without_local_model(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            name="Satou", companion_memory=False, conversation_log=False,
            chat_model="qwen3.5:2b", num_ctx=4096, max_tokens=128,
            keep_alive="30m",
        )
        ai.memory = Mock()
        ai.memory.search.return_value = []
        ai.local = Mock()
        ai.history = []
        question = "apa banner operator berikutnya november 2026?"
        result = ai.reply_with_web(question, [WIKI])
        self.assertIn("Stronghold Headhunting", result)
        self.assertEqual(ai.history[-2]["content"], question)
        self.assertEqual(ai.history[-1]["content"], result)
        ai.local.chat.assert_not_called()

    def test_ordinary_banner_query_and_repeat_do_not_reuse_unverified_model_claims(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(name="Capri", enable_cloud=False, companion_memory=False,
                                      conversation_log=False, web_search_mode="manual")
        ai.memory = Mock()
        ai.local = Mock()
        ai.history = [{"role": "assistant", "content": "Sumber contoh menyebut banner sudah diumumkan."}]
        question = "Banner server Global Januari 2027 dan sumber pengumumannya"
        answer, backend = ai.reply(question)
        self.assertEqual(backend, "web-evidence-needed")
        self.assertIn("belum terverifikasi", answer)
        self.assertIn("Riset web", answer)
        self.assertEqual("".join(ai.reply_stream(question)), answer)
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
