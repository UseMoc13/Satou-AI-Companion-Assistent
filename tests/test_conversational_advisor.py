"""v5.15 phase 1 — synthetic local-first conversational advisor regressions."""
from __future__ import annotations

import hashlib
import io
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture, MODEL
from satou.cli import main
from satou.core.assistant import Assistant
from satou.research.conversational_advisor import (
    AdvisorIntent, _ReadOnlyKnowledge, parse_research_advisor_intent,
    research_advisor_reply,
)
from satou.tools.web_search import SearchResult


class ResearchIntentTests(unittest.TestCase):
    def test_indonesian_explicit_claim_id_sentences(self):
        samples = (
            "cek bukti klaim 13",
            "Tolong periksa klaim #13",
            "Apa kekurangan bukti untuk klaim nomor 13?",
            "Bagaimana status review klaim 13?",
            "Klaim 13 sudah cukup bukti belum?",
            "Audit claim 13",
            "bisa tinjau evidence klaim id 13?",
            "Apakah sumber klaim 13 independen?",
        )
        for phrase in samples:
            with self.subTest(phrase=phrase):
                self.assertEqual(
                    parse_research_advisor_intent(phrase),
                    AdvisorIntent(13, False)
                )

    def test_unrelated_chat_and_unidentified_claim_not_hijacked(self):
        for phrase in (
            "Halo Satou!", "Apa nama saya?", "berapa 2 + 3",
            "Ceritakan sejarah internet", "Cek bukti dari artikel ini",
            "Periksa klaim Hollow Knight dirilis tahun 2017",
            "Kapan game terbarunya dirilis?",
            "Apa itu bukti penelitian?", "klaim 13 ada berapa?",
            "Halo, aku punya klaim 13 dan ingin ngobrol.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_research_advisor_intent(phrase))

    def test_explicit_overrides_slash_commands_never_intercepted(self):
        for phrase in (
            "/research-assessment 13", "/research cek klaim 13",
            "/research-export 13 json",
            "!cloud cek klaim 13", "!local periksa klaim 13",
            "!fast apa bukti klaim 13",
        ):
            self.assertIsNone(parse_research_advisor_intent(phrase))

    def test_reject_long_inputs_unsafe_digits_and_types(self):
        for phrase in (
            "cek klaim 00000000000000000000000013",
            "cek klaim -1", "cek klaim ١٣",
            "cek klaim 13-14", "cek klaim 13/14",
            "cek klaim 13.5",
            "cek klaim 13 " + ("x" * 300),
            "", None, 13, b"cek klaim 13",
        ):
            with self.subTest(phrase=str(phrase)):
                self.assertIsNone(parse_research_advisor_intent(phrase))

    def test_ambiguous_two_claim_ids_not_silently_merged(self):
        self.assertEqual(
            parse_research_advisor_intent(
                "Tolong cek klaim 13 dan klaim 14, mana yang lebih kuat?"
            ), AdvisorIntent(0, True)
        )

    def test_same_claim_repeated_is_not_ambiguous(self):
        self.assertEqual(
            parse_research_advisor_intent(
                "Cek bukti klaim 13 dan sumber klaim 13"
            ), AdvisorIntent(13, False)
        )

    def test_truth_wording_gets_unverified_guidance_not_fact_promotion(self):
        intent = parse_research_advisor_intent(
            "Apakah klaim 13 benar?"
        )
        self.assertEqual(intent, AdvisorIntent(13, False))

    def test_plain_mention_avoid_guessing_implicit_claim(self):
        self.assertIsNone(
            parse_research_advisor_intent(
                "Ceritakan apa yang kamu tahu tentang klaim Hollow Knight."
            )
        )


class ResearchAdvisorRuntimeTests(QueueFixture):
    def setUp(self):
        super().setUp()
        self.settings.research_advisor_enabled = True
        self.settings.enable_cloud = True
        self.settings.name = "Satou"
        self.settings.workspace = self.directory
        self.settings.web_search_mode = "manual"
        self.settings.web_router_mode = "smart"
        # QueueFixture only models research settings. The full CLI smart
        # router also expects the ordinary chat configuration values.
        self.settings.chat_model = MODEL
        self.settings.num_ctx = 4096
        self.settings.keep_alive = "30m"
        self.assistant = Assistant.__new__(Assistant)
        self.assistant.settings = self.settings
        self.assistant.local = Mock()
        self.assistant.cloud = Mock()
        self.assistant.memory = Mock()
        self.assistant.history = []

    def _snapshot(self):
        with self.knowledge._connect() as db:
            tables = [r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "ORDER BY name"
            )]
            tracked = (
                "knowledge_items", "knowledge_sources",
                "knowledge_claims", "knowledge_claim_evidence",
                "knowledge_evidence_reviews",
                "knowledge_source_provenance",
                "knowledge_source_dependency_reviews",
                "knowledge_research_jobs",
            )
            return {
                "tables": tables,
                **{table: db.execute(
                    "SELECT * FROM " + table
                ).fetchall() for table in tracked if table in tables}
            }

    def test_advisor_uses_real_bounded_assessment(self):
        response = research_advisor_reply(
            "cek bukti klaim 3", self.settings
        )
        self.assertIn("klaim #3", response)
        self.assertIn("Evidence tertaut: 1", response)
        self.assertIn("review lokal terkini: 1", response)
        self.assertIn("Bukti tertaut/review lokal masih terbatas.", response)
        self.assertIn("Independensi sumber belum bisa disimpulkan.", response)
        self.assertIn("UNVERIFIED", response)
        self.assertIn("/research-assessment 3", response)
        self.assertNotIn("Hollow Knight", response)
        self.assertNotIn("https://", response)
        self.assertNotIn("entails", response)

    def test_no_changes_to_existing_database_or_schema(self):
        before = self._snapshot()
        research_advisor_reply("apa kekurangan bukti untuk klaim 3?", self.settings)
        self.assertEqual(before, self._snapshot())

    def test_no_new_database_or_directory_when_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.settings.data_dir = Path(folder)
            response = research_advisor_reply(
                "cek bukti klaim 3", self.settings
            )
            self.assertIn("belum dapat diaudit", response)
            self.assertFalse((Path(folder) / "satou_knowledge.db").exists())
            self.assertFalse((Path(folder) / "research_reports").exists())

    def test_read_only_adapter_does_not_create_missing_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            # sqlite3.Connection.__exit__ commits but DOES NOT CLOSE.
            # On Windows the temporary directory cannot be removed while
            # that database file is held open.
            with closing(sqlite3.connect(data / "satou_knowledge.db")) as db:
                db.execute("CREATE TABLE marker (v INTEGER)")
                db.execute("INSERT INTO marker VALUES (7)")
                db.commit()
            self.settings.data_dir = data
            response = research_advisor_reply(
                "periksa klaim 3", self.settings
            )
            self.assertIn("belum dapat diaudit", response)
            with closing(sqlite3.connect(data / "satou_knowledge.db")) as db:
                tables = [r[0] for r in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )]
                self.assertEqual(tables, ["marker"])
                self.assertEqual(db.execute(
                    "SELECT v FROM marker"
                ).fetchone()[0], 7)

    def test_sqlite_query_only_forbids_direct_writes(self):
        with _ReadOnlyKnowledge(self.directory)._connect() as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute(
                    "INSERT INTO knowledge_items "
                    "(fingerprint,title,excerpt,created_at,last_seen_at,fresh_until) "
                    "VALUES ('hash','t','excerpt',1,1,1)"
                )
            self.assertEqual(
                db.execute("PRAGMA query_only").fetchone()[0], 1
            )

    def test_does_not_invoke_ollama_gemini_web_or_tools(self):
        before = self._snapshot()
        response, backend = self.assistant.reply(
            "Apakah sumber klaim 3 independen?"
        )
        self.assertEqual(backend, "research-advisor")
        self.assertIn("Independensi", response)
        self.assistant.local.chat.assert_not_called()
        self.assistant.cloud.chat.assert_not_called()
        self.assistant.memory.log.assert_not_called()
        self.assistant.memory.remember_fact.assert_not_called()
        self.assertEqual(self.assistant.history, [])
        self.assertEqual(before, self._snapshot())

    def test_stream_uses_same_deterministic_advisor_without_history(self):
        before = self._snapshot()
        parts = list(self.assistant.reply_stream(
            "apa kekurangan bukti untuk klaim 3"
        ))
        self.assertEqual(len(parts), 1)
        self.assertIn("Audit lokal klaim #3", parts[0])
        self.assistant.local.chat_stream.assert_not_called()
        self.assistant.local.chat.assert_not_called()
        self.assistant.cloud.chat.assert_not_called()
        self.assistant.memory.log.assert_not_called()
        self.assertEqual(self.assistant.history, [])
        self.assertEqual(before, self._snapshot())

    def test_cancelled_voice_stream_does_not_yield_or_save(self):
        cancel = threading.Event()
        cancel.set()
        data = list(self.assistant.reply_stream(
            "cek klaim 3", cancel=cancel
        ))
        self.assertEqual(data, [])
        self.assistant.local.chat_stream.assert_not_called()
        self.assertEqual(self.assistant.history, [])

    def test_vanilla_chat_disabled_flag_falls_through(self):
        self.settings.research_advisor_enabled = False
        self.assertIsNone(research_advisor_reply(
            "cek bukti klaim 3", self.settings
        ))
        self.assertIsNone(research_advisor_reply(
            "Halo", self.settings
        ))

    def test_settings_disabled_knowledge_or_claims_no_db_activity(self):
        for key in ("knowledge_enabled", "knowledge_claims_enabled"):
            with self.subTest(key=key):
                prior = getattr(self.settings, key)
                setattr(self.settings, key, False)
                with patch(
                    "satou.research.conversational_advisor._ReadOnlyKnowledge"
                ) as read:
                    response = research_advisor_reply(
                        "cek bukti klaim 3", self.settings
                    )
                self.assertIn("belum siap", response)
                read.assert_not_called()
                setattr(self.settings, key, prior)

    def test_multiple_claims_returns_guidance_without_query(self):
        with patch(
            "satou.research.conversational_advisor._ReadOnlyKnowledge"
        ) as read:
            response = research_advisor_reply(
                "cek klaim 2 dan klaim 3", self.settings
            )
        self.assertIn("lebih dari satu Claim ID", response)
        read.assert_not_called()

    def test_private_candidate_rejected_without_exposing_text(self):
        secret = "My private password=DO-NOT-PRINT is a sensitive fact"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(secret.encode()).hexdigest(), secret, MODEL)
            )
            cid = db.execute(
                "SELECT MAX(id) FROM knowledge_claims"
            ).fetchone()[0]
        response = research_advisor_reply(
            f"cek bukti klaim {cid}", self.settings
        )
        self.assertIn("belum dapat diaudit", response)
        self.assertNotIn("DO-NOT-PRINT", response)
        self.assertNotIn("password", response)

    def test_non_candidate_claim_rejected_without_detail_leak(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET status='supported' WHERE id=3"
            )
        response = research_advisor_reply(
            "Cek bukti klaim 3", self.settings
        )
        self.assertIn("belum dapat diaudit", response)
        self.assertNotIn("Hollow Knight", response)

    def test_unlinked_search_result_is_not_evidence(self):
        self.knowledge.add_sources([
            SearchResult(
                "Unlinked Synthetic",
                "https://unlinked.example.org/new",
                "Another unrelated synthetic topic with unique words and data."
            )
        ])
        response = research_advisor_reply(
            "tinjau sumber klaim 3", self.settings
        )
        self.assertIn("Evidence tertaut: 1", response)

    def test_one_evidence_multiple_urls_does_not_fake_independence(self):
        self.knowledge.add_sources([
            SearchResult(
                "Duplicated Source",
                "https://mirror.example.org/record",
                "Hollow Knight is a 2D action adventure."
            )
        ])
        response = research_advisor_reply(
            "cek bukti klaim 3", self.settings
        )
        self.assertIn("Evidence tertaut: 1", response)
        self.assertIn("URL untuk evidence diperiksa: 2", response)
        self.assertIn("Ada indikasi hubungan antarsumber", response)
        self.assertIn("Independensi sumber belum terverifikasi", response)
        self.assertNotIn("sumber terbukti independen", response)

    def test_no_research_queue_or_export_files_created(self):
        before = self._snapshot()
        response = research_advisor_reply("audit klaim 3", self.settings)
        self.assertIn("Perintah ini tidak dijalankan otomatis", response)
        self.assertFalse((self.directory / "research_reports").exists())
        self.assertEqual(before, self._snapshot())

    def test_main_cli_smart_web_router_is_not_consulted(self):
        fake = Mock()
        fake.reply.return_value = ("Audit lokal aman", "research-advisor")
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("satou.cli.needs_web_search") as router, \
                patch("satou.cli.search_web") as search, \
                patch("builtins.input", side_effect=[
                    "cek bukti klaim 3", "/exit"
                ]), patch("sys.argv", ["satou"]), redirect_stdout(output):
            main()
        self.assertIn("[research-advisor] > Audit lokal aman", output.getvalue())
        router.assert_not_called()
        search.assert_not_called()
        fake.reply.assert_called_once_with("cek bukti klaim 3")

    def test_no_interception_when_advisor_flag_false_smart_router_unchanged(self):
        self.settings.research_advisor_enabled = False
        fake = Mock()
        fake.reply.return_value = ("Normal reply", "chat")
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("satou.cli.needs_web_search", return_value=False) as router, \
                patch("builtins.input", side_effect=[
                    "cek bukti klaim 3", "/exit"
                ]), patch("sys.argv", ["satou"]), redirect_stdout(output):
            main()
        router.assert_called_once()
        fake.reply.assert_called_once()

    def test_no_interception_for_regular_question_even_when_enabled(self):
        fake = Mock()
        fake.reply.return_value = ("Normal reply", "chat")
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("satou.cli.needs_web_search", return_value=False) as router, \
                patch("builtins.input", side_effect=[
                    "Kapan game terbaru rilis?", "/exit"
                ]), patch("sys.argv", ["satou"]), redirect_stdout(output):
            main()
        router.assert_called_once()
        fake.reply.assert_called_once()

    def test_existing_explicit_cloud_override_stays_untouched(self):
        self.assertIsNone(parse_research_advisor_intent(
            "!cloud cek bukti klaim 3"
        ))


if __name__ == "__main__":
    unittest.main()
