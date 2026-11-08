"""E1 offline tests: evidence age/coverage are NOT truth, fixed public 3-arm probe.

No GPU, external web, live model, private data export, or writes from commands.
Test fixtures may create a synthetic SQLite knowledge database in temp dirs.
"""
from __future__ import annotations

import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.knowledge import KnowledgeStore
from satou.memory.semantic import SemanticKnowledgeIndex
from satou.tools.web_search import SearchResult
from satou.tools.knowledge_integrity_audit import knowledge_integrity_audit, ReadonlyKnowledgeStore
from scripts.e1_grounding_probe import (
    CASES, _CONTRACT, case_by_id, variants, run_probe,
    main, load_optional_local_context,
)


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = SimpleNamespace(
            data_dir=self.root, knowledge_enabled=True,
            embed_model="embeddinggemma",
        )

    def test_disabled_is_noop_and_no_db_created(self):
        self.settings.knowledge_enabled = False
        report = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("tidak aktif", report)
        self.assertFalse((self.root / "satou_knowledge.db").exists())

    def test_missing_db_is_noop_no_path_or_schema_writes(self):
        contents = tuple(self.root.iterdir())
        out = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("belum ada", out)
        self.assertEqual(tuple(self.root.iterdir()), contents)

    def test_missing_data_dir_never_makes_untrusted_path(self):
        self.settings.data_dir = None
        self.assertIn("tidak tersedia", " ".join(knowledge_integrity_audit(self.settings)))

    def test_empty_existing_store_has_zero_but_never_verified(self):
        KnowledgeStore(self.root)
        out = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("Catatan: 0", out)
        self.assertIn("BELUM DIPERIKSA", out)
        self.assertNotIn("BENAR: 0", out)

    def test_one_fresh_note_and_one_url_still_not_truth(self):
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Public title", "https://example.org/one",
            "Some public statement that might still be inaccurate.",
        )], now=1000, fresh_days=1)
        out = "\n".join(knowledge_integrity_audit(self.settings, now=1001))
        self.assertIn("Catatan: 1 | tautan sumber: 1", out)
        self.assertIn("Fresh: 1 | kedaluwarsa: 0", out)
        self.assertIn("Kredibilitas penerbit: BELUM DINILAI", out)
        self.assertIn("Dukungan terhadap klaim akhir: BELUM DIPERIKSA", out)

    def test_stale_age_is_not_falsehood_claim(self):
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Old public", "https://example.org/old",
            "A statement from old public documentation.",
        )], now=1000, fresh_days=1)
        out = "\n".join(knowledge_integrity_audit(self.settings, now=90000))
        self.assertIn("Fresh: 0 | kedaluwarsa: 1", out)
        self.assertIn("umur data, bukan akurasi", out)

    def test_two_url_links_same_excerpt_are_one_evidence_not_two_verifications(self):
        store = KnowledgeStore(self.root)
        store.add_sources([
            SearchResult("One", "https://example.org/one", "Duplicate public excerpt"),
            SearchResult("Two", "https://other.org/two", "Duplicate public excerpt"),
        ], now=1000, fresh_days=10)
        out = "\n".join(knowledge_integrity_audit(self.settings, now=1100))
        self.assertIn("Catatan: 1 | tautan sumber: 2", out)
        self.assertIn("URL berbeda tidak otomatis sumber independen", out)

    def test_unlinked_orphan_is_reported_not_deleted(self):
        store = KnowledgeStore(self.root)
        with store._connect() as db:
            db.execute(
                "INSERT INTO knowledge_items "
                "(fingerprint,title,excerpt,created_at,last_seen_at,fresh_until) "
                "VALUES(?,?,?,?,?,?)",
                ("key1", "Orphan", "Only synthetic excerpt", 1, 1, 200000),
            )
        out = "\n".join(knowledge_integrity_audit(self.settings, now=2))
        self.assertIn("Catatan tanpa tautan sumber: 1", out)
        with store._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM knowledge_items").fetchone()[0], 1)

    def test_malformed_transport_link_is_coverage_not_credibility(self):
        store = KnowledgeStore(self.root)
        with store._connect() as db:
            db.execute(
                "INSERT INTO knowledge_items "
                "(fingerprint,title,excerpt,created_at,last_seen_at,fresh_until) "
                "VALUES(?,?,?,?,?,?)",
                ("key2", "Title", "Synthetic excerpt", 1, 1, 99999),
            )
            ident = db.execute("SELECT id FROM knowledge_items").fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_sources "
                "(knowledge_id,url,source_title,first_seen_at,last_seen_at) "
                "VALUES(?,?,?,?,?)",
                (ident, "http://wrong.local/path?token=SECRET", "secret", 1, 1),
            )
        out = "\n".join(knowledge_integrity_audit(self.settings, now=2))
        self.assertIn("non-HTTPS/invalid dasar: 1", out)
        self.assertNotIn("SECRET", out)
        self.assertNotIn("wrong.local", out)
        self.assertNotIn("synthetic excerpt", out.casefold())

    def test_index_count_is_model_specific_and_not_truth(self):
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Title", "https://example.com/a", "A known test excerpt for indexing.",
        )])
        idx = SemanticKnowledgeIndex(store)
        with store._connect() as db:
            ident = db.execute("SELECT id FROM knowledge_items").fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_embeddings "
                "(knowledge_id,model,dimensions,vector_json,created_at) "
                "VALUES(?,?,?,?,?)", (ident, "embeddinggemma", 2, "[0.6,0.8]", 1),
            )
        report = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("model terpilih: 1", report)
        self.assertIn("bukan bukti kebenaran", report)
        self.settings.embed_model = "other-embed"
        report = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("model terpilih: 0", report)

    def test_audit_does_not_mutate_sqlite_database(self):
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Title", "https://example.org/test", "Public assertion to audit without writes.",
        )])
        path = store.path
        before = path.read_bytes()
        with closing(sqlite3.connect(path)) as db:
            before_tables = db.execute(
                "SELECT name FROM sqlite_master ORDER BY name"
            ).fetchall()
        knowledge_integrity_audit(self.settings)
        self.assertEqual(path.read_bytes(), before)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute(
                "SELECT name FROM sqlite_master ORDER BY name"
            ).fetchall(), before_tables)

    def test_audit_explicitly_closes_connection_on_success(self):
        """Windows cannot delete a temp SQLite DB until every handle closes."""
        KnowledgeStore(self.root)
        native_connect = sqlite3.connect
        created = []

        class TrackedConnection:
            def __init__(self, *args, **kwargs):
                self._db = native_connect(*args, **kwargs)
                self.closed = False

            def execute(self, *args, **kwargs):
                return self._db.execute(*args, **kwargs)

            def close(self):
                self._db.close()
                self.closed = True

        def tracked_connect(*args, **kwargs):
            item = TrackedConnection(*args, **kwargs)
            created.append(item)
            return item

        with patch("satou.tools.knowledge_integrity_audit.sqlite3.connect",
                   side_effect=tracked_connect):
            report = knowledge_integrity_audit(self.settings)
        self.assertIn("Catatan: 0", " ".join(report))
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].closed)

    def test_audit_closes_connection_on_early_return_and_sql_error(self):
        """Both invalid-schema return and malformed DB must release file."""
        native_connect = sqlite3.connect
        created = []

        class TrackedConnection:
            def __init__(self, *args, **kwargs):
                self._db = native_connect(*args, **kwargs)
                self.closed = False

            def execute(self, *args, **kwargs):
                return self._db.execute(*args, **kwargs)

            def close(self):
                self._db.close()
                self.closed = True

        def tracked_connect(*args, **kwargs):
            item = TrackedConnection(*args, **kwargs)
            created.append(item)
            return item

        path = self.root / "satou_knowledge.db"
        with closing(native_connect(path)) as db:
            db.execute("CREATE TABLE unrelated (id INTEGER)")

        with patch("satou.tools.knowledge_integrity_audit.sqlite3.connect",
                   side_effect=tracked_connect):
            output = knowledge_integrity_audit(self.settings)
        self.assertIn("skema knowledge tidak lengkap", " ".join(output))
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].closed)

        path.write_bytes(b"not a sqlite database")
        created.clear()
        with patch("satou.tools.knowledge_integrity_audit.sqlite3.connect",
                   side_effect=tracked_connect):
            output = knowledge_integrity_audit(self.settings)
        self.assertIn("gagal membaca data lokal", " ".join(output))
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].closed)

    def test_corrupt_db_returns_generic_error_not_raw_bytes(self):
        path = self.root / "satou_knowledge.db"
        path.write_bytes(b"Not sqlite SECRET_USER_TEXT")
        out = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("gagal membaca", out)
        self.assertNotIn("SECRET", out)

    def test_wrong_schema_returns_unknown_not_zero_bad_facts(self):
        path = self.root / "satou_knowledge.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE unrelated (id INTEGER)")
        out = "\n".join(knowledge_integrity_audit(self.settings))
        self.assertIn("tidak lengkap", out)

    def test_symlinked_knowledge_file_is_rejected_if_supported(self):
        outside = self.root / "outside.db"
        outside.write_bytes(b"SECRET")
        target = self.root / "satou_knowledge.db"
        try:
            target.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink permissions unavailable")
        self.assertIn("symlink ditolak", " ".join(knowledge_integrity_audit(self.settings)))

    def test_cli_knowledge_audit_does_not_call_model_web_or_sensor(self):
        store = KnowledgeStore(self.root)
        store.add_sources([SearchResult(
            "Public", "https://example.org/one", "A public test-only excerpt.",
        )])
        ai = Mock()
        ai.settings = self.settings
        with patch("satou.cli.search_web") as fetch, \
             patch("builtins.input") as consent, \
             redirect_stdout(io.StringIO()) as out:
            result = handle_command("/knowledge-audit", ai)
        self.assertTrue(result)
        self.assertIn("Knowledge Audit E1", out.getvalue())
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        fetch.assert_not_called()
        consent.assert_not_called()


class GroundingProbeTests(unittest.TestCase):
    def test_public_case_set_is_small_and_source_anchored(self):
        self.assertEqual(len(CASES), 3)
        self.assertEqual(len({c.id for c in CASES}), 3)
        for case in CASES:
            self.assertTrue(case.source_urls)
            self.assertTrue(all(s.startswith("https://") for s in case.source_urls))
            self.assertTrue(case.review_rubric)
            self.assertLess(len(case.source_summary), 1000)

    def test_named_cases_cover_failed_release_and_sql_facts(self):
        self.assertIn("Switch", case_by_id("hk_release").source_summary)
        self.assertIn("TIDAK otomatis unik", case_by_id("sql_foreign_key").source_summary)
        self.assertIn("NULL", case_by_id("sql_primary_key").source_summary)

    def test_bad_case_id_is_rejected(self):
        with self.assertRaises(ValueError):
            case_by_id("unknown")

    def test_no_evidence_has_two_distinct_arms(self):
        items = variants(CASES[0])
        self.assertEqual([x[0] for x in items],
                         ["model_only", "curated_public_reference"])
        self.assertEqual(items[0][1], "")
        self.assertNotEqual(items[1][1], "")

    def test_provided_local_evidence_has_three_arms(self):
        items = variants(CASES[0], "LOCAL UNVERIFIED EVIDENCE")
        self.assertEqual([x[0] for x in items],
                         ["model_only", "local_unverified",
                          "curated_public_reference"])
        self.assertEqual(items[1][1], "LOCAL UNVERIFIED EVIDENCE")

    def test_empty_local_evidence_cannot_be_mislabeled_as_retrieved(self):
        self.assertEqual(len(variants(CASES[0], "")), 2)
        self.assertEqual(len(variants(CASES[0], "   ")), 2)

    def test_contract_is_identical_for_every_arm_and_history_is_isolated(self):
        client = Mock()
        client.chat.return_value = "Jawaban tes pendek."
        client.last_done_reason = "stop"
        rows = run_probe(CASES[0], "qwen3.5:2b", client,
                         local_context="SOURCE_EVIDENCE")
        self.assertEqual(len(rows), 3)
        self.assertEqual(client.chat.call_count, 3)
        messages = [call.args[1] for call in client.chat.call_args_list]
        for msg in messages:
            self.assertEqual(msg[0], {"role": "system", "content": _CONTRACT})
            self.assertEqual(msg[-1]["role"], "user")
            self.assertEqual(msg[-1]["content"], CASES[0].question)
            self.assertTrue(all(m["role"] != "assistant" for m in msg))
        self.assertEqual(len(messages[0]), 2)
        self.assertEqual(len(messages[1]), 3)
        self.assertEqual(len(messages[2]), 3)
        self.assertTrue(all(x["accuracy_score"] is None for x in rows))
        self.assertTrue(all(x["human_review_required"] for x in rows))

    def test_no_print_raw_answers_unless_explicit(self):
        client = Mock()
        client.chat.return_value = "SECRET answer text"
        client.last_done_reason = "stop"
        log = []
        rows = run_probe(CASES[0], "qwen3.5:2b", client,
                         emit=log.append, show_answers=False)
        self.assertEqual(log, [])
        self.assertNotIn("SECRET", repr(rows))
        run_probe(CASES[0], "qwen3.5:2b", client,
                  emit=log.append, show_answers=True)
        self.assertIn("SECRET", "\n".join(log))

    def test_max_three_calls_and_bounded_options(self):
        client = Mock()
        client.chat.return_value = "Jawaban."
        client.last_done_reason = "stop"
        run_probe(CASES[1], "qwen3.5:2b", client, local_context="local")
        for call in client.chat.call_args_list:
            self.assertEqual(call.kwargs, {
                "num_ctx": 4096, "max_tokens": 128,
                "keep_alive": "30s",
            })
        self.assertEqual(client.chat.call_count, 3)

    def test_unconfirmed_reason_must_not_be_reported_confirmed(self):
        client = Mock()
        client.chat.return_value = "Text"
        client.last_done_reason = None
        row = run_probe(CASES[0], "qwen3.5:2b", client)[0]
        self.assertEqual(row["status"], "completion_unconfirmed")

    def test_default_cli_lists_without_ollama_or_private_knowledge(self):
        with patch("satou.providers.ollama.Ollama") as ctor, \
             patch("satou.settings.Settings") as settings, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([]), 0)
        ctor.assert_not_called()
        settings.assert_not_called()
        self.assertIn("OFFLINE_LIST", output.getvalue())
        self.assertIn("Tidak ada model", output.getvalue())

    def test_explicit_run_is_loopback_only_and_two_calls_by_default(self):
        fake = Mock()
        fake.chat.return_value = "Answer"
        fake.last_done_reason = "stop"
        with patch("satou.providers.ollama.Ollama", return_value=fake) as ctor, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--run", "--model", "qwen3.5:2b"]), 0)
        ctor.assert_called_once_with("http://127.0.0.1:11434", timeout=120)
        self.assertEqual(fake.chat.call_count, 2)
        self.assertIn("skor akurasi=tidak dihitung", output.getvalue())

    def test_live_local_arm_requires_explicit_flag(self):
        fake = Mock()
        fake.chat.return_value = "Safe"
        fake.last_done_reason = "stop"
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             patch("scripts.e1_grounding_probe.load_optional_local_context",
                   return_value="CURRENT_LOCAL_UNVERIFIED") as loader, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main([
                "--run", "--model", "qwen3.5:2b", "--with-local-knowledge"
            ]), 0)
        loader.assert_called_once()
        self.assertEqual(fake.chat.call_count, 3)

    def test_unavailable_local_context_is_not_faked_or_loaded(self):
        fake = Mock()
        fake.chat.return_value = "Safe"
        fake.last_done_reason = "stop"
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             patch("scripts.e1_grounding_probe.load_optional_local_context",
                   return_value=None), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--run", "--model", "qwen3.5:2b", "--with-local-knowledge"
            ]), 0)
        self.assertEqual(fake.chat.call_count, 2)
        self.assertIn("TIDAK TERSEDIA", output.getvalue())

    def test_run_without_model_is_rejected_before_any_model(self):
        with patch("satou.providers.ollama.Ollama") as ctor, \
             redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(["--run"])
        ctor.assert_not_called()

    def test_invalid_model_rejected_before_any_call(self):
        with patch("satou.providers.ollama.Ollama") as ctor:
            with self.assertRaises(SystemExit):
                main(["--run", "--model", "qwen;ollama stop"])
        ctor.assert_not_called()

    def test_local_private_db_requires_explicit_run(self):
        with self.assertRaises(SystemExit):
            main(["--with-local-knowledge"])
        with self.assertRaises(SystemExit):
            main(["--show-answers"])

    def test_missing_local_knowledge_db_never_creates_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = Mock()
            settings = SimpleNamespace(
                data_dir=root, knowledge_enabled=True,
                knowledge_context_enabled=True,
            )
            with patch("satou.settings.Settings", return_value=settings), \
                 patch("satou.tools.knowledge_manager.knowledge_context") as retrieval:
                self.assertIsNone(load_optional_local_context(CASES[0], client))
            retrieval.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])


    def test_readonly_store_disallows_ddl_and_insert(self):
        # Probe test creates its own isolated store to avoid shared state.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = KnowledgeStore(root)
            readonly = ReadonlyKnowledgeStore(original.path)
            with readonly._connect() as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("CREATE TABLE forbidden (id INTEGER)")
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("INSERT INTO knowledge_items "
                               "(fingerprint,title,excerpt,created_at,last_seen_at,fresh_until) "
                               "VALUES('X','X','X',1,1,1)")

    def test_optional_local_lexical_context_reads_existing_db_without_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = KnowledgeStore(root)
            store.add_sources([SearchResult(
                "Primary Key tutorial", "https://example.org/primary",
                "Primary key uniquely identifies a database row and cannot be NULL.",
            )])
            original_bytes = store.path.read_bytes()
            settings = SimpleNamespace(
                data_dir=root, knowledge_enabled=True,
                knowledge_context_enabled=True,
                knowledge_semantic_enabled=False,
                knowledge_retrieval_mode="lexical",
            )
            client = Mock()
            with patch("satou.settings.Settings", return_value=settings):
                context = load_optional_local_context(
                    case_by_id("sql_primary_key"), client
                )
            self.assertIsNotNone(context)
            self.assertIn("Primary Key tutorial", context)
            self.assertEqual(store.path.read_bytes(), original_bytes)
            client.embed.assert_not_called()

    def test_optional_existing_hybrid_index_queries_with_ttl_zero_no_db_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = KnowledgeStore(root)
            store.add_sources([SearchResult(
                "Hollow Knight official release", "https://example.org/hollow",
                "Hollow Knight Windows first release, then Nintendo Switch later.",
            )])
            SemanticKnowledgeIndex(store)
            with store._connect() as db:
                ident = db.execute("SELECT id FROM knowledge_items").fetchone()[0]
                db.execute(
                    "INSERT INTO knowledge_embeddings "
                    "(knowledge_id,model,dimensions,vector_json,created_at) "
                    "VALUES(?,?,?,?,?)",
                    (ident, "embeddinggemma", 2, "[0.8,0.6]", 1),
                )
            original_bytes = store.path.read_bytes()
            settings = SimpleNamespace(
                data_dir=root, knowledge_enabled=True,
                knowledge_context_enabled=True,
                knowledge_semantic_enabled=True,
                knowledge_retrieval_mode="hybrid",
                embed_model="embeddinggemma",
            )
            client = Mock()
            client.embed.return_value = [0.8, 0.6]
            with patch("satou.settings.Settings", return_value=settings):
                context = load_optional_local_context(
                    case_by_id("hk_release"), client
                )
            self.assertIsNotNone(context)
            self.assertEqual(store.path.read_bytes(), original_bytes)
            client.embed.assert_called_once()
            self.assertEqual(client.embed.call_args.kwargs["keep_alive"], "0")

    def test_local_read_optout_does_not_touch_settings(self):
        fake = Mock()
        fake.chat.return_value = "Mock"
        fake.last_done_reason = "stop"
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             patch("satou.settings.Settings") as settings, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--run", "--model", "qwen3.5:2b"]), 0)
        settings.assert_not_called()

    def test_local_provider_failure_prints_no_private_exception(self):
        fake = Mock()
        fake.chat.side_effect = RuntimeError("SECRET API KEY local text")
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             patch("sys.stderr", new_callable=io.StringIO) as errors, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--run", "--model", "qwen3.5:2b"]), 2)
        self.assertIn("LOCAL_ERROR", errors.getvalue())
        self.assertNotIn("SECRET", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
