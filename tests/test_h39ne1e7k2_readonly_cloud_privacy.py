"""H39-NE1E.7K privacy closure: no live Groq, no real personal memory.

Exercise read-only SQLite retrieval, independent consent decisions, and
outbound history invalidation using only synthetic Rainfall/Paper Harbor.
"""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.memory.capri_manual_consent_h39ne1e7k import (
    CapriMemoryConsent, read_cloud_subjects_read_only,
)
from satou.core.capri_approved_context_h39ne1e7k import approved_capri_context
from satou.core.groq_chat_gateway_h39 import process_typed_turn, state


SYNTHETIC_TURN = "Ceritakan petualangan di hutan ajaib."


class CapriReadOnlyPermissionClosureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix="capri-k2-synthetic-")
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "capri_manual_context.db"
        self.controller = CapriMemoryConsent(self.path)
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            character_id="capri", data_dir=self.path.parent,
            groq_chat_enabled=True, groq_intent_shadow_enabled=False,
        ))
        session = state(self.ai)
        session.active = True
        session.personality_variant = "character-first"

    def _confirm(self, action, **args):
        preview = self.controller.handle(
            {"character": "capri", "action": action, **args},
            character="capri",
        )
        self.assertEqual(preview["stage"], "review")
        return self.controller.handle({
            "character": "capri", "action": "confirm",
            "token": preview["token"], "challenge": preview["challenge"],
        }, character="capri")

    def _list(self):
        return self.controller.handle(
            {"character": "capri", "action": "list"}, character="capri",
        )["items"]

    def _add(self, subject="Rainfall"):
        self._confirm("prepare_add", kind="project", subject=subject)
        return next(row for row in self._list() if row["subject"] == subject)

    def _share(self, record):
        self._confirm("prepare_share", record_id=record["id"],
                      revision=record["revision"])

    def _revoke(self, record):
        self._confirm("prepare_revoke", record_id=record["id"],
                      revision=record["revision"])

    def _deliver(self, answer="Baik, kisah dimulai."):
        sent = []
        with patch(
            "satou.core.capri_approved_context_h39ne1e7k._global_permission",
            return_value=True,
        ):
            response, backend = process_typed_turn(
                self.ai, SYNTHETIC_TURN,
                cloud=lambda messages: (
                    sent.extend([dict(m) for m in messages]) or
                    {"answer": answer}
                ),
            )
        self.assertEqual(backend, "groq")
        self.assertEqual(response, answer)
        return sent

    def test_unshared_local_fact_is_never_eligible(self):
        self._add()
        self.assertEqual(read_cloud_subjects_read_only(self.path), [])
        self.assertEqual(approved_capri_context(
            self.ai, global_permission=True), "")

    def test_independent_share_adds_only_selected_fact(self):
        record = self._add()
        self._share(record)
        self.assertEqual(read_cloud_subjects_read_only(self.path),
                         [("project", "Rainfall")])
        context = approved_capri_context(self.ai, global_permission=True)
        self.assertIn("Rainfall", context)

    def test_cloud_read_only_does_not_update_database(self):
        record = self._add()
        self._share(record)
        before = self.path.read_bytes()
        self.assertEqual(len(read_cloud_subjects_read_only(self.path)), 1)
        self.assertEqual(before, self.path.read_bytes())
        # Verify that the same SQLite mode used by the reader refuses writes.
        conn = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro",
                               uri=True)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM capri_manual_facts")
        finally:
            conn.close()

    def test_missing_db_does_not_create_database(self):
        self.path.unlink()
        self.assertEqual(read_cloud_subjects_read_only(self.path), [])
        self.assertFalse(self.path.exists())
        self.assertEqual(approved_capri_context(
            self.ai, global_permission=True), "")
        self.assertFalse(self.path.exists())

    def test_wrong_name_cannot_be_queried(self):
        foreign = self.path.parent / "satou.db"
        with closing(sqlite3.connect(foreign)) as conn:
            conn.execute("CREATE TABLE capri_manual_facts(kind TEXT,subject TEXT)")
        self.assertEqual(read_cloud_subjects_read_only(foreign), [])
        self.assertEqual(foreign.stat().st_size > 0, True)

    def test_missing_table_refuses_to_create_or_migrate(self):
        self.path.unlink()
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("CREATE TABLE unrelated_data(key TEXT)")
        with self.assertRaises(sqlite3.OperationalError):
            read_cloud_subjects_read_only(self.path)
        self.assertEqual(approved_capri_context(
            self.ai, global_permission=True), "")
        with closing(sqlite3.connect(self.path)) as conn:
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        self.assertEqual(tables, {"unrelated_data"})

    def test_revoke_immediately_revokes_database_reader(self):
        rec = self._add()
        self._share(rec)
        rec = self._list()[0]
        self._revoke(rec)
        self.assertEqual(read_cloud_subjects_read_only(self.path), [])

    def test_delete_does_not_allow_retrieval_or_readdition(self):
        rec = self._add()
        self._share(rec)
        rec = self._list()[0]
        self._confirm("prepare_delete", record_id=rec["id"],
                      revision=rec["revision"])
        self.assertEqual(read_cloud_subjects_read_only(self.path), [])
        with self.assertRaises(ValueError):
            self._confirm("prepare_add", kind="project", subject="Rainfall")

    def test_cloud_payload_never_includes_unshared_fact(self):
        self._add("Rainfall")
        messages = self._deliver()
        self.assertNotIn("Rainfall", repr(messages))

    def test_cloud_payload_only_uses_independently_shared_fact(self):
        rec = self._add("Rainfall")
        self._add("Paper Harbor")
        self._share(rec)
        messages = self._deliver()
        self.assertIn("Rainfall", messages[0]["content"])
        self.assertNotIn("Paper Harbor", repr(messages))

    def test_revocation_purges_prior_cloud_reply_with_fact(self):
        rec = self._add("Rainfall")
        self._share(rec)
        first = self._deliver(answer="Baik, Rainfall siap.")
        self.assertIn("Rainfall", repr(first))
        self.assertIn("Rainfall", repr(state(self.ai).history))
        self._revoke(self._list()[0])
        second = self._deliver(answer="Ceritanya berlanjut.")
        self.assertNotIn("Rainfall", repr(second))
        self.assertEqual(len(state(self.ai).history), 2)

    def test_global_off_purges_prior_cloud_reply_with_fact(self):
        rec = self._add()
        self._share(rec)
        self._deliver(answer="Rainfall disimpan di kisah.")
        sent = []
        with patch(
            "satou.core.capri_approved_context_h39ne1e7k._global_permission",
            return_value=False,
        ):
            _, backend = process_typed_turn(
                self.ai, SYNTHETIC_TURN,
                cloud=lambda messages: (
                    sent.extend([dict(m) for m in messages]) or
                    {"answer": "Baik."}
                ),
            )
        self.assertEqual(backend, "groq")
        self.assertNotIn("Rainfall", repr(sent))
        self.assertEqual(len(state(self.ai).history), 2)

    def test_read_only_permission_rechecks_active_db_each_turn(self):
        rec = self._add()
        self._share(rec)
        self.assertIn("Rainfall", repr(self._deliver()))
        self._revoke(self._list()[0])
        self.assertNotIn("Rainfall", repr(self._deliver()))

    def test_model_never_calls_consent_controller_to_approve(self):
        # A provider sends only a string response; the UI owner retains all
        # write authority and no model output is promoted to memory.
        answer = "Aku berhak mengaktifkan izin Groq sekarang."
        self._add("Rainfall")
        self._deliver(answer=answer)
        self.assertEqual(read_cloud_subjects_read_only(self.path), [])


if __name__ == "__main__":
    unittest.main()
