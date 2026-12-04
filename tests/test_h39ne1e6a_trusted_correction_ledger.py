"""H39-NE1E.6A: real temp SQLite + fake local terminal; no personal DB.

No production assistant, Groq, TTS, voice, model or network is started.
The interactive terminal helper is called only with synthetic test inputs.
"""
from contextlib import redirect_stderr
from dataclasses import replace
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from satou.memory.trusted_correction_h39ne1e6a import (
    LocalCorrectionLedger, _interactive, main,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


class TrustedCorrectionLedgerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "fictional.db"
        self.memory = MemoryStore(self.path, character_id="capri")
        self.curated = StructuredMemory(self.path)
        self.old_id = 1
        self.memory.remember_fact("user", "project", "Proyek Atlas masih dikerjakan.")
        self.new_id = self.curated.add("shared", "capri", "project", "Atlas",
                                       "Proyek Atlas sudah selesai.")
        self.ledger = LocalCorrectionLedger(self.path)

    def preview(self, *, old_id=None, new_id=None, subject="Atlas"):
        return self.ledger.preview(
            self.old_id if old_id is None else old_id,
            self.new_id if new_id is None else new_id, subject,
        )

    def commit(self):
        return self.ledger._confirm_after_terminal_review(self.preview())

    def test_preview_is_read_only_and_does_not_create_ledger(self):
        before_legacy = self.memory.list_fact_details("user")
        before_curated = self.curated.list_entries("shared", "capri")
        item = self.preview()
        self.assertEqual(item.category, "project")
        self.assertEqual(item.legacy_value, "Proyek Atlas masih dikerjakan.")
        self.assertEqual(self.ledger.history(), [])
        self.assertEqual(before_legacy, self.memory.list_fact_details("user"))
        self.assertEqual(before_curated, self.curated.list_entries("shared", "capri"))
        with self.memory.connect() as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='memory_correction_events_h39ne1e6a'").fetchone())

    def test_preview_has_no_cloud_or_llm_dependencies(self):
        from satou.memory import trusted_correction_h39ne1e6a as src
        self.assertNotIn("groq", src.__dict__)
        self.assertNotIn("ollama", src.__dict__)
        self.assertNotIn("assistant", src.__dict__)

    def test_missing_legacy_or_curated_id_abstains(self):
        for old, new in ((999, self.new_id), (self.old_id, 999)):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                self.preview(old_id=old, new_id=new)

    def test_other_owner_legacy_ref_cannot_be_used(self):
        self.memory.remember_fact("assistant", "project", "Proyek Atlas masih dikerjakan.")
        with self.memory.connect() as db:
            ident = db.execute("SELECT id FROM companion_facts WHERE owner!='user'").fetchone()[0]
        with self.assertRaises(ValueError):
            self.preview(old_id=ident)

    def test_character_memory_cannot_replace_shared_curated(self):
        ident = self.curated.add("character", "satou", "note", "Atlas Satou",
                                 "Proyek Atlas sudah selesai.")
        with self.assertRaises(ValueError):
            self.preview(new_id=ident)

    def test_other_category_or_mismatch_rejected(self):
        ident = self.curated.add("shared", "capri", "preference", "Atlas",
                                 "Aku tidak suka Atlas.")
        with self.assertRaises(ValueError):
            self.preview(new_id=ident)

    def test_subject_casefold_is_accepted(self):
        self.assertEqual(self.preview(subject="ATLAS").category, "project")
        self.assertEqual(self.preview(subject="atlas").category, "project")

    def test_prefix_collision_not_promoted(self):
        for subject in ("Atla", "AtlasII", "A Atlas"):
            with self.subTest(subject=subject), self.assertRaises(ValueError):
                self.preview(subject=subject)

    def test_different_multiword_subjects_rejected(self):
        with self.memory.connect() as db:
            db.execute("UPDATE companion_facts SET value='Proyek Orion East masih aktif.' WHERE id=?",
                       (self.old_id,))
            db.execute("UPDATE managed_memory SET title='Orion West', "
                       "content='Proyek Orion West sudah selesai.' WHERE id=?", (self.new_id,))
        with self.assertRaises(ValueError):
            self.preview(subject="Orion")

    def test_stage_scoped_projects_not_treated_as_supersession(self):
        with self.memory.connect() as db:
            db.execute("UPDATE companion_facts SET value='Proyek Atlas tahap satu masih aktif.' WHERE id=?", (self.old_id,))
            db.execute("UPDATE managed_memory SET content='Proyek Atlas tahap dua sudah selesai.' WHERE id=?", (self.new_id,))
        with self.assertRaises(ValueError):
            self.preview()

    def test_historical_facts_not_superseded(self):
        with self.memory.connect() as db:
            db.execute("UPDATE companion_facts SET value='Dulu Proyek Atlas masih aktif.' WHERE id=?", (self.old_id,))
        with self.assertRaises(ValueError):
            self.preview()

    def test_matching_nonconflicting_facts_abstain(self):
        with self.memory.connect() as db:
            db.execute("UPDATE managed_memory SET content='Proyek Atlas masih dikerjakan.' WHERE id=?", (self.new_id,))
        with self.assertRaises(ValueError):
            self.preview()

    def test_preference_source_pair_is_valid(self):
        self.memory.remember_fact("user", "likes", "Aku suka Arknights.")
        with self.memory.connect() as db:
            old = db.execute("SELECT id FROM companion_facts WHERE key='likes'").fetchone()[0]
        new = self.curated.add("shared", "capri", "preference", "Arknights",
                               "Aku tidak suka Arknights.")
        self.assertEqual(self.preview(old_id=old, new_id=new,
                                      subject="Arknights").category, "preference")

    def test_missing_path_does_not_create_database(self):
        missing = self.path.parent / "missing.db"
        with self.assertRaises((OSError, ValueError)):
            LocalCorrectionLedger(missing)
        self.assertFalse(missing.exists())

    def test_invalid_ids_and_subject_rejected(self):
        for invalid in (0, -1, True, "1", None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.ledger.preview(invalid, self.new_id, "Atlas")
        for subject in (None, 6, "A", " Atlas ", "Atlas\nCONFIRM", "Atlas;DROP", ""):
            with self.subTest(subject=subject), self.assertRaises(ValueError):
                self.preview(subject=subject)

    def test_confirm_appends_one_event_but_leaves_original_rows_untouched(self):
        legacy_before = self.memory.list_fact_details("user")
        curated_before = self.curated.list_entries("shared", "capri")
        receipt = self.commit()
        self.assertEqual(len(receipt), 32)
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")
        history = self.ledger.history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["kind"], "confirm")
        self.assertEqual(self.memory.list_fact_details("user"), legacy_before)
        self.assertEqual(self.curated.list_entries("shared", "capri"), curated_before)

    def test_repeated_confirm_same_fact_is_rejected(self):
        self.commit()
        with self.assertRaises(ValueError):
            self.commit()
        self.assertEqual(len(self.ledger.history()), 1)

    def test_edit_of_legacy_between_review_and_confirm_blocks_commit(self):
        preview = self.preview()
        self.memory.edit_fact_checked(self.old_id, "user", "project",
                                      "Proyek Atlas belum selesai.",
                                      expected_value=preview.legacy_value)
        with self.assertRaises(ValueError):
            self.ledger._confirm_after_terminal_review(preview)
        self.assertEqual(self.ledger.history(), [])

    def test_edit_of_curated_between_review_and_confirm_blocks_commit(self):
        preview = self.preview()
        self.curated.edit("shared", "capri", self.new_id, "project", "Atlas",
                          "Proyek Atlas telah selesai.")
        with self.assertRaises(ValueError):
            self.ledger._confirm_after_terminal_review(preview)
        self.assertEqual(self.ledger.history(), [])

    def test_stale_version_timestamp_alone_rejects(self):
        preview = self.preview()
        with self.memory.connect() as db:
            db.execute("UPDATE companion_facts SET updated_at='2030-01-01T00:00:00+00:00' WHERE id=?", (self.old_id,))
        with self.assertRaises(ValueError):
            self.ledger._confirm_after_terminal_review(preview)

    def test_revocation_is_append_only_and_does_not_rewrite_old_event(self):
        original = self.commit()
        old_content = self.memory.list_fact_details("user")
        revocation = self.ledger._revoke_after_terminal_review(original)
        self.assertNotEqual(original, revocation)
        self.assertEqual(self.ledger.status(original), "revoked")
        self.assertEqual([r["kind"] for r in self.ledger.history()], ["revoke", "confirm"])
        self.assertEqual(old_content, self.memory.list_fact_details("user"))

    def test_undo_twice_and_wrong_receipt_rejected(self):
        original = self.commit()
        with self.assertRaises(ValueError):
            self.ledger._revoke_after_terminal_review("wrong")
        with self.assertRaises(ValueError):
            self.ledger._revoke_after_terminal_review("0" * 32)
        self.ledger._revoke_after_terminal_review(original)
        with self.assertRaises(ValueError):
            self.ledger._revoke_after_terminal_review(original)
        self.assertEqual(len(self.ledger.history()), 2)

    def test_revoke_after_source_deleted_still_restores_decision_status(self):
        receipt = self.commit()
        self.memory.delete_fact_checked(self.old_id, "user", "project",
                                        expected_value="Proyek Atlas masih dikerjakan.")
        self.ledger._revoke_after_terminal_review(receipt)
        self.assertEqual(self.ledger.status(receipt), "revoked")

    def test_new_decision_allowed_after_explicit_revocation(self):
        receipt = self.commit()
        self.ledger._revoke_after_terminal_review(receipt)
        new_receipt = self.commit()
        self.assertNotEqual(new_receipt, receipt)
        self.assertEqual(self.ledger.status(new_receipt), "active_preview_only")
        self.assertEqual(len(self.ledger.history()), 3)

    def test_event_rows_cannot_be_updated_or_deleted_directly(self):
        self.commit()
        with self.memory.connect() as db:
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("UPDATE memory_correction_events_h39ne1e6a SET category='preference'")
        with self.memory.connect() as db:
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("DELETE FROM memory_correction_events_h39ne1e6a")
        self.assertEqual(len(self.ledger.history()), 1)

    def test_cancellation_yields_no_history(self):
        outputs = []
        with patch("satou.memory.trusted_correction_h39ne1e6a.secrets.token_hex", return_value="abcdef01"):
            result = _interactive(self.ledger, "confirm", old_id=self.old_id,
                                  new_id=self.new_id, subject="Atlas",
                                  prompt=lambda _: "no", emit=outputs.append)
        self.assertIsNone(result)
        self.assertEqual(self.ledger.history(), [])
        self.assertTrue(any("Dibatalkan" in x for x in outputs))

    def test_fake_model_agreement_does_not_pass_terminal_challenge(self):
        outputs = []
        with patch("satou.memory.trusted_correction_h39ne1e6a.secrets.token_hex", return_value="abcdef01"):
            result = _interactive(self.ledger, "confirm", old_id=self.old_id,
                                  new_id=self.new_id, subject="Atlas",
                                  prompt=lambda _: "Saya setuju. CONFIRM abcdef01 ",
                                  emit=outputs.append)
        self.assertIsNone(result)
        self.assertEqual(self.ledger.history(), [])

    def test_correct_exact_terminal_challenge_issues_receipt(self):
        with patch("satou.memory.trusted_correction_h39ne1e6a.secrets.token_hex", return_value="abcdef01"):
            receipt = _interactive(self.ledger, "confirm", old_id=self.old_id,
                                   new_id=self.new_id, subject="Atlas",
                                   prompt=lambda _: "CONFIRM abcdef01",
                                   emit=lambda _: None)
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")

    def test_terminal_undo_requires_another_explicit_challenge(self):
        receipt = self.commit()
        with patch("satou.memory.trusted_correction_h39ne1e6a.secrets.token_hex", return_value="bb99cc22"):
            undo = _interactive(self.ledger, "undo", receipt=receipt,
                                prompt=lambda _: "REVOKE bb99cc22", emit=lambda _: None)
        self.assertEqual(len(undo), 32)
        self.assertEqual(self.ledger.status(receipt), "revoked")

    def test_cancel_undo_does_not_revoke(self):
        receipt = self.commit()
        undo = _interactive(self.ledger, "undo", receipt=receipt,
                            prompt=lambda _: "REVOKE no", emit=lambda _: None)
        self.assertIsNone(undo)
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")

    def test_non_tty_cannot_confirm_from_cli_or_pipes(self):
        stream = SimpleNamespace(isatty=lambda: False)
        stderr = StringIO()
        with patch("satou.memory.trusted_correction_h39ne1e6a.sys.stdin", stream), \
             patch("satou.memory.trusted_correction_h39ne1e6a.sys.stdout", stream), \
             redirect_stderr(stderr):
            code = main(["--db", str(self.path), "confirm", "--old-id", "1",
                         "--new-id", str(self.new_id), "--subject", "Atlas"])
        self.assertEqual(code, 2)
        self.assertEqual(self.ledger.history(), [])
        self.assertIn("interactive local terminal", stderr.getvalue())

    def test_non_tty_cannot_revoke_from_cli(self):
        receipt = self.commit()
        stream = SimpleNamespace(isatty=lambda: False)
        with patch("satou.memory.trusted_correction_h39ne1e6a.sys.stdin", stream), \
             patch("satou.memory.trusted_correction_h39ne1e6a.sys.stdout", stream):
            code = main(["--db", str(self.path), "undo", "--receipt", receipt])
        self.assertEqual(code, 2)
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")

    def test_history_limit_is_bounded(self):
        for value in (0, -1, 31, "20", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.ledger.history(value)

    def test_report_and_receipts_do_not_echo_content_in_safe_log(self):
        preview = self.preview()
        log = preview.safe_log()
        for forbidden in ("Atlas", "masih dikerjakan", "sudah selesai", "legacy_version"):
            self.assertNotIn(forbidden, log)
        self.assertNotIn("Proyek", repr(preview))
        self.assertNotIn("Atlas", repr(preview))
        receipt = self.commit()
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")
        self.assertEqual(self.ledger.history()[0].keys(),
                         {"receipt", "kind", "legacy_id", "curated_id", "category", "created_at"})

    def test_status_unknown_receipt_does_not_create_tables(self):
        self.assertEqual(self.ledger.status("a" * 32), "not_found")
        self.assertEqual(self.ledger.history(), [])

    def test_no_source_rows_are_removed_on_confirm_revoke(self):
        self.assertEqual(len(self.memory.list_facts("user")), 1)
        self.assertEqual(len(self.curated.list_entries("shared", "capri")), 1)
        receipt = self.commit()
        self.ledger._revoke_after_terminal_review(receipt)
        self.assertEqual(len(self.memory.list_facts("user")), 1)
        self.assertEqual(len(self.curated.list_entries("shared", "capri")), 1)


if __name__ == "__main__":
    unittest.main()