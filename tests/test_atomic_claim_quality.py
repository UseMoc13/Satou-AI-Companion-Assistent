"""v5.16 phase 2.2 — atomic developer/year quality-guard regressions.

No network, LLM, claim status promotion or private data retention.
"Team Cherry" fixtures test parsing, not independent factual evidence.
"""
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
    AnswerCandidateSession, CandidatePreview, extract_answer_candidates,
    format_candidate_preview,
)
from satou.research.answer_local_worker import (
    _matches_scope, check_local_candidate, LocalVerificationWorker,
)
from satou.research.atomic_claim_quality import (
    atomic_guard_preview, is_atomic_developer_identity,
)
from satou.research.claim_grounding import ground_answer_candidates
from satou.tools.web_search import SearchResult


COMPOUND = (
    "Hollow Knight adalah sebuah game platformer yang dikembangkan "
    "oleh Team Cherry pada tahun 1995."
)
DEVELOPER = "Hollow Knight dikembangkan oleh Team Cherry"
YEAR = "Hollow Knight dikembangkan pada tahun 1995"
RELEASE = "Hollow Knight dirilis pada 2017 untuk Windows"


class AtomicParserTests(unittest.TestCase):
    def guarded(self, text=COMPOUND):
        result = ground_answer_candidates(text)
        self.assertIsNotNone(result)
        return atomic_guard_preview(result)

    def test_hallucination_example_splits_maker_and_year(self):
        result = self.guarded()
        self.assertEqual(result.candidates, (DEVELOPER, YEAR))
        self.assertTrue(result.atomic_guard_mode)
        self.assertEqual(result.atomic_splits, 1)
        self.assertEqual(result.atomic_withheld, 0)
        self.assertNotIn("platformer", " ".join(result.candidates))

    def test_developer_year_direct_sentence_is_split(self):
        result = self.guarded(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995."
        )
        self.assertEqual(result.candidates, (DEVELOPER, YEAR))

    def test_merupakan_game_indie_platformer_is_split(self):
        result = self.guarded(
            "Hollow Knight merupakan game indie platformer yang "
            "dikembangkan oleh Team Cherry pada tahun 1995."
        )
        self.assertEqual(result.candidates, (DEVELOPER, YEAR))

    def test_user_actual_sentence_release_suffix_remains_bounded(self):
        result = self.guarded(
            COMPOUND[:-1] + " dan dirilis pertama kali di Steam."
        )
        self.assertEqual(result.candidates, (DEVELOPER, YEAR))
        self.assertGreaterEqual(result.held, 1)

    def test_unrelated_simple_release_not_split(self):
        result = self.guarded(RELEASE + ".")
        self.assertEqual(result.candidates, (RELEASE,))
        self.assertEqual(result.atomic_splits, 0)

    def test_unknown_relative_maker_structure_is_withheld(self):
        result = self.guarded(
            "Hollow Knight adalah sebuah game yang dikembangkan "
            "oleh Team Cherry bersama Studio Example pada tahun 1995."
        )
        self.assertEqual(result.candidates, ())
        self.assertGreaterEqual(result.atomic_withheld, 1)

    def test_different_developer_relation_without_exact_year_is_held(self):
        result = self.guarded(
            "Hollow Knight adalah game yang dibuat oleh Team Cherry "
            "pada tahun 1995."
        )
        self.assertEqual(result.candidates, ())
        self.assertGreaterEqual(result.atomic_withheld, 1)

    def test_unknown_dated_relative_clause_is_not_silently_promoted(self):
        result = self.guarded(
            "Hollow Knight adalah game yang dirilis pada 2017."
        )
        self.assertEqual(result.candidates, ())
        self.assertGreaterEqual(result.atomic_withheld, 1)

    def test_uncertain_year_not_converted_to_exact_year(self):
        result = self.guarded(
            "Hollow Knight dikembangkan oleh Team Cherry sekitar tahun 1995."
        )
        self.assertEqual(result.candidates, ())
        self.assertEqual(result.atomic_splits, 0)

    def test_false_question_never_becomes_attribute(self):
        result = self.guarded(
            "Apakah Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995?"
        )
        self.assertEqual(result.candidates, ())

    def test_private_email_invalidates_whole_answer(self):
        text = COMPOUND + " Hubungi admin@example.org."
        self.assertIsNone(ground_answer_candidates(text))
        self.assertIsNone(atomic_guard_preview(ground_answer_candidates(text)))

    def test_password_sentinel_invalidates_whole_answer(self):
        text = COMPOUND + " password=NOT_REAL"
        self.assertIsNone(ground_answer_candidates(text))

    def test_no_subject_no_guessing(self):
        result = self.guarded(
            "Permainan ini dikembangkan oleh Team Cherry pada tahun 1995."
        )
        self.assertEqual(result.candidates, ())

    def test_multiple_titles_do_not_mix_developer_year_facets(self):
        result = self.guarded(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995. "
            "Python pertama kali dirilis pada tahun 1991."
        )
        self.assertIn(DEVELOPER, result.candidates)
        self.assertIn(YEAR, result.candidates)
        self.assertNotIn("Python dikembangkan", " ".join(result.candidates))

    def test_duplicate_statements_make_only_two_facts(self):
        result = self.guarded(COMPOUND + "\n" + COMPOUND)
        self.assertEqual(result.candidates, (DEVELOPER, YEAR))

    def test_maximum_five_candidates_after_facet_expansion(self):
        result = self.guarded(
            COMPOUND + "\n" +
            "Python pertama kali dirilis pada tahun 1991.\n" +
            RELEASE + ".\n" +
            "Project Example dirilis pada tahun 2020 untuk Windows.\n" +
            "Project Another dirilis pada tahun 2021 untuk Windows."
        )
        self.assertEqual(len(result.candidates), 5)
        self.assertGreaterEqual(result.omitted, 1)

    def test_previous_grounding_preview_unchanged_if_guard_disabled(self):
        session = AnswerCandidateSession()
        session.capture(COMPOUND, "chat", grounding_enabled=True)
        self.assertFalse(session.get().atomic_guard_mode)
        self.assertEqual(
            session.get().candidates,
            (COMPOUND.rstrip("."),)
        )

    def test_guard_without_grounding_does_not_activate(self):
        session = AnswerCandidateSession()
        session.capture(COMPOUND, "chat", atomic_guard_enabled=True)
        self.assertFalse(session.get().atomic_guard_mode)
        self.assertEqual(
            session.get().candidates,
            (COMPOUND.rstrip("."),)
        )

    def test_session_uses_guard_only_when_both_flags_true(self):
        session = AnswerCandidateSession()
        session.capture(
            COMPOUND, "chat",
            grounding_enabled=True, atomic_guard_enabled=True,
        )
        self.assertEqual(session.get().candidates, (DEVELOPER, YEAR))

    def test_formatter_labels_each_facet_unverified_not_true(self):
        result = self.guarded()
        output = "\n".join(format_candidate_preview(result))
        self.assertIn("Atomic Quality Guard", output)
        self.assertIn(DEVELOPER, output)
        self.assertIn(YEAR, output)
        self.assertIn("UNVERIFIED", output)
        self.assertNotIn("SUPPORTED_BY_SOURCES", output)
        self.assertNotIn("platformer", output)

    def test_strict_identity_only_allows_named_team_or_studio(self):
        self.assertTrue(is_atomic_developer_identity(DEVELOPER))
        for text in (
            "Hollow Knight dikembangkan oleh orang tidak dikenal",
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995",
            "Hollow Knight mungkin dikembangkan oleh Team Cherry",
            "Hollow Knight dikembangkan oleh Team Cherry password=SECRET",
            "Permainan dikembangkan oleh Team Cherry",
        ):
            with self.subTest(text=text):
                self.assertFalse(is_atomic_developer_identity(text))

    def test_developer_without_year_needs_explicit_validation_flag(self):
        self.assertEqual(
            extract_answer_candidates(DEVELOPER).candidates, ()
        )
        self.assertEqual(
            extract_answer_candidates(
                DEVELOPER, allow_atomic_developer_identity=True
            ).candidates,
            (DEVELOPER,)
        )

    def test_legacy_grounding_none_and_dataclass_compatibility(self):
        self.assertIsNone(atomic_guard_preview(None))
        old = CandidatePreview("chat", (RELEASE,), 0, 1)
        self.assertIs(atomic_guard_preview(old), old)


class AtomicEvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = KnowledgeStore(self.root)
        self.cancel = threading.Event()

    def source(self, excerpt, *, title="Hollow Knight",
               url="https://example.org/source"):
        self.store.add_sources([SearchResult(title, url, excerpt)])

    def test_developer_identity_can_match_without_matching_wrong_year(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017."
        )
        maker = check_local_candidate(DEVELOPER, self.root, self.cancel)
        year = check_local_candidate(YEAR, self.root, self.cancel)
        self.assertEqual(
            maker.status, "POTENTIAL_LOCAL_MATCH_UNVERIFIED"
        )
        self.assertEqual(year.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_incorrect_developer_cannot_match_year_only(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995."
        )
        wrong = "Hollow Knight dikembangkan oleh Studio Hyacinth"
        actual = check_local_candidate(wrong, self.root, self.cancel)
        self.assertEqual(actual.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_different_year_in_same_excerpt_is_mismatch(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017."
        )
        result = check_local_candidate(YEAR, self.root, self.cancel)
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_year_in_title_but_not_excerpt_is_not_matching_evidence(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada masa lalu.",
            title="1995 Hollow Knight development",
        )
        result = check_local_candidate(YEAR, self.root, self.cancel)
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_identity_without_any_stored_sources_reports_no_evidence(self):
        result = check_local_candidate(DEVELOPER, self.root, self.cancel)
        self.assertEqual(result.status, "NO_LOCAL_EVIDENCE")

    def test_developer_source_requires_development_predicate(self):
        self.assertFalse(_matches_scope(
            DEVELOPER,
            "Hollow Knight diterbitkan oleh Team Cherry pada tahun 2017"
        ))

    def test_studio_name_must_match_as_identity(self):
        self.assertFalse(_matches_scope(
            "Hollow Knight dikembangkan oleh Studio Mudkipa",
            "Hollow Knight dikembangkan oleh Team Cherry pada 2017"
        ))

    def test_year_check_requires_development_predicate(self):
        self.assertFalse(_matches_scope(
            YEAR, "Hollow Knight dirilis pada tahun 1995."
        ))

    def test_year_check_only_gives_unverified_diagnostic(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 1995."
        )
        result = check_local_candidate(YEAR, self.root, self.cancel)
        self.assertEqual(
            result.status, "POTENTIAL_LOCAL_MATCH_UNVERIFIED"
        )

    def test_worker_accepts_two_atomic_facets_separately(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017."
        )
        result = atomic_guard_preview(
            ground_answer_candidates(COMPOUND)
        )
        worker = LocalVerificationWorker(self.root)
        self.addCleanup(worker.shutdown)
        self.assertEqual(worker.begin(result), 2)
        self.assertTrue(worker.wait_idle())
        rows = worker.snapshot().rows
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].status, "POTENTIAL_LOCAL_MATCH_UNVERIFIED")
        self.assertEqual(rows[1].status, "SCOPE_MISMATCH_NEEDS_REVIEW")

    def test_worker_does_not_promote_claim_status_or_write_source(self):
        self.source(
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017."
        )
        with self.store._connect() as db:
            before = (
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        worker = LocalVerificationWorker(self.root)
        self.addCleanup(worker.shutdown)
        preview = atomic_guard_preview(
            ground_answer_candidates(COMPOUND)
        )
        self.assertEqual(worker.begin(preview), 2)
        self.assertTrue(worker.wait_idle())
        with self.store._connect() as db:
            after = (
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        self.assertEqual(before, after)

    def test_invalid_private_developer_candidate_not_accepted(self):
        worker = LocalVerificationWorker(self.root)
        self.addCleanup(worker.shutdown)
        injected = CandidatePreview(
            "chat", (DEVELOPER + " password=SECRET",), 0, 1,
            grounding_mode=True, atomic_guard_mode=True,
        )
        self.assertEqual(worker.begin(injected), 0)
        self.assertIsNone(worker._thread)


class AtomicIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = SimpleNamespace(
            name="Satou", answer_candidates_enabled=True,
            answer_grounding_enabled=True,
            answer_atomic_guard_enabled=True,
            knowledge_enabled=False,
            answer_local_verify_enabled=False,
            answer_local_verify_autorun=False,
            enable_cloud=False, gemini_key="",
            chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
            num_ctx=4096, max_tokens=128,
            keep_alive="30m", data_dir=self.root,
            profile=False, conversation_log=False,
            companion_memory=False,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.local.chat.return_value = COMPOUND
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter(
            [COMPOUND[:55], COMPOUND[55:]]
        )
        self.ai.cloud = Mock()
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.history = []
        self.addCleanup(self.ai.shutdown_verification)

    def command(self, text):
        with redirect_stdout(io.StringIO()) as output:
            self.assertTrue(handle_command(text, self.ai))
        return output.getvalue()

    def test_local_chat_preview_shows_separate_facets(self):
        answer, backend = self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertEqual(answer, COMPOUND)
        self.assertEqual(backend, "chat")
        output = self.command("/answer-candidates 5")
        self.assertIn(DEVELOPER, output)
        self.assertIn(YEAR, output)
        self.assertNotIn("platformer", output)

    def test_manual_worker_checks_two_facets_not_one(self):
        self.settings.knowledge_enabled = True
        self.settings.answer_local_verify_enabled = True
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Hollow Knight", "https://example.org/facts",
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017.",
        )])
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIn("2 kandidat dijadwalkan",
                      self.command("/answer-verify-local"))
        self.assertTrue(self.ai._answer_local_worker.wait_idle())
        result = self.command("/answer-verify-status")
        self.assertIn("POTENTIAL_LOCAL_MATCH_UNVERIFIED", result)
        self.assertIn("SCOPE_MISMATCH_NEEDS_REVIEW", result)
        self.assertNotIn("Hollow Knight", result)

    def test_default_off_flag_retains_phase21_behavior(self):
        self.settings.answer_atomic_guard_enabled = False
        self.ai.reply("!local Jelaskan Hollow Knight")
        result = self.ai._answer_candidate_session.get()
        self.assertFalse(result.atomic_guard_mode)
        self.assertEqual(result.candidates, (COMPOUND.rstrip("."),))

    def test_grounding_off_prevents_atomic_guard(self):
        self.settings.answer_grounding_enabled = False
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertFalse(
            self.ai._answer_candidate_session.get().atomic_guard_mode
        )

    def test_manual_preview_requires_no_web_or_new_model_calls(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        before = self.ai.local.chat.call_count
        with patch("satou.cli.search_web") as web, \
             patch("satou.cli.needs_web_search") as router:
            output = self.command("/answer-candidates")
            web.assert_not_called()
            router.assert_not_called()
        self.assertIn("Atomic Quality Guard", output)
        self.assertEqual(self.ai.local.chat.call_count, before)
        self.ai.cloud.chat.assert_not_called()

    def test_new_answer_drops_old_developer_year(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.ai.local.chat.return_value = RELEASE + "."
        self.ai.reply("!local Jelaskan rilis terbaru")
        out = self.command("/answer-candidates")
        self.assertNotIn(DEVELOPER, out)
        self.assertNotIn(YEAR, out)
        self.assertIn(RELEASE, out)

    def test_reset_erases_atomic_preview(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.command("/reset")
        self.assertIn(
            "Tidak ada preview", self.command("/answer-candidates")
        )

    def test_voice_cancel_does_not_commit_partial_facets(self):
        event = threading.Event()
        generator = self.ai.reply_stream(
            "!local Jelaskan Hollow Knight", cancel=event
        )
        self.assertEqual(next(generator), COMPOUND[:55])
        event.set()
        self.assertEqual(list(generator), [])
        self.assertIn(
            "Tidak ada preview", self.command("/answer-candidates")
        )

    def test_complete_voice_stream_commits_once(self):
        chunks = list(self.ai.reply_stream("!local Jelaskan Hollow Knight"))
        self.assertEqual("".join(chunks), COMPOUND)
        out = self.command("/answer-candidates")
        self.assertIn(DEVELOPER, out)
        self.assertIn(YEAR, out)
        self.ai.cloud.chat.assert_not_called()

    def test_opted_in_autorun_only_after_full_response(self):
        self.settings.answer_local_verify_enabled = True
        self.settings.answer_local_verify_autorun = True
        self.settings.knowledge_enabled = True
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Hollow Knight", "https://example.org/facts",
            "Hollow Knight dikembangkan oleh Team Cherry pada tahun 2017.",
        )])
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertTrue(self.ai._answer_local_worker.wait_idle())
        self.assertEqual(len(self.ai._answer_local_worker.snapshot().rows), 2)


if __name__ == "__main__":
    unittest.main()
