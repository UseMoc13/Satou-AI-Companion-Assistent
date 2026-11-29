"""C3.3 offline tests: read-only, bounded Capri/shared memory source audit.

All SQLite databases are synthetically created in a temporary directory.
No user's DB, Groq, web, avatar, TTS or local LLM is accessed.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from satou.memory.capri_manual_consent_h39ne1e7k import (
    CapriMemoryConsent, validate_capri_memory_request,
)
from satou.memory.capri_memory_audit_c3c import (
    _MAX_SCAN, _open_readonly, audit_capri_memory_sources,
)

_NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def _date(days: int) -> str:
    return (_NOW - timedelta(days=days)).isoformat()


class ReadOnlyCapriProvenanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name)
        self.manual = CapriMemoryConsent(
            self.data_dir / "capri_manual_context.db"
        )

    def _add_manual(self, subject="Aku suka kopi", kind="preference"):
        review = self.manual.handle(
            {"character": "capri", "action": "prepare_add",
             "kind": kind, "subject": subject}, character="capri")
        self.manual.handle(
            {"character": "capri", "action": "confirm",
             "token": review["token"], "challenge": review["challenge"]},
            character="capri")
        with closing(sqlite3.connect(self.data_dir / "capri_manual_context.db")) as db, db:
            db.execute(
                "UPDATE capri_manual_facts SET updated_at=?,created_at=? "
                "WHERE subject=?", (_date(1), _date(3), subject))

    def _legacy_schema(self):
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS managed_memory("
                "id INTEGER PRIMARY KEY,scope TEXT,character TEXT,"
                "category TEXT,title TEXT,content TEXT,"
                "created_at TEXT,updated_at TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS companion_facts("
                "id INTEGER PRIMARY KEY,owner TEXT,key TEXT,value TEXT,"
                "created_at TEXT,updated_at TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS memories("
                "id INTEGER PRIMARY KEY,content TEXT,created_at TEXT)"
            )

    def _managed(self, scope, character, category, content, days=100):
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute(
                "INSERT INTO managed_memory "
                "(scope,character,category,title,content,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (scope, character, category, "Synthetic title", content,
                 _date(days), _date(days)))

    def _legacy(self, owner, key, value, days=7):
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute(
                "INSERT INTO companion_facts "
                "(owner,key,value,created_at,updated_at) VALUES (?,?,?,?,?)",
                (owner, key, value, _date(days), _date(days)))

    def _audit(self):
        return audit_capri_memory_sources(self.data_dir, now=_NOW)

    def test_all_sources_and_metadata_no_fact_content(self):
        self._add_manual()
        self._legacy_schema()
        self._managed("shared", "", "preference", "Aku suka kopi")
        self._managed("character", "capri", "preference",
                      "Aku tidak suka kopi", days=45)
        self._legacy("user", "likes", "Aku suka kopi", days=180)
        self._legacy("assistant:capri", "project", "Aku belajar coding")
        self._legacy("assistant", "likes", "RAHASIA HANYA SATOU")
        self._managed("character", "satou", "note", "RAHASIA LAIN SATOU")
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute(
                "INSERT INTO memories(content,created_at) VALUES (?,?)",
                ("UNSCOPED PRIVATE VALUE", _date(15)))
        report = self._audit()
        self.assertEqual(report["stage"], "audit")
        self.assertTrue(report["read_only"])
        self.assertEqual(report["scope"], "capri_shared_plus_unscoped_counts")
        self.assertEqual(report["verification"], "source_known_fact_unverified")
        sources = {s["source"]: s for s in report["sources"]}
        self.assertEqual(len(sources), 6)
        for key in sources:
            self.assertEqual(sources[key]["scanned"], 1)
        self.assertEqual(report["summary"]["scanned"], 6)
        self.assertEqual(report["summary"]["cross_source_exact_overlap_groups"], 1)
        self.assertEqual(report["summary"]["possible_preference_oppositions"], 1)
        self.assertEqual(sources["managed_shared"]["older_90d"], 1)
        self.assertEqual(sources["legacy_user"]["older_90d"], 1)
        self.assertEqual(sources["managed_capri"]["older_30d"], 1)
        output = json.dumps(report, ensure_ascii=False)
        for secret in (
            "Aku suka kopi", "Aku tidak suka kopi",
            "RAHASIA HANYA SATOU", "RAHASIA LAIN SATOU",
            "UNSCOPED PRIVATE VALUE", str(self.data_dir),
        ):
            self.assertNotIn(secret, output)

    def test_existing_files_are_byte_identical_after_audit(self):
        self._add_manual()
        self._legacy_schema()
        self._legacy("user", "project", "Proyek yang sengaja dibuat sintetik")
        files = [self.data_dir / "capri_manual_context.db",
                 self.data_dir / "satou.db"]
        before = [(f.stat().st_mtime_ns,
                   hashlib.sha256(f.read_bytes()).hexdigest()) for f in files]
        self._audit()
        after = [(f.stat().st_mtime_ns,
                  hashlib.sha256(f.read_bytes()).hexdigest()) for f in files]
        self.assertEqual(before, after)

    def test_missing_source_files_never_created(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        empty = Path(temp.name)
        report = audit_capri_memory_sources(empty, now=_NOW)
        self.assertEqual(report["summary"]["source_gaps"], 6)
        self.assertEqual(report["summary"]["scanned"], 0)
        self.assertFalse(list(empty.iterdir()))

    def test_missing_individual_table_reported_not_created(self):
        self._add_manual()
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute("CREATE TABLE companion_facts("
                       "id INTEGER PRIMARY KEY,"
                       "owner TEXT,key TEXT,value TEXT,"
                       "created_at TEXT,updated_at TEXT)")
        report = self._audit()
        sources = {s["source"]: s for s in report["sources"]}
        self.assertEqual(sources["managed_shared"]["status"], "missing_table")
        self.assertEqual(sources["managed_capri"]["status"], "missing_table")
        self.assertEqual(sources["legacy_user"]["status"], "ok")
        self.assertEqual(sources["legacy_unscoped"]["status"], "missing_table")
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            names = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(names, {"companion_facts"})

    def test_incomplete_schema_rejected_instead_of_inventing_result(self):
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute("CREATE TABLE managed_memory(id INTEGER PRIMARY KEY)")
        with self.assertRaisesRegex(ValueError, "memory_audit_unavailable"):
            self._audit()
        # A table can have the text/date fields but still lack the ID
        # required by the bounded ORDER BY query. Reject it explicitly.
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute("DROP TABLE managed_memory")
            db.execute(
                "CREATE TABLE companion_facts("
                "owner TEXT,key TEXT,value TEXT,"
                "created_at TEXT,updated_at TEXT)")
        with self.assertRaisesRegex(ValueError, "memory_audit_unavailable"):
            self._audit()

    def test_corrupted_source_fails_closed(self):
        (self.data_dir / "satou.db").write_bytes(b"not a sqlite db")
        with self.assertRaisesRegex(ValueError, "memory_audit_unavailable"):
            self._audit()

    def test_symlink_source_rejected_if_supported(self):
        self._add_manual()
        target = self.data_dir / "other.db"
        target.write_bytes(b"dummy")
        link = self.data_dir / "satou.db"
        try:
            link.symlink_to(target)
        except (NotImplementedError, OSError):
            self.skipTest("symlink privilege not available")
        with self.assertRaisesRegex(ValueError, "memory_audit_unavailable"):
            self._audit()

    def test_audit_connection_refuses_sqlite_mutation(self):
        self._add_manual()
        conn = _open_readonly(self.data_dir, "capri_manual_context.db")
        self.addCleanup(conn.close)
        with self.assertRaises(sqlite3.DatabaseError):
            conn.execute("UPDATE capri_manual_facts SET revision=123")

    def test_age_unknown_future_and_no_guess_about_truth(self):
        self._legacy_schema()
        self._legacy("user", "project", "Stale unknown date")
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.execute("UPDATE companion_facts SET updated_at='not a date'")
            db.execute(
                "INSERT INTO companion_facts "
                "(owner,key,value,created_at,updated_at) VALUES (?,?,?,?,?)",
                ("user", "project", "Synthetic future update",
                 _date(1), (_NOW + timedelta(days=3)).isoformat()))
        row = {x["source"]: x for x in self._audit()["sources"]}["legacy_user"]
        self.assertEqual(row["unknown"], 1)
        self.assertEqual(row["future"], 1)
        self.assertEqual(row["older_90d"], 0)

    def test_scan_cap_marks_partial_and_does_not_claim_all_rows(self):
        self._legacy_schema()
        with closing(sqlite3.connect(self.data_dir / "satou.db")) as db, db:
            db.executemany(
                "INSERT INTO companion_facts "
                "(owner,key,value,created_at,updated_at) VALUES (?,?,?,?,?)",
                [("user", "other", f"Synthetic {i}", _date(i % 5), _date(i % 5))
                 for i in range(_MAX_SCAN + 3)])
        source = {x["source"]: x for x in self._audit()["sources"]}["legacy_user"]
        self.assertTrue(source["truncated"])
        self.assertEqual(source["scanned"], _MAX_SCAN)
        self.assertEqual(self._audit()["summary"]["truncated_sources"], 1)

    def test_audit_clears_unapproved_challenge(self):
        preview = self.manual.handle(
            {"character": "capri", "action": "prepare_add",
             "kind": "preference", "subject": "Aku suka kopi"},
            character="capri")
        audit = self.manual.handle(
            {"character": "capri", "action": "audit"}, character="capri")
        self.assertTrue(audit["read_only"])
        with self.assertRaisesRegex(ValueError, "invalid_or_expired_confirmation"):
            self.manual.handle(
                {"character": "capri", "action": "confirm",
                 "token": preview["token"], "challenge": preview["challenge"]},
                character="capri")
        self.assertEqual(self.manual.handle(
            {"character": "capri", "action": "list"},
            character="capri")["count"], 0)

    def test_request_schema_only_allows_owner_initiated_audit(self):
        base = {"version": 1, "type": "caprimem.request",
                "request_id": "caprimem-" + "0" * 32,
                "payload": {"character": "capri", "action": "audit"}}
        self.assertIsNotNone(validate_capri_memory_request(json.dumps(base)))
        base["payload"]["path"] = "C:\\secret\\private.db"
        self.assertIsNone(validate_capri_memory_request(json.dumps(base)))
        base["payload"] = {"character": "satou", "action": "audit"}
        self.assertIsNone(validate_capri_memory_request(json.dumps(base)))

    def test_other_character_cannot_use_capri_audit(self):
        with self.assertRaisesRegex(ValueError, "capri_only"):
            self.manual.handle(
                {"character": "capri", "action": "audit"},
                character="satou",
            )

    def test_overlap_requires_two_distinct_source_types(self):
        self._legacy_schema()
        self._legacy("user", "likes", "Aku suka kopi")
        self._legacy("user", "likes", "Aku suka kopi")
        report = self._audit()
        self.assertEqual(
            report["summary"]["cross_source_exact_overlap_groups"], 0)

    def test_first_desktop_audit_does_not_initialize_a_database(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from satou.voice.engine import VoiceEngine, VoicePhase

        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        root = Path(empty.name)
        engine = object.__new__(VoiceEngine)
        engine.settings = SimpleNamespace(
            character_id="capri", data_dir=root)
        engine._phase = VoicePhase.IDLE
        engine._terminal_editing = False
        engine._pending_transcript = None
        engine._pending_correction = None
        engine._worker = None
        engine._confirmation_worker = None
        engine._visual_feed = Mock()
        ident = "caprimem-" + "0" * 32
        engine._handle_capri_manual_memory(
            (ident, {"character": "capri", "action": "audit"},
             engine._visual_feed))
        engine._visual_feed.publish_capri_memory_result.assert_called_once()
        call = engine._visual_feed.publish_capri_memory_result.call_args.args
        self.assertEqual(call[0], ident)
        self.assertTrue(call[1])
        self.assertEqual(call[3]["stage"], "audit")
        self.assertEqual(call[3]["summary"]["source_gaps"], 6)
        self.assertFalse(list(root.iterdir()))
        self.assertFalse(hasattr(engine, "_capri_manual_memory_ui"))

    def test_missing_manual_file_is_not_counted_as_verified(self):
        self._legacy_schema()
        (self.data_dir / "capri_manual_context.db").unlink()
        result = self._audit()
        self.assertEqual(result["verification"],
                         "source_known_fact_unverified")
        self.assertEqual({x["source"]: x for x in result["sources"]}[
            "capri_manual"]["status"], "missing_file")


if __name__ == "__main__":
    unittest.main()
