"""v5.16 phase 2: offline, bounded read-only answer evidence worker."""
from __future__ import annotations

import io
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.core.assistant import Assistant
from satou.memory.knowledge import KnowledgeStore
from satou.research.answer_candidates import CandidatePreview, extract_answer_candidates
from satou.research.answer_local_worker import (
    LocalCheck, LocalVerificationWorker, check_local_candidate,
    format_local_status, MAX_LOCAL_JOBS,
)
from satou.tools.web_search import SearchResult


FACT = "Hollow Knight dirilis pada 2017 untuk Windows"
SECOND = "Python pertama kali dirilis pada tahun 1991"
THIRD = "Project Example diluncurkan pada 2020 untuk Windows"
FOURTH = "Project Another dirilis pada 2021 untuk Windows"


def preview(*texts):
    return CandidatePreview("chat", tuple(texts), 0, len(texts))


class LocalCheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = KnowledgeStore(self.root)
        self.cancel = threading.Event()

    def evidence(self, text, *, title="Hollow Knight", fresh_days=30,
                 now=None, url="https://example.org/game"):
        self.store.add_sources(
            [SearchResult(title, url, text)], fresh_days=fresh_days,
            now=now,
        )

    def test_local_matching_public_fact_remains_unverified(self):
        self.evidence(FACT + ".")
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.status, "POTENTIAL_LOCAL_MATCH_UNVERIFIED")
        self.assertEqual(result.evidence_items, 1)
        self.assertEqual(result.fresh_items, 1)

    def test_two_urls_same_excerpt_are_one_evidence_item(self):
        text = FACT + "."
        self.store.add_sources([
            SearchResult("Hollow Knight", "https://a.example.org/one", text),
            SearchResult("Hollow Knight", "https://b.example.org/two", text),
        ])
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.evidence_items, 1)
        self.assertEqual(result.fresh_items, 1)

    def test_expired_local_hit_never_considered_fresh(self):
        self.evidence(FACT + ".", now=int(time.time()) - 86400 * 40,
                      fresh_days=1)
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.status, "STALE_LOCAL_MATCH_UNVERIFIED")
        self.assertEqual(result.fresh_items, 0)

    def test_different_year_warns_only_scope_mismatch(self):
        self.evidence("Hollow Knight was released in 2019 for Windows.")
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.status, "SCOPE_MISMATCH_NEEDS_REVIEW")
        self.assertEqual(result.evidence_items, 1)

    def test_other_topic_does_not_create_false_match(self):
        self.evidence(
            "Python dirilis pada tahun 2017 untuk Windows.",
            title="Python programming language",
        )
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.status, "NO_LOCAL_EVIDENCE")

    def test_empty_store_reports_no_evidence(self):
        result = check_local_candidate(FACT, self.root, self.cancel)
        self.assertEqual(result.status, "NO_LOCAL_EVIDENCE")

    def test_no_existing_db_never_creates_db(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            result = check_local_candidate(FACT, directory, self.cancel)
            self.assertEqual(result.status, "UNAVAILABLE")
            self.assertFalse((directory / "satou_knowledge.db").exists())

    def test_cancelled_before_start_skips_db(self):
        self.evidence(FACT + ".")
        self.cancel.set()
        self.assertEqual(
            check_local_candidate(FACT, self.root, self.cancel).status,
            "CANCELLED",
        )

    def test_private_and_unanchored_inputs_are_rejected(self):
        for candidate in (
            FACT + " password=SYNTHETIC_VALUE",
            "Hollow Knight mungkin dirilis pada 2017",
            "Apakah Hollow Knight dirilis pada 2017?",
            "Halo! Apa kabar?",
        ):
            with self.subTest(candidate=candidate):
                result = check_local_candidate(candidate, self.root, self.cancel)
                self.assertEqual(result.status, "UNAVAILABLE")

    def test_invalid_timeout_fails_closed(self):
        self.evidence(FACT + ".")
        for seconds in (0, -1, 9, True, None):
            with self.subTest(seconds=seconds):
                self.assertEqual(check_local_candidate(
                    FACT, self.root, self.cancel, max_seconds=seconds
                ).status, "UNAVAILABLE")

    def test_path_symlink_rejected_if_available(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "alias"
            try:
                destination.symlink_to(self.root, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlink permission not available")
            result = check_local_candidate(FACT, destination, self.cancel)
            self.assertEqual(result.status, "UNAVAILABLE")

    def test_local_read_is_not_a_database_write(self):
        self.evidence(FACT + ".")
        with self.store._connect() as db:
            before = (
                db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall(),
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        check_local_candidate(FACT, self.root, self.cancel)
        with self.store._connect() as db:
            after = (
                db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall(),
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        self.assertEqual(before, after)

    def test_result_does_not_echo_query_source_or_url(self):
        self.evidence(FACT + ".")
        result = check_local_candidate(FACT, self.root, self.cancel)
        rendered = "\n".join(format_local_status(
            SimpleNamespace(rows=(result,), active=False)
        ))
        for forbidden in (FACT, "https://example.org", "Hollow Knight"):
            self.assertNotIn(forbidden, rendered)
        self.assertIn("BUKAN fact check", rendered)


class LocalWorkerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.worker = LocalVerificationWorker(
            self.root, checker=lambda *args: LocalCheck(
                0, "NO_LOCAL_EVIDENCE"
            ),
        )
        self.addCleanup(self.worker.shutdown)

    def test_schedules_three_jobs_max(self):
        self.assertEqual(
            self.worker.begin(preview(FACT, SECOND, THIRD, FOURTH)),
            MAX_LOCAL_JOBS,
        )
        self.assertTrue(self.worker.wait_idle())
        snapshot = self.worker.snapshot()
        self.assertEqual(len(snapshot.rows), MAX_LOCAL_JOBS)
        self.assertTrue(all(r.status == "NO_LOCAL_EVIDENCE"
                            for r in snapshot.rows))

    def test_repeat_submission_idempotent(self):
        calls = []
        def checker(candidate, directory, cancel):
            calls.append(candidate)
            return LocalCheck(0, "NO_LOCAL_EVIDENCE")
        self.worker._checker = checker
        first = self.worker.begin(preview(FACT, SECOND))
        self.assertEqual(first, 2)
        self.assertTrue(self.worker.wait_idle())
        second = self.worker.begin(preview(FACT, SECOND))
        self.assertEqual(second, 2)
        self.assertEqual(calls, [FACT, SECOND])

    def test_duplicate_candidates_work_once(self):
        self.assertEqual(self.worker.begin(preview(FACT, FACT, SECOND)), 2)
        self.assertTrue(self.worker.wait_idle())
        self.assertEqual(len(self.worker.snapshot().rows), 2)

    def test_stale_300_second_batch_is_evicted(self):
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        self.worker._batch_created_at -= 301
        self.assertEqual(self.worker.snapshot().rows, ())

    def test_cancel_discards_queued_work_without_restart(self):
        started = threading.Event()
        release = threading.Event()
        calls = []
        def checker(candidate, directory, cancel):
            calls.append(candidate)
            started.set()
            release.wait(timeout=1)
            return LocalCheck(0, "NO_LOCAL_EVIDENCE")
        self.worker._checker = checker
        self.worker.begin(preview(FACT, SECOND, THIRD))
        self.assertTrue(started.wait(timeout=1))
        self.worker.cancel()
        release.set()
        self.assertTrue(self.worker.wait_idle())
        self.assertTrue(all(r.status == "CANCELLED"
                            for r in self.worker.snapshot().rows))
        self.assertEqual(len(calls), 1)

    def test_old_generation_cannot_overwrite_new_answer(self):
        started = threading.Event()
        release = threading.Event()
        def checker(candidate, directory, cancel):
            if candidate == FACT:
                started.set()
                release.wait(timeout=1)
                return LocalCheck(0, "POTENTIAL_LOCAL_MATCH_UNVERIFIED", 1, 1)
            return LocalCheck(0, "NO_LOCAL_EVIDENCE")
        self.worker._checker = checker
        self.worker.begin(preview(FACT))
        self.assertTrue(started.wait(timeout=1))
        self.worker.begin(preview(SECOND))
        release.set()
        self.assertTrue(self.worker.wait_idle())
        self.assertEqual(
            self.worker.snapshot().rows,
            (LocalCheck(1, "NO_LOCAL_EVIDENCE"),),
        )

    def test_running_is_observable_without_waiting(self):
        started = threading.Event()
        release = threading.Event()
        def checker(candidate, directory, cancel):
            started.set()
            release.wait(timeout=1)
            return LocalCheck(0, "NO_LOCAL_EVIDENCE")
        self.worker._checker = checker
        self.worker.begin(preview(FACT))
        self.assertTrue(started.wait(timeout=1))
        self.assertEqual(self.worker.snapshot().rows[0].status, "RUNNING")
        release.set()
        self.assertTrue(self.worker.wait_idle())

    def test_checker_exception_becomes_safe_error(self):
        def failed(*args):
            raise RuntimeError("SECRET_FAILURE_NOT_FOR_USER")
        self.worker._checker = failed
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        rendered = str(self.worker.snapshot())
        self.assertIn("ERROR", rendered)
        self.assertNotIn("SECRET_FAILURE_NOT_FOR_USER", rendered)

    def test_invalid_preview_does_not_start_thread(self):
        value = preview(FACT + " password=FAKE")
        self.assertEqual(self.worker.begin(value), 0)
        self.assertIsNone(self.worker._thread)

    def test_unsupported_preview_origin_is_rejected(self):
        bad = CandidatePreview("private", (FACT,), 0, 1)
        self.assertEqual(self.worker.begin(bad), 0)
        self.assertIsNone(self.worker._thread)

    def test_empty_preview_never_starts_worker(self):
        self.assertEqual(self.worker.begin(preview()), 0)
        self.assertIsNone(self.worker._thread)

    def test_status_labels_are_only_allowlisted(self):
        self.worker._checker = lambda *args: LocalCheck(
            0, "SUPPORTED_BY_SOURCES", 100, 100,
        )
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        result = self.worker.snapshot().rows[0]
        self.assertEqual(result.status, "ERROR")
        self.assertLessEqual(result.evidence_items, 3)

    def test_stop_prevents_subsequent_scheduling(self):
        self.worker.shutdown()
        self.assertEqual(self.worker.begin(preview(FACT)), 0)
        self.assertFalse(self.worker.snapshot().active)

    def test_starts_single_daemon_worker_thread(self):
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        first = self.worker._thread
        self.assertTrue(first.daemon)
        self.worker.begin(preview(SECOND))
        self.assertTrue(self.worker.wait_idle())
        self.assertIs(first, self.worker._thread)

    def test_status_format_has_no_candidate_text(self):
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        value = "\n".join(format_local_status(self.worker.snapshot()))
        self.assertIn("NO_LOCAL_EVIDENCE", value)
        self.assertNotIn(FACT, value)

    def test_discard_drops_all_rows_including_completed(self):
        self.worker.begin(preview(FACT))
        self.assertTrue(self.worker.wait_idle())
        self.assertEqual(len(self.worker.snapshot().rows), 1)
        self.worker.discard()
        self.assertEqual(self.worker.snapshot().rows, ())
        self.assertTrue(self.worker.wait_idle())

    def test_no_busy_spin_on_empty_status(self):
        self.assertTrue(self.worker.wait_idle(0.01))
        self.assertEqual(self.worker.snapshot().rows, ())


class LocalVerificationIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.store = KnowledgeStore(self.directory)
        self.store.add_sources([
            SearchResult(
                "Hollow Knight release facts",
                "https://example.org/hk",
                FACT + ".",
            )
        ])
        self.settings = SimpleNamespace(
            name="Satou", answer_candidates_enabled=True,
            answer_local_verify_enabled=True,
            answer_local_verify_autorun=False,
            knowledge_enabled=True,
            enable_cloud=False, gemini_key="",
            chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
            num_ctx=4096, max_tokens=128, keep_alive="30m",
            conversation_log=False, profile=False,
            companion_memory=False, companion_auto_capture=False,
            data_dir=self.directory,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.local.chat.return_value = FACT + "."
        self.ai.cloud = Mock()
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.history = []
        self.addCleanup(self.ai.shutdown_verification)

    def run_command(self, command):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertTrue(handle_command(command, self.ai))
        return buffer.getvalue()

    def test_manual_command_starts_local_check_and_status(self):
        self.ai.reply("!local Jelaskan sejarah Hollow Knight")
        response = self.run_command("/answer-verify-local")
        self.assertIn("1 kandidat dijadwalkan", response)
        self.assertTrue(self.ai._answer_local_worker.wait_idle())
        status = self.run_command("/answer-verify-status")
        self.assertIn("POTENTIAL_LOCAL_MATCH_UNVERIFIED", status)
        self.assertNotIn(FACT, status)

    def test_manual_status_without_running_is_non_mutating(self):
        self.assertIn(
            "Belum ada pemeriksaan", self.run_command("/answer-verify-status")
        )
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))
        self.assertFalse((self.directory / "satou.db").exists())

    def test_default_off_requires_two_independent_flags(self):
        self.settings.answer_local_verify_enabled = False
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIn("belum aktif", self.run_command("/answer-verify-local"))
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))

    def test_knowledge_off_cannot_run(self):
        self.settings.knowledge_enabled = False
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIn("belum aktif", self.run_command("/answer-verify-local"))
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))

    def test_auto_run_starts_only_after_completed_text(self):
        self.settings.answer_local_verify_autorun = True
        self.ai.reply("!local Jelaskan Hollow Knight")
        worker = self.ai._answer_local_worker
        self.assertTrue(worker.wait_idle())
        self.assertEqual(
            worker.snapshot().rows[0].status,
            "POTENTIAL_LOCAL_MATCH_UNVERIFIED",
        )

    def test_auto_off_has_no_worker_even_after_chat(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))

    def test_new_chat_cancels_old_and_selects_new_candidate(self):
        self.settings.answer_local_verify_autorun = True
        self.ai.reply("!local Jelaskan Hollow Knight")
        first = self.ai._answer_local_worker
        self.assertTrue(first.wait_idle())
        self.ai.local.chat.return_value = SECOND + "."
        self.ai.reply("!local Jelaskan Python")
        self.assertTrue(first.wait_idle())
        self.assertEqual(first.snapshot().rows[0].status,
                         "NO_LOCAL_EVIDENCE")
        self.assertNotIn(FACT, str(first.snapshot()))

    def test_cancel_command_stops_old_work(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.run_command("/answer-verify-local")
        self.assertIn("dibatalkan", self.run_command("/answer-verify-cancel"))

    def test_clear_preview_cancels_worker(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.run_command("/answer-verify-local")
        self.run_command("/answer-candidates-clear")
        self.assertIn("Tidak ada preview",
                      self.run_command("/answer-candidates"))
        self.assertEqual(
            self.ai._answer_local_worker.snapshot().rows, ()
        )
        self.assertIn("Belum ada pemeriksaan",
                      self.run_command("/answer-verify-status"))

    def test_reset_discards_worker_and_preview(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.run_command("/answer-verify-local")
        self.run_command("/reset")
        self.assertIn("Tidak ada preview",
                      self.run_command("/answer-candidates"))
        self.assertEqual(
            self.ai._answer_local_worker.snapshot().rows, ()
        )
        self.assertIn("Belum ada pemeriksaan",
                      self.run_command("/answer-verify-status"))

    def test_readonly_does_not_change_sqlite_tables(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        with self.store._connect() as db:
            before = (
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        self.run_command("/answer-verify-local")
        self.assertTrue(self.ai._answer_local_worker.wait_idle())
        with self.store._connect() as db:
            after = (
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )
        self.assertEqual(before, after)
        self.ai.memory.remember_fact.assert_not_called()

    def test_voice_cancel_does_not_start_background_job(self):
        self.settings.answer_local_verify_autorun = True
        event = threading.Event()
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter([
            "Hollow Knight dirilis", " pada 2017 untuk Windows."
        ])
        generated = self.ai.reply_stream("Jelaskan Hollow Knight", cancel=event)
        self.assertEqual(next(generated), "Hollow Knight dirilis")
        event.set()
        self.assertEqual(list(generated), [])
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))

    def test_full_voice_stream_starts_background_after_done(self):
        self.settings.answer_local_verify_autorun = True
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter([
            "Hollow Knight dirilis", " pada 2017 untuk Windows."
        ])
        result = list(self.ai.reply_stream("Jelaskan Hollow Knight"))
        self.assertEqual("".join(result), FACT + ".")
        self.assertTrue(self.ai._answer_local_worker.wait_idle())

    def test_no_additional_model_web_or_cloud_from_verify_command(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        previous = self.ai.local.chat.call_count
        with patch("satou.cli.search_web") as web, \
             patch("satou.cli.needs_web_search") as router:
            self.run_command("/answer-verify-local")
            self.assertTrue(self.ai._answer_local_worker.wait_idle())
            self.run_command("/answer-verify-status")
            web.assert_not_called()
            router.assert_not_called()
        self.assertEqual(self.ai.local.chat.call_count, previous)
        self.ai.cloud.chat.assert_not_called()

    def test_exit_shuts_down_worker(self):
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.run_command("/answer-verify-local")
        with redirect_stdout(io.StringIO()):
            self.assertFalse(handle_command("/exit", self.ai))
        self.assertTrue(self.ai._answer_local_worker._stopped)

    def test_unsafe_output_cannot_create_background_job(self):
        self.settings.answer_local_verify_autorun = True
        self.ai.local.chat.return_value = FACT + "\npassword=FAKE_ONLY"
        self.ai.reply("!local Jelaskan Hollow Knight")
        self.assertIsNone(getattr(self.ai, "_answer_local_worker", None))


if __name__ == "__main__":
    unittest.main()
