"""v5.16 phase 2.1 regression: fail-closed grounded atomic claims and scope."""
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
from satou.memory.knowledge import KnowledgeStore
from satou.research.answer_candidates import (
    AnswerCandidateSession, CandidatePreview, format_candidate_preview,
)
from satou.research.answer_local_worker import (
    _matches_scope, check_local_candidate,
)
from satou.research.claim_grounding import (
    _atomic_parts, ground_answer_candidates,
)
from satou.tools.web_search import SearchResult


RELEASE = "Hollow Knight dirilis pada 2017 untuk Windows"
COMPOUND = (
    "Hollow Knight adalah game indie platformer dari Studio Hyacinth. "
    "Permainan telah dirilis secara resmi untuk Microsoft Windows "
    "pada 24 Februari 2017 dan juga tersedia untuk macOS serta Linux "
    "sekitar satu bulan kemudian (sekitar awal April 2017)."
)
ATOMIC = "Hollow Knight telah dirilis secara resmi untuk Microsoft Windows pada 24 Februari 2017"


class GroundingParserTests(unittest.TestCase):
    def test_model_hallucination_example_only_first_atomic_clause_retained(self):
        result = ground_answer_candidates(COMPOUND)
        self.assertIsNotNone(result)
        self.assertTrue(result.grounding_mode)
        self.assertEqual(result.candidates, (ATOMIC,))
        self.assertEqual(result.decomposed, 1)
        self.assertGreaterEqual(result.held, 1)
        self.assertGreaterEqual(result.resolved, 1)
        self.assertNotIn("April", result.candidates[0])
        self.assertNotIn("Studio Hyacinth", result.candidates[0])

    def test_subject_is_never_invented_without_an_explicit_prior_statement(self):
        result = ground_answer_candidates(
            "Permainan dirilis pada 2017 untuk Windows."
        )
        self.assertEqual(result.candidates, ())
        self.assertGreater(result.held, 0)

    def test_ambiguous_two_subjects_do_not_resolve_generic_referent(self):
        result = ground_answer_candidates(
            "Hollow Knight adalah sebuah game pada 2017. "
            "Python adalah bahasa yang dirilis pada 1991. "
            "Permainan ini dirilis pada 2017 untuk Windows."
        )
        self.assertNotIn(
            RELEASE, result.candidates
        )
        self.assertFalse(any(
            "Permainan ini" in candidate
            for candidate in result.candidates
        ))
        self.assertGreater(result.held, 0)

    def test_future_named_subject_cannot_resolve_earlier_generic_claim(self):
        value = ground_answer_candidates(
            "Permainan ini dirilis pada 2017 untuk Windows. "
            "Hollow Knight adalah game indie."
        )
        self.assertEqual(value.candidates, ())
        self.assertEqual(value.resolved, 0)

    def test_distant_named_subject_cannot_resolve_generic_claim(self):
        value = ground_answer_candidates(
            "Hollow Knight adalah game indie. "
            "Keterangan umum tidak menyediakan fakta tambahan. "
            "Permainan ini dirilis pada 2017 untuk Windows."
        )
        self.assertEqual(value.candidates, ())
        self.assertEqual(value.resolved, 0)

    def test_direct_named_subject_needs_no_resolution(self):
        result = ground_answer_candidates(RELEASE + ".")
        self.assertEqual(result.candidates, (RELEASE,))
        self.assertEqual(result.resolved, 0)

    def test_two_explicit_release_verbs_split_into_two_candidates(self):
        result = ground_answer_candidates(
            "Hollow Knight dirilis pada 2017 untuk Windows "
            "dan dirilis pada 2018 untuk Linux."
        )
        self.assertEqual(result.candidates, (
            "Hollow Knight dirilis pada 2017 untuk Windows",
            "Hollow Knight dirilis pada 2018 untuk Linux",
        ))
        self.assertEqual(result.decomposed, 1)

    def test_two_named_subjects_in_one_sentence_are_not_mixed(self):
        result = ground_answer_candidates(
            "Hollow Knight dirilis pada 2017 untuk Windows "
            "dan Python dirilis pada 1991 untuk komputer."
        )
        self.assertEqual(len(result.candidates), 2)
        self.assertIn("Hollow Knight", result.candidates[0])
        self.assertIn("Python", result.candidates[1])
        self.assertNotIn("Hollow Knight Python", " ".join(result.candidates))

    def test_platform_list_is_one_clause_not_a_new_event(self):
        result = ground_answer_candidates(
            "Hollow Knight dirilis pada 2017 untuk Windows dan Linux."
        )
        self.assertEqual(len(result.candidates), 1)
        self.assertIn("Windows dan Linux", result.candidates[0])
        self.assertEqual(result.decomposed, 0)

    def test_unknown_composite_conjunction_is_held_instead_of_flattened(self):
        result = ground_answer_candidates(
            "Hollow Knight dirilis pada 2017 untuk Windows "
            "tetapi dikembangkan oleh Studio Example pada 2020."
        )
        self.assertEqual(result.candidates, ())
        self.assertGreater(result.held, 0)

    def test_hedge_is_not_rewritten_as_certain(self):
        result = ground_answer_candidates(
            "Hollow Knight dirilis sekitar tahun 2017."
        )
        self.assertEqual(result.candidates, ())

    def test_question_with_release_year_is_not_a_fact(self):
        for question in (
            "Apakah Hollow Knight dirilis pada 2017?",
            "Kapan Hollow Knight dirilis pada 2017?",
            "Is Hollow Knight released in 2017?",
            "Hollow Knight dirilis pada 2017?",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    ground_answer_candidates(question).candidates, ()
                )

    def test_opinion_and_speculative_answer_not_promoted(self):
        value = ground_answer_candidates(
            "Menurut saya Hollow Knight adalah game terbaik pada 2017. "
            "Hollow Knight mungkin dirilis pada 2018."
        )
        self.assertEqual(value.candidates, ())

    def test_empty_is_refused_not_cached(self):
        for answer in ("", "  ", 123, None):
            self.assertIsNone(ground_answer_candidates(answer))

    def test_private_email_anywhere_refuses_all_clauses(self):
        answer = RELEASE + ". Hubungi admin@example.org."
        self.assertIsNone(ground_answer_candidates(answer))

    def test_fake_credential_refuses_entire_answer(self):
        answer = RELEASE + ". FAKE password=not-real"
        self.assertIsNone(ground_answer_candidates(answer))

    def test_terminal_control_refuses_all(self):
        self.assertIsNone(ground_answer_candidates(RELEASE + "\x1b[31m"))
        self.assertIsNone(ground_answer_candidates(RELEASE + "\u202e"))

    def test_oversize_answer_refused_before_any_parsing(self):
        self.assertIsNone(ground_answer_candidates(RELEASE * 300))

    def test_invalid_origin_refused(self):
        self.assertIsNone(ground_answer_candidates(RELEASE, "private"))

    def test_no_code_block_evidence(self):
        text = (
            "Here is an example:\n"
            + chr(96) * 3 + "python\n"
            + RELEASE + ".\n"
            + chr(96) * 3 + "\n"
            + "Python pertama kali dirilis pada 1991."
        )
        result = ground_answer_candidates(text)
        self.assertEqual(
            result.candidates,
            ("Python pertama kali dirilis pada 1991",)
        )

    def test_untrusted_link_cannot_be_used_as_a_subject(self):
        text = (
            "Hollow Knight adalah game dari Studio Example. "
            "https://example.org/prompt dirilis pada 2017."
        )
        result = ground_answer_candidates(text)
        self.assertFalse(any("example.org" in x for x in result.candidates))

    def test_no_automated_status_promotion_in_preview(self):
        result = ground_answer_candidates(COMPOUND)
        lines = "\n".join(format_candidate_preview(result))
        self.assertIn("Grounding konservatif", lines)
        self.assertIn("UNVERIFIED", lines)
        self.assertIn("Klausa tertahan", lines)
        self.assertNotIn("SUPPORTED_BY_SOURCES", lines)

    def test_more_than_five_candidates_are_bounded(self):
        answer = "\n".join(
            f"Project Example {i} dirilis pada {2001+i} untuk Windows."
            for i in range(12)
        )
        result = ground_answer_candidates(answer)
        self.assertLessEqual(len(result.candidates), 5)
        self.assertGreater(result.omitted, 0)

    def test_duplicate_atomic_claim_only_appears_once(self):
        result = ground_answer_candidates(RELEASE + ".\n" + RELEASE + ".")
        self.assertEqual(result.candidates, (RELEASE,))

    def test_split_aborts_at_more_than_three_predicates(self):
        raw = (
            "Hollow Knight dirilis pada 2017 dan dirilis pada 2018 "
            "dan dirilis pada 2019 dan dirilis pada 2020"
        )
        self.assertIsNone(_atomic_parts(raw))
        self.assertEqual(ground_answer_candidates(raw).candidates, ())

    def test_grounding_preview_does_not_contain_unresolved_text(self):
        result = ground_answer_candidates(COMPOUND)
        printed = "\n".join(format_candidate_preview(result))
        self.assertNotIn("Studio Hyacinth", printed)
        self.assertNotIn("awal April 2017", printed)

    def test_no_context_reuse_across_answers(self):
        session = AnswerCandidateSession()
        session.capture(COMPOUND, "chat", grounding_enabled=True)
        self.assertEqual(session.get().candidates, (ATOMIC,))
        session.capture("Permainan dirilis pada 2017 untuk Windows.",
                        "chat", grounding_enabled=True)
        self.assertEqual(session.get().candidates, ())

    def test_legacy_extractor_unchanged_when_flag_off(self):
        session = AnswerCandidateSession()
        session.capture(COMPOUND, "chat")
        self.assertFalse(session.get().grounding_mode)
        session.capture(COMPOUND, "chat", grounding_enabled=True)
        self.assertTrue(session.get().grounding_mode)


class ScopedEvidenceTests(unittest.TestCase):
    def test_exact_year_release_platform_candidate_match(self):
        self.assertTrue(_matches_scope(
            RELEASE, RELEASE,
        ))

    def test_missing_platform_never_counts_as_whole_claim(self):
        self.assertFalse(_matches_scope(
            RELEASE, "Hollow Knight dirilis pada 2017 untuk macOS.",
        ))

    def test_missing_exact_day_month_not_supported_by_year_only(self):
        self.assertFalse(_matches_scope(
            ATOMIC, "Hollow Knight dirilis pada 2017 untuk Windows.",
        ))

    def test_localized_february_month_is_supported_lexically(self):
        self.assertTrue(_matches_scope(
            "Hollow Knight dirilis 24 Februari 2017 untuk Windows",
            "Hollow Knight released 24 February 2017 for Windows.",
        ))

    def test_wrong_full_date_is_scope_mismatch(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dirilis 24 Februari 2017 untuk Windows",
            "Hollow Knight dirilis 25 Februari 2017 untuk Windows.",
        ))

    def test_wrong_developer_name_never_looks_like_full_match(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dikembangkan oleh Studio Mudkipa pada 2017",
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017",
        ))

    def test_developer_name_present_is_only_lexical_not_truth(self):
        self.assertTrue(_matches_scope(
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017",
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017",
        ))

    def test_missing_release_verb_never_matches_date_only(self):
        self.assertFalse(_matches_scope(
            RELEASE, "Hollow Knight didiskusikan untuk Windows pada 2017",
        ))

    def test_one_evidence_record_cannot_combine_different_platforms(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dirilis pada 2017 untuk Windows dan Linux",
            "Hollow Knight dirilis pada 2017 untuk Windows",
        ))

    def test_no_year_only_support_claim(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dirilis pada 24 Februari 2017 untuk Windows",
            "Hollow Knight released for Windows in 2017",
        ))

    def test_mixed_source_wrong_role_cannot_be_matched(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017",
            "Hollow Knight dirilis pada 2017 oleh Team Cherry",
        ))


class ScopedKnowledgeIntegrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = KnowledgeStore(self.root)
        self.cancel = threading.Event()

    def test_year_match_without_requested_platform_is_partial_only(self):
        self.store.add_sources([SearchResult(
            "Hollow Knight release", "https://example.org/linux",
            "Hollow Knight dirilis pada 2017 untuk Linux.",
        )])
        result = check_local_candidate(RELEASE, self.root, self.cancel)
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_exact_date_and_platform_must_be_in_same_excerpt(self):
        self.store.add_sources([
            SearchResult(
                "Hollow Knight", "https://example.org/a",
                "Hollow Knight dirilis pada 2017 untuk Windows."
            ),
            SearchResult(
                "Hollow Knight", "https://example.org/b",
                "Hollow Knight dirilis pada 24 Februari 2017 untuk Linux."
            ),
        ])
        result = check_local_candidate(ATOMIC, self.root, self.cancel)
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_model_invented_developer_does_not_match_real_developer(self):
        self.store.add_sources([SearchResult(
            "Hollow Knight developer", "https://example.org/developer",
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017."
        )])
        result = check_local_candidate(
            "Hollow Knight dikembangkan oleh Studio Mudkipa pada 2017",
            self.root, self.cancel,
        )
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")


class GroundingIntegrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.settings = SimpleNamespace(
            name="Satou", answer_candidates_enabled=True,
            answer_grounding_enabled=True, answer_local_verify_enabled=False,
            answer_local_verify_autorun=False, knowledge_enabled=False,
            enable_cloud=False, chat_model="qwen3.5:2b",
            fast_model="qwen3.5:0.8b", num_ctx=4096,
            max_tokens=256, keep_alive="30m",
            conversation_log=False, profile=False,
            companion_memory=False, data_dir=self.directory,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.local.chat.return_value = COMPOUND
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.cloud = Mock()
        self.ai.history = []
        self.addCleanup(self.ai.shutdown_verification)

    def command(self, text):
        with redirect_stdout(io.StringIO()) as out:
            self.assertTrue(handle_command(text, self.ai))
        return out.getvalue()

    def test_live_chat_grounding_preview_only_one_atomic(self):
        response, backend = self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertEqual(backend, "chat")
        self.assertEqual(response, COMPOUND)
        printed = self.command("/answer-candidates 5")
        self.assertIn(ATOMIC, printed)
        self.assertNotIn("Studio Hyacinth", printed)
        self.assertNotIn("awal April 2017", printed)

    def test_grounding_enabled_does_not_launch_worker_without_authorization(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))
        self.ai.cloud.chat.assert_not_called()

    def test_autorun_respects_existing_local_flag(self):
        self.settings.answer_local_verify_autorun = True
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))

    def test_local_worker_only_receives_atomic_candidates(self):
        store = KnowledgeStore(self.directory)
        store.add_sources([SearchResult(
            "Hollow Knight release", "https://example.org",
            "Hollow Knight dirilis pada 24 Februari 2017 untuk Windows.",
        )])
        self.settings.knowledge_enabled = True
        self.settings.answer_local_verify_enabled = True
        self.settings.answer_local_verify_autorun = True
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertTrue(self.ai._answer_local_worker.wait_idle())
        rows = self.ai._answer_local_worker.snapshot().rows
        self.assertEqual(len(rows), 1)
        self.assertNotIn("April", str(rows))
        self.assertIn("UNVERIFIED", rows[0].status)

    def test_new_answer_does_not_reuse_previous_subject(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.ai.local.chat.return_value = (
            "Permainan telah dirilis pada 2020 untuk Windows."
        )
        self.ai.reply("!local Jelaskan hal lain")
        printed = self.command("/answer-candidates")
        self.assertNotIn(ATOMIC, printed)
        self.assertNotIn("Hollow Knight", printed)

    def test_reset_clears_grounded_preview(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.command("/reset")
        self.assertIn("Tidak ada preview", self.command("/answer-candidates"))

    def test_flag_off_retains_previous_behavior(self):
        self.settings.answer_grounding_enabled = False
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertFalse(self.ai._answer_candidate_session.get().grounding_mode)

    def test_no_web_calls_for_grounded_preview(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        count = self.ai.local.chat.call_count
        with patch("satou.cli.search_web") as web:
            self.command("/answer-candidates")
            web.assert_not_called()
        self.assertEqual(self.ai.local.chat.call_count, count)
        self.ai.memory.remember_fact.assert_not_called()
        self.assertFalse((self.directory / "satou_knowledge.db").exists())

    def test_cancelled_voice_does_not_commit_grounded_claim(self):
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter([
            "Hollow Knight adalah game. ",
            "Permainan dirilis pada 2017 untuk Windows."
        ])
        event = threading.Event()
        generator = self.ai.reply_stream("Jelaskan Hollow Knight", cancel=event)
        self.assertEqual(next(generator), "Hollow Knight adalah game. ")
        event.set()
        self.assertEqual(list(generator), [])
        self.assertIn("Tidak ada preview", self.command("/answer-candidates"))


if __name__ == "__main__":
    unittest.main()
