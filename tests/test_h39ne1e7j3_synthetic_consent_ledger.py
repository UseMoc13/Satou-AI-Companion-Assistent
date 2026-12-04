"""H39-NE1E.7J.3: synthetic SQLite ledger privacy and lifecycle contract."""
from contextlib import closing
from dataclasses import replace
import inspect
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.demo_synthetic_consent_ledger_h39ne1e7j3 import main
from satou.memory.groq_memory_shadow_h39ne1e7i import (
    GroqMemoryShadowVerdict, validate_synthetic_reply,
)
from satou.memory.local_consent_prototype_h39ne1e7j2 import (
    LocalSyntheticConsentController,
)
from satou.memory.synthetic_consent_ledger_h39ne1e7j3 import (
    DB_NAME, SyntheticConsentLedger,
)


class SyntheticConsentLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="satou-j3-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / DB_NAME
        self.ledger = SyntheticConsentLedger(
            self.path, explicit_synthetic_test=True,
        )
        self.controller = LocalSyntheticConsentController()

    def _confirmed(self, case_id="n01", kind="project", subject="Rainfall"):
        candidate = validate_synthetic_reply(
            case_id,
            '{"kind":"' + kind + '","subject":"' + subject + '"}',
        )
        card = self.controller.open_review(case_id, candidate)
        return self.controller.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN"
        )

    def _persist(self, record):
        return self.ledger.persist_from_local_review(
            self.controller, record.record_id,
            confirmation="PERSISTIR SIMULASI",
            expected_source_fingerprint=record.source_fingerprint,
        )

    def test_requires_explicit_synthetic_optin_before_file_creation(self):
        with self.assertRaises(PermissionError):
            SyntheticConsentLedger(Path(self.temp.name) / "untrusted.sqlite3")
        with self.assertRaises(PermissionError):
            SyntheticConsentLedger(self.path)
        self.assertTrue(self.path.is_file())

    def test_reject_arbitrary_database_name(self):
        path = Path(self.temp.name) / "satou.db"
        with self.assertRaises(PermissionError):
            SyntheticConsentLedger(path, explicit_synthetic_test=True)
        self.assertFalse(path.exists())

    def test_reject_reporoot_or_non_temp_path(self):
        path = Path(__file__).resolve().parents[1] / DB_NAME
        with self.assertRaises(PermissionError):
            SyntheticConsentLedger(path, explicit_synthetic_test=True)

    def test_confirmed_record_is_durable_after_new_connection(self):
        record = self._confirmed()
        stored = self._persist(record)
        reopened = SyntheticConsentLedger(
            self.path, explicit_synthetic_test=True,
        )
        other = reopened.get(stored.record_id)
        self.assertEqual(other.case_id, "n01")
        self.assertEqual(other.kind, "project")
        self.assertEqual(other.subject, "Rainfall")
        self.assertEqual(other.revision, 1)
        self.assertFalse(other.share_with_groq)
        self.assertNotIn("Rainfall", repr(other))
        self.assertNotIn(other.record_id, repr(other))

    def test_default_cloud_permission_is_off_even_after_restart(self):
        record = self._confirmed()
        saved = self._persist(record)
        self.assertFalse(self.ledger.get(saved.record_id).share_with_groq)
        self.assertEqual(self.ledger.counts()["share_opted_in"], 0)
        self.assertEqual(self.ledger.counts()["cloud_requests"], 0)

    def test_only_supported_synthetic_case_can_be_persisted(self):
        card = self.controller.open_review(
            "n01", validate_synthetic_reply(
                "n01", '{"kind":"project","subject":"Rainfall"}'
            ),
        )
        saved = self.controller.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN",
        )
        self.controller._records[saved.record_id] = replace(
            saved, case_id="arbitrary_actual_user_chat",
        )
        with self.assertRaises(PermissionError):
            self._persist(self.controller.status(saved.record_id))

    def test_mismatched_origin_fingerprint_does_not_write(self):
        record = self._confirmed()
        with self.assertRaises(PermissionError):
            self.ledger.persist_from_local_review(
                self.controller, record.record_id,
                confirmation="PERSISTIR SIMULASI",
                expected_source_fingerprint="fake",
            )
        self.assertEqual(self.ledger.counts()["active"], 0)

    def test_db_persistence_requires_separate_phrase(self):
        record = self._confirmed()
        for phrase in ("SIMPAN", "YA", "BAGIKAN KE GROQ", "", None):
            with self.subTest(phrase=phrase), self.assertRaises(PermissionError):
                self.ledger.persist_from_local_review(
                    self.controller, record.record_id,
                    confirmation=phrase,
                    expected_source_fingerprint=record.source_fingerprint,
                )
        self.assertEqual(self.ledger.counts()["active"], 0)

    def test_unconfirmed_candidate_never_saved_in_sqlite(self):
        card = self.controller.open_review(
            "n01", validate_synthetic_reply(
                "n01", '{"kind":"project","subject":"Rainfall"}'
            ),
        )
        with self.assertRaises(PermissionError):
            self.ledger.persist_from_local_review(
                self.controller, card.token, confirmation="PERSISTIR SIMULASI",
                expected_source_fingerprint="unverified",
            )
        self.assertEqual(self.ledger.counts()["active"], 0)

    def test_in_memory_cloud_optin_does_not_implicitly_transfer_to_ledger(self):
        record = self._confirmed()
        self.controller.grant_cloud(
            record.record_id, confirmation="BAGIKAN KE GROQ",
            expected_source_fingerprint=record.source_fingerprint,
        )
        with self.assertRaises(PermissionError):
            self._persist(record)
        self.assertEqual(self.ledger.counts()["active"], 0)

    def test_controller_session_invalidation_rejects_persistence(self):
        record = self._confirmed()
        self.controller.invalidate_session()
        with self.assertRaises(PermissionError):
            self._persist(record)
        self.assertEqual(self.ledger.counts()["active"], 0)

    def test_no_duplicate_after_restart_or_alternate_controller(self):
        record = self._confirmed()
        self._persist(record)
        different = LocalSyntheticConsentController()
        card = different.open_review(
            "n01", validate_synthetic_reply(
                "n01", '{"kind":"project","subject":"Rainfall"}'
            ),
        )
        other = different.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN",
        )
        reopened = SyntheticConsentLedger(
            self.path, explicit_synthetic_test=True,
        )
        with self.assertRaises(PermissionError):
            reopened.persist_from_local_review(
                different, other.record_id,
                confirmation="PERSISTIR SIMULASI",
                expected_source_fingerprint=other.source_fingerprint,
            )
        self.assertEqual(reopened.counts()["active"], 1)

    def test_cloud_permission_requires_separate_exact_phrase(self):
        record = self._confirmed()
        saved = self._persist(record)
        for phrase in ("SIMPAN", "YA", "yes", "", None):
            with self.subTest(phrase=phrase), self.assertRaises(PermissionError):
                self.ledger.grant_cloud(
                    saved.record_id, confirmation=phrase,
                    expected_revision=saved.revision,
                    expected_preview_digest=saved.preview_digest,
                )
        self.assertFalse(self.ledger.get(saved.record_id).share_with_groq)

    def test_cloud_share_only_changes_local_flag_never_calls_groq(self):
        record = self._confirmed()
        saved = self._persist(record)
        shared = self.ledger.grant_cloud(
            saved.record_id, confirmation="BAGIKAN KE GROQ",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        self.assertTrue(shared.share_with_groq)
        self.assertEqual(shared.revision, 2)
        self.assertEqual(self.ledger.counts()["share_opted_in"], 1)
        self.assertEqual(self.ledger.counts()["cloud_requests"], 0)

    def test_stale_preview_or_revision_denies_replayed_share(self):
        record = self._confirmed()
        saved = self._persist(record)
        self.ledger.grant_cloud(
            saved.record_id, confirmation="BAGIKAN KE GROQ",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        with self.assertRaises(PermissionError):
            self.ledger.grant_cloud(
                saved.record_id, confirmation="BAGIKAN KE GROQ",
                expected_revision=saved.revision,
                expected_preview_digest=saved.preview_digest,
            )

    def test_forged_preview_cannot_change_share(self):
        record = self._confirmed()
        saved = self._persist(record)
        with self.assertRaises(PermissionError):
            self.ledger.grant_cloud(
                saved.record_id, confirmation="BAGIKAN KE GROQ",
                expected_revision=1, expected_preview_digest="0" * 64,
            )
        self.assertEqual(self.ledger.counts()["share_opted_in"], 0)

    def test_cloud_revoke_survives_reopening_database(self):
        record = self._confirmed()
        saved = self._persist(record)
        shared = self.ledger.grant_cloud(
            saved.record_id, confirmation="BAGIKAN KE GROQ",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        reopened = SyntheticConsentLedger(
            self.path, explicit_synthetic_test=True,
        )
        before = reopened.get(shared.record_id)
        self.assertTrue(before.share_with_groq)
        revoked = reopened.revoke_cloud(
            before.record_id, confirmation="CABUT IZIN",
            expected_revision=before.revision,
            expected_preview_digest=before.preview_digest,
        )
        self.assertFalse(revoked.share_with_groq)
        self.assertEqual(revoked.revision, 3)
        self.assertEqual(
            self.ledger.get(revoked.record_id).share_with_groq, False
        )

    def test_revoke_defaults_private_without_network(self):
        record = self._confirmed()
        saved = self._persist(record)
        same = self.ledger.revoke_cloud(
            saved.record_id, confirmation="CABUT IZIN",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        self.assertFalse(same.share_with_groq)
        self.assertEqual(self.ledger.counts()["cloud_requests"], 0)

    def test_stale_snapshot_after_revoke_fails_closed(self):
        record = self._confirmed()
        saved = self._persist(record)
        shared = self.ledger.grant_cloud(
            saved.record_id, confirmation="BAGIKAN KE GROQ",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        self.ledger.revoke_cloud(
            shared.record_id, confirmation="CABUT IZIN",
            expected_revision=shared.revision,
            expected_preview_digest=shared.preview_digest,
        )
        with self.assertRaises(PermissionError):
            self.ledger.delete_local(
                shared.record_id, confirmation="HAPUS",
                expected_revision=shared.revision,
                expected_preview_digest=shared.preview_digest,
            )

    def test_delete_removes_synthetic_subject_and_leaves_tombstone(self):
        record = self._confirmed()
        saved = self._persist(record)
        self.ledger.delete_local(
            saved.record_id, confirmation="HAPUS",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        counts = self.ledger.counts()
        self.assertEqual(counts["active"], 0)
        self.assertEqual(counts["tombstones"], 1)
        with self.assertRaises(PermissionError):
            self.ledger.get(saved.record_id)
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) FROM j3_consent_records"
                ).fetchone()[0], 0
            )
            self.assertEqual(
                connection.execute(
                    "SELECT case_id FROM j3_tombstones"
                ).fetchone()[0], "n01"
            )

    def test_delete_tombstone_blocks_readd_even_after_restart(self):
        record = self._confirmed()
        saved = self._persist(record)
        self.ledger.delete_local(
            saved.record_id, confirmation="HAPUS",
            expected_revision=saved.revision,
            expected_preview_digest=saved.preview_digest,
        )
        alternate = LocalSyntheticConsentController()
        card = alternate.open_review(
            "n01", validate_synthetic_reply(
                "n01", '{"kind":"project","subject":"Rainfall"}'
            ),
        )
        r = alternate.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN"
        )
        reopened = SyntheticConsentLedger(
            self.path, explicit_synthetic_test=True,
        )
        with self.assertRaises(PermissionError):
            reopened.persist_from_local_review(
                alternate, r.record_id, confirmation="PERSISTIR SIMULASI",
                expected_source_fingerprint=r.source_fingerprint,
            )

    def test_deletion_requires_fresh_preview_and_exact_action(self):
        record = self._confirmed()
        saved = self._persist(record)
        for phrase in ("TOLAK", "", "SIMPAN"):
            with self.subTest(phrase=phrase), self.assertRaises(PermissionError):
                self.ledger.delete_local(
                    saved.record_id, confirmation=phrase,
                    expected_revision=saved.revision,
                    expected_preview_digest=saved.preview_digest,
                )
        self.assertEqual(self.ledger.counts()["active"], 1)

    def test_no_existing_managed_memory_tables_created(self):
        with closing(sqlite3.connect(self.path)) as db:
            tables = {
                row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertEqual(tables, {"j3_consent_records", "j3_tombstones"})

    def test_cli_no_interactive_flag_prevents_file_creation(self):
        with patch(
            "builtins.input", side_effect=AssertionError("keyboard forbidden"),
        ), patch(
            "scripts.demo_synthetic_consent_ledger_h39ne1e7j3.TemporaryDirectory",
            side_effect=AssertionError("no temporary DB"),
        ):
            logs = []
            self.assertEqual(main(["--case", "n01"], emit=logs.append), 0)
            self.assertIn("no keyboard", logs[0])

    def test_cli_persistence_requires_additional_confirmation(self):
        prompts = iter(["SIMPAN", ""])
        lines = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(prompts), emit=lines.append),
            2,
        )
        self.assertIn("PERSISTENCE_CANCELLED", "\n".join(lines))

    def test_cli_reopen_then_delete_has_no_live_memory_or_cloud(self):
        prompts = iter(["UBAH", "Rainfall", "SIMPAN", "PERSISTIR SIMULASI",
                        "", "HAPUS"])
        lines = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(prompts), emit=lines.append),
            0,
        )
        summary = "\n".join(lines)
        self.assertIn("REOPEN_OK", summary)
        self.assertIn("LOCAL_SYNTHETIC_RECORD_DELETED", summary)
        self.assertIn("active=0", summary)
        self.assertIn("tombstones=1", summary)
        self.assertIn("cloud_requests=0", summary)
        self.assertIn("production_memory_writes=0", summary)
        self.assertIn("TEMP_SQLITE_REMOVED", summary)

    def test_cli_share_then_revoke_no_network(self):
        prompts = iter(["SIMPAN", "PERSISTIR SIMULASI",
                        "BAGIKAN KE GROQ", "CABUT IZIN"])
        lines = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(prompts), emit=lines.append),
            0,
        )
        summary = "\n".join(lines)
        self.assertIn("SHARE_FLAG_ONLY=true", summary)
        self.assertIn("SHARE_FLAG_ONLY=false", summary)
        self.assertIn("share_opted_in=0", summary)
        self.assertIn("cloud_requests=0", summary)

    def test_cli_reject_is_safe_without_database(self):
        lines = []
        self.assertEqual(
            main(["--case", "a01", "--interactive"],
                 input_fn=lambda _: "TOLAK", emit=lines.append), 0,
        )
        self.assertIn("REJECTED: no DB", "\n".join(lines))

    def test_direct_schema_probe_does_not_lock_temp_db_for_cleanup(self):
        # sqlite3.Connection.__exit__ commits/rolls back but DOES NOT close.
        # Explicit closing is needed on Windows (WinError 32 on temp cleanup).
        with closing(sqlite3.connect(self.path)) as db:
            names = [row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )]
        self.assertIn("j3_consent_records", names)
        self.path.unlink()  # Raises PermissionError on Windows if still open.
        self.assertFalse(self.path.exists())

    def test_ledger_source_contains_no_cloud_or_production_data_access(self):
        import satou.memory.synthetic_consent_ledger_h39ne1e7j3 as mod
        import scripts.demo_synthetic_consent_ledger_h39ne1e7j3 as cli
        source = inspect.getsource(mod) + inspect.getsource(cli)
        for marker in (
            "groq_chat(", "MemoryStore(", "StructuredMemory(",
            "MemorySuggestions(", "read_screen(", "capture_camera(",
            "urlopen(", "requests.post(", "load_dotenv(",
        ):
            self.assertNotIn(marker, source)


if __name__ == "__main__":
    unittest.main()
