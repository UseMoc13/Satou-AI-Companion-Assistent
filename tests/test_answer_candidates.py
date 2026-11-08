"""v5.16 phase 1: strict offline, manual preview of model answer candidates."""
from __future__ import annotations

import io
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.core.assistant import Assistant
from satou.research.answer_candidates import (
    AnswerCandidateSession, CandidatePreview, extract_answer_candidates,
    format_candidate_preview, MAX_CANDIDATES, MAX_ANSWER_CHARS,
    MAX_STATEMENTS,
)


PUBLIC = "Hollow Knight dirilis pada 2017 untuk Windows."
SECOND = "Python pertama kali dirilis pada tahun 1991."
OTHER = "Jakarta terletak di Pulau Jawa, Indonesia."


class CandidateParserTests(unittest.TestCase):
    def test_year_anchored_public_release_sentence(self):
        preview = extract_answer_candidates(PUBLIC)
        self.assertEqual(preview.candidates,
                         ("Hollow Knight dirilis pada 2017 untuk Windows",))
        self.assertEqual(preview.origin, "chat")

    def test_multiple_anchored_facts_preserve_input_order(self):
        preview = extract_answer_candidates(PUBLIC + "\n" + SECOND + "\n" + OTHER)
        self.assertEqual(len(preview.candidates), 3)
        self.assertTrue(preview.candidates[0].startswith("Hollow"))
        self.assertTrue(preview.candidates[1].startswith("Python"))
        self.assertTrue(preview.candidates[2].startswith("Jakarta"))

    def test_empty_and_invalid_types_fail_closed(self):
        for value in ("", "  ", 99, None, b"2017"):
            with self.subTest(value=value):
                self.assertIsNone(extract_answer_candidates(value))

    def test_oversized_answer_refused_entirely(self):
        self.assertIsNone(extract_answer_candidates(PUBLIC + "x" * MAX_ANSWER_CHARS))

    def test_unknown_origin_refused(self):
        self.assertIsNone(extract_answer_candidates(PUBLIC, "untrusted-source"))
        self.assertIsNone(extract_answer_candidates(PUBLIC, 123))

    def test_opinion_and_speculation_are_not_selected(self):
        samples = (
            "Menurut saya, Hollow Knight dirilis pada 2017.",
            "Hollow Knight mungkin dirilis pada 2017.",
            "Hollow Knight sepertinya dirilis pada 2017.",
            "Hollow Knight adalah game terbaik pada 2017.",
            "Hollow Knight seharusnya dirilis pada 2017.",
            "Hollow Knight reportedly released in 2017, maybe.",
        )
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertEqual(
                    extract_answer_candidates(sample).candidates, ()
                )

    def test_plain_chitchat_does_not_generate_facts(self):
        preview = extract_answer_candidates(
            "Halo! Ada yang bisa aku bantu? Bagaimana kabarmu?"
        )
        self.assertEqual(preview.candidates, ())

    def test_question_not_considered_assertion(self):
        # A question must never be rewritten as a factual statement
        # simply because punctuation is trimmed for display.
        cases = (
            "Apakah Hollow Knight dirilis pada 2017?",
            "Apakah Hollow Knight dirilis pada 2017? [1]",
            "Kapan Hollow Knight dirilis pada 2017?",
            "Benarkah Hollow Knight dirilis pada 2017",
            "Is Hollow Knight released in 2017?",
            "Bagaimana Hollow Knight dirilis pada 2017?",
        )
        for question in cases:
            with self.subTest(question=question):
                preview = extract_answer_candidates(question)
                self.assertEqual(preview.candidates, ())

    def test_mixed_question_and_fact_keeps_only_fact(self):
        mixed = (
            "Apakah Hollow Knight dirilis pada 2017? "
            "Hollow Knight dirilis pada 2017 untuk Windows."
        )
        self.assertEqual(
            extract_answer_candidates(mixed).candidates,
            (PUBLIC.rstrip("."),),
        )

    def test_unresolved_subject_not_selected(self):
        preview = extract_answer_candidates(
            "Game ini dirilis pada 2017 untuk Windows."
        )
        self.assertEqual(preview.candidates, ())

    def test_code_blocks_and_urls_are_ignored(self):
        text = (
            PUBLIC + "\n" +
            chr(96) * 3 + "python\n" +
            "Python dirilis pada 1991.\n" +
            chr(96) * 3 + "\n" +
            "https://example.org/news menjelaskan game dirilis pada 2017.\n"
            + OTHER
        )
        result = extract_answer_candidates(text)
        self.assertEqual(len(result.candidates), 2)
        self.assertNotIn("Python pertama", "\n".join(result.candidates))

    def test_markdown_bullets_and_numbered_citations(self):
        result = extract_answer_candidates(
            "- **Hollow Knight** dirilis pada 2017 untuk Windows. [1]\n"
            "2. Python pertama kali dirilis pada tahun 1991. [2]"
        )
        self.assertEqual(len(result.candidates), 2)
        self.assertEqual(result.candidates[0], PUBLIC.rstrip("."))
        self.assertEqual(result.candidates[1], SECOND.rstrip("."))
        self.assertNotIn("[1]", result.candidates[0])

    def test_exact_duplicates_do_not_inflate_evidence(self):
        result = extract_answer_candidates(PUBLIC + "\n" + PUBLIC.lower())
        self.assertEqual(len(result.candidates), 1)

    def test_only_max_five_candidates_captured(self):
        answer = "\n".join(
            f"Project Example {i} dirilis pada {2001+i} untuk Windows."
            for i in range(10)
        )
        result = extract_answer_candidates(answer)
        self.assertEqual(len(result.candidates), MAX_CANDIDATES)
        self.assertEqual(result.omitted, 5)
        formatted = "\n".join(format_candidate_preview(result, 2))
        self.assertIn("8 kandidat lain tidak ditampilkan", formatted)

    def test_bounded_statement_scan(self):
        answer = "\n".join(
            f"Project Example {i} dirilis pada {2001+i} untuk Windows."
            for i in range(140)
        )
        result = extract_answer_candidates(answer)
        self.assertLessEqual(result.checked_statements, MAX_STATEMENTS)
        self.assertEqual(len(result.candidates), MAX_CANDIDATES)

    def test_private_email_in_any_part_refuses_all(self):
        result = extract_answer_candidates(
            PUBLIC + "\nHubungi admin@example.org untuk informasi lain."
        )
        self.assertIsNone(result)

    def test_credential_leak_refuses_even_unrelated_public_claim(self):
        for secret in (
            "password=SUPER-SECRET",
            "api_key=123456",
            "Bearer: magic-access-token",
            "sk-" + "a" * 24,
            "ghp_" + "b" * 24,
        ):
            with self.subTest(secret=secret[:6]):
                self.assertIsNone(
                    extract_answer_candidates(PUBLIC + "\n" + secret)
                )

    def test_user_identifier_and_path_refused(self):
        for private in (
            "Nama saya terdapat dalam database.",
            "Alamat pengguna tercatat di sini.",
            "C:\\Users\\example\\Documents\\account.txt",
            "Nomor rekening tercantum di laporan.",
            "Nomor identitas: 1234567890123456",
            "+6281212345678",
        ):
            with self.subTest(private=private[:12]):
                self.assertIsNone(
                    extract_answer_candidates(PUBLIC + "\n" + private)
                )

    def test_terminal_escape_and_bidi_spoof_refused(self):
        for malicious in ("\x1b[31m", "\x00", "\u202e", "\u2066"):
            self.assertIsNone(
                extract_answer_candidates(PUBLIC + malicious)
            )

    def test_markdown_link_line_not_in_preview(self):
        result = extract_answer_candidates(
            "[Hollow Knight](https://example.org) dirilis pada 2017.\n"
            + OTHER
        )
        self.assertEqual(result.candidates, (OTHER.rstrip("."),))

    def test_no_confidence_score_or_verified_claim(self):
        response = "\n".join(format_candidate_preview(
            extract_answer_candidates(PUBLIC)
        ))
        self.assertIn("UNVERIFIED", response)
        self.assertIn("Jawaban model bukan bukti sumber", response)
        self.assertNotIn("SUPPORTED_BY_SOURCES", response)

    def test_limit_rejects_bool_string_zero_and_six(self):
        preview = extract_answer_candidates(PUBLIC)
        for limit in (True, 0, 6, "5", None, -1):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                format_candidate_preview(preview, limit)


class CandidateMemoryTests(unittest.TestCase):
    def test_expiring_preview_only_contains_candidate_strings(self):
        moment = [10.]
        session = AnswerCandidateSession(clock=lambda: moment[0])
        session.capture(PUBLIC + "\nHalo yang tidak relevan.", "chat")
        self.assertIsNotNone(session.get())
        state = repr(vars(session))
        self.assertIn("Hollow Knight", state)
        self.assertNotIn("Halo yang tidak relevan", state)
        self.assertNotIn("secret", state)

    def test_timeout_and_clock_rollback_delete_preview(self):
        clock = [100.]
        session = AnswerCandidateSession(clock=lambda: clock[0], ttl_seconds=5)
        session.capture(PUBLIC, "chat")
        clock[0] = 105.
        self.assertIsNotNone(session.get())
        clock[0] = 105.1
        self.assertIsNone(session.get())
        session.capture(PUBLIC, "chat")
        clock[0] = 104.
        self.assertIsNone(session.get())

    def test_new_preview_replaces_old(self):
        session = AnswerCandidateSession()
        session.capture(PUBLIC, "chat")
        session.capture(SECOND, "cloud")
        self.assertEqual(session.get().origin, "cloud")
        self.assertEqual(session.get().candidates, (SECOND.rstrip("."),))
        self.assertNotIn("Hollow Knight", repr(vars(session)))

    def test_unsafe_new_answer_removes_old_candidate(self):
        session = AnswerCandidateSession()
        session.capture(PUBLIC, "chat")
        session.capture("password=123456", "chat")
        self.assertIsNone(session.get())

    def test_explicit_clear_drops_preview(self):
        session = AnswerCandidateSession()
        session.capture(PUBLIC, "chat")
        session.clear()
        self.assertIsNone(session.get())

    def test_invalid_ttl_rejected(self):
        for value in (0, True, 3601, "300", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                AnswerCandidateSession(ttl_seconds=value)


class CandidateIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name)
        self.settings = SimpleNamespace(
            name="Satou", answer_candidates_enabled=True,
            enable_cloud=False, gemini_key="", chat_model="qwen3.5:2b",
            fast_model="qwen3.5:0.8b", num_ctx=4096,
            max_tokens=256, voice_max_tokens=256,
            keep_alive="30m", profile=False,
            conversation_log=False, companion_memory=False,
            companion_auto_capture=False, knowledge_enabled=False,
            research_advisor_enabled=False, research_dialogue_enabled=False,
            data_dir=self.data_dir, workspace=self.data_dir,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.local.chat.return_value = PUBLIC
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter(
            ["Hollow Knight dirilis", " pada 2017 untuk Windows."]
        )
        self.ai.cloud = Mock()
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.history = []

    def _cmd(self, text: str):
        with redirect_stdout(io.StringIO()) as out:
            result = handle_command(text, self.ai)
        self.assertTrue(result)
        return out.getvalue()

    def test_default_off_never_creates_buffer(self):
        self.settings.answer_candidates_enabled = False
        self.ai.reply("Kapan game itu dirilis?")
        self.assertIsNone(
            getattr(self.ai, "_answer_candidate_session", None)
        )
        self.assertIn("nonaktif", self._cmd("/answer-candidates"))

    def test_completed_local_chat_is_previewed_manually(self):
        answer, backend = self.ai.reply("Kapan Hollow Knight dirilis?")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, PUBLIC)
        output = self._cmd("/answer-candidates")
        self.assertIn("UNVERIFIED", output)
        self.assertIn("Hollow Knight dirilis pada 2017", output)
        self.assertEqual(self.ai.local.chat.call_count, 1)

    def test_explicit_fast_model_preview_origin(self):
        self.ai.reply("!fast Jelaskan sejarah Hollow Knight")
        self.assertIn("(fast;", self._cmd("/answer-candidates"))

    def test_cloud_answer_preview_without_new_provider_call(self):
        self.settings.enable_cloud = True
        self.settings.gemini_key = "synthetic-local-fixture"
        self.ai.cloud.chat.return_value = SECOND
        self.ai.reply("!cloud Jelaskan sejarah Python")
        text = self._cmd("/answer-candidates")
        self.assertIn("(cloud;", text)
        self.assertIn("Python pertama kali dirilis", text)
        self.ai.cloud.chat.assert_called_once()
        self.ai.local.chat.assert_not_called()

    def test_completed_voice_stream_captures_once(self):
        chunks = list(self.ai.reply_stream("Jelaskan Hollow Knight"))
        self.assertEqual("".join(chunks), PUBLIC)
        self.assertIn("Hollow Knight dirilis", self._cmd("/answer-candidates"))
        self.assertEqual(self.ai.history[-1]["content"], PUBLIC)

    def test_cancelled_voice_stream_keeps_no_preview(self):
        event = threading.Event()
        generated = self.ai.reply_stream("Jelaskan Hollow Knight", cancel=event)
        self.assertEqual(next(generated), "Hollow Knight dirilis")
        event.set()
        self.assertEqual(list(generated), [])
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))
        self.assertEqual(self.ai.history, [])

    def test_initially_cancelled_stream_never_captures(self):
        event = threading.Event()
        event.set()
        self.assertEqual(list(
            self.ai.reply_stream("Jelaskan Hollow Knight", cancel=event)
        ), [])
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))

    def test_replacing_answer_does_not_mix_candidates(self):
        self.ai.reply("Jelaskan Hollow Knight")
        self.ai.local.chat.return_value = SECOND
        self.ai.reply("Jelaskan sejarah Python")
        text = self._cmd("/answer-candidates")
        self.assertNotIn("Hollow Knight", text)
        self.assertIn("Python pertama kali dirilis", text)

    def test_failed_new_answer_drops_previous_preview(self):
        self.ai.reply("Jelaskan Hollow Knight")
        self.settings.enable_cloud = False
        with self.assertRaises(ValueError):
            self.ai.reply("!cloud Jelaskan Python")
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))

    def test_manual_command_does_not_invoke_provider_or_persist_data(self):
        self.ai.reply("Jelaskan Hollow Knight")
        before = self.ai.local.chat.call_count
        with patch("satou.tools.web_search.search_web") as web, \
                patch("builtins.input") as approve:
            output = self._cmd("/answer-candidates 5")
        self.assertIn("UNVERIFIED", output)
        self.assertEqual(before, self.ai.local.chat.call_count)
        self.ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        approve.assert_not_called()
        self.ai.memory.remember_fact.assert_not_called()
        self.assertFalse((self.data_dir / "satou_knowledge.db").exists())
        self.assertFalse((self.data_dir / "research_reports").exists())

    def test_bad_cli_args_are_bounded_without_provider(self):
        for command in (
            "/answer-candidates 0", "/answer-candidates 6",
            "/answer-candidates text", "/answer-candidates 1 2",
            "/answer-candidates " + "1" * 500,
        ):
            self.assertIn("Limit kandidat harus 1-5", self._cmd(command))
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()

    def test_clear_command_removes_preview(self):
        self.ai.reply("Jelaskan Hollow Knight")
        self.assertIn("dibersihkan", self._cmd("/answer-candidates-clear"))
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))

    def test_reset_clears_preview_without_deleting_facts(self):
        self.ai.reply("Jelaskan Hollow Knight")
        self.assertIn("direset", self._cmd("/reset"))
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))
        self.ai.memory.remember_fact.assert_not_called()

    def test_non_llm_answer_clears_previous_preview(self):
        self.ai.reply("Jelaskan Hollow Knight")
        self.ai.local.chat.return_value = "Halo! Ada yang bisa dibantu?"
        self.ai.reply("Mari mengobrol")
        response = self._cmd("/answer-candidates")
        self.assertNotIn("Hollow Knight", response)
        self.assertIn("Tidak ditemukan kalimat faktual", response)

    def test_web_research_answer_existing_permission_only(self):
        with patch("satou.tools.web_search.build_web_context",
                   return_value="Synthetic sources"), \
                patch("satou.tools.web_schedule.banner_schedule_reply",
                      return_value=PUBLIC):
            answer = self.ai.reply_with_web(
                "Jelaskan sejarah game", [object()]
            )
        self.assertEqual(answer, PUBLIC)
        self.assertIn("(web;", self._cmd("/answer-candidates"))
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()

    def test_privacy_blocked_model_answer_is_not_cached(self):
        self.ai.local.chat.return_value = (
            PUBLIC + "\npassword=DO_NOT_PRINT"
        )
        self.ai.reply("Ceritakan sejarah game")
        output = self._cmd("/answer-candidates")
        self.assertIn("Tidak ada preview", output)
        self.assertNotIn("DO_NOT_PRINT", output)

    def test_preview_expires_while_normal_history_stays(self):
        self.ai.reply("Jelaskan Hollow Knight")
        session = self.ai._answer_candidate_session
        session._created -= 500
        self.assertIn("Tidak ada preview", self._cmd("/answer-candidates"))
        self.assertEqual(self.ai.history[-1]["content"], PUBLIC)

    def test_legacy_settings_without_new_field_are_off(self):
        del self.settings.answer_candidates_enabled
        self.ai.reply("Jelaskan Hollow Knight")
        self.assertIsNone(
            getattr(self.ai, "_answer_candidate_session", None)
        )
        self.assertIn("nonaktif", self._cmd("/answer-candidates"))


if __name__ == "__main__":
    unittest.main()
