"""C3.2: offline consented replacement of owner-entered Capri memories.

Only isolated temporary SQLite stores; no real data, model, HTTP, avatar,
tool calls, Groq access or auto-memory extraction.
"""
import json
import tempfile
import unittest
from pathlib import Path

from satou.memory.capri_manual_consent_h39ne1e7k import (
    CapriMemoryConsent, validate_capri_memory_request,
)
from satou.memory.capri_memory_messages_c3b import memory_error_message


class OwnerMemoryCorrectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "capri_manual_context.db"
        self.owner = CapriMemoryConsent(self.path)

    def do(self, action, **kwargs):
        return self.owner.handle(
            {"character": "capri", "action": action, **kwargs},
            character="capri",
        )

    def submit(self, preview):
        return self.do("confirm", token=preview["token"],
                       challenge=preview["challenge"])

    def add(self, subject, kind="preference"):
        result = self.submit(self.do(
            "prepare_add", kind=kind, subject=subject))
        self.assertEqual(result, {"stage": "recorded", "operation": "add"})
        return self.rows()[0]

    def rows(self):
        return self.do("list")["items"]

    def prepare(self, row, new_subject):
        return self.do("prepare_replace", record_id=row["id"],
                       revision=row["revision"], subject=new_subject)

    def test_correct_preference_atomic_preserves_id_and_increments_revision(self):
        old = self.add("Aku suka kopi")
        prepared = self.prepare(old, "Aku tidak suka kopi")
        self.assertEqual(prepared["stage"], "review")
        self.assertEqual(prepared["operation"], "replace")
        self.assertEqual(prepared["previous_subject"], old["subject"])
        self.assertEqual(prepared["subject"], "Aku tidak suka kopi")
        self.assertFalse(prepared["fact_review"]["cloud_share"])
        self.assertEqual(self.submit(prepared)["operation"], "replace")
        items = self.rows()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], old["id"])
        self.assertEqual(items[0]["revision"], old["revision"] + 1)
        self.assertEqual(items[0]["subject"], "Aku tidak suka kopi")
        self.assertFalse(items[0]["share"])

    def test_preview_alone_does_not_change_stored_fact(self):
        old = self.add("Aku suka kopi")
        pending = self.prepare(old, "Aku tidak suka kopi")
        with self.owner._db() as db:
            row = db.execute(
                "SELECT subject,revision FROM capri_manual_facts WHERE id=?",
                (old["id"],),
            ).fetchone()
        self.assertEqual(row, ("Aku suka kopi", old["revision"]))
        self.assertEqual(pending["operation"], "replace")

    def test_cancelled_review_never_replaces_fact(self):
        old = self.add("Aku suka kopi")
        preview = self.prepare(old, "Aku tidak suka kopi")
        self.assertEqual(self.do("cancel", token=preview["token"])["stage"],
                         "cancelled")
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.submit(preview)
        self.assertEqual(self.rows()[0]["subject"], old["subject"])

    def test_correction_revokes_existing_groq_share_permission(self):
        old = self.add("Aku suka kopi")
        share = self.do("prepare_share", record_id=old["id"],
                        revision=old["revision"])
        self.submit(share)
        shared = self.rows()[0]
        self.assertTrue(shared["share"])
        self.assertEqual(
            self.owner.consented_cloud_subjects(limit=2),
            [("preference", "Aku suka kopi")],
        )
        self.submit(self.prepare(shared, "Aku tidak suka kopi"))
        fixed = self.rows()[0]
        self.assertFalse(fixed["share"])
        self.assertEqual(self.owner.consented_cloud_subjects(limit=2), [])

    def test_replacement_conflict_against_another_record_blocked(self):
        self.add("Aku suka kopi")
        self.add("Aku suka teh")
        old = next(x for x in self.rows() if x["subject"] == "Aku suka teh")
        with self.assertRaisesRegex(ValueError, "preference_conflict"):
            self.prepare(old, "Aku tidak suka kopi")
        self.assertEqual(len(self.rows()), 2)

    def test_uncertain_or_ephemeral_replacement_cannot_modify_existing_fact(self):
        old = self.add("Aku suka kopi")
        for candidate, code in [
            ("Mungkin aku tidak suka kopi", "uncertain_claim"),
            ("Harga kopi sekarang mahal", "ephemeral_fact"),
        ]:
            with self.subTest(candidate=candidate):
                with self.assertRaisesRegex(ValueError, code):
                    self.prepare(old, candidate)
                self.assertEqual(self.rows()[0]["subject"], old["subject"])

    def test_concurrent_change_invalidates_pending_replace(self):
        old = self.add("Aku suka kopi")
        preview = self.prepare(old, "Aku tidak suka kopi")
        concurrent = CapriMemoryConsent(self.path)
        shared = concurrent.handle(
            {"character": "capri", "action": "prepare_share",
             "record_id": old["id"], "revision": old["revision"]},
            character="capri",
        )
        concurrent.handle(
            {"character": "capri", "action": "confirm",
             "token": shared["token"], "challenge": shared["challenge"]},
            character="capri",
        )
        with self.assertRaisesRegex(ValueError, "stale_memory_revision"):
            self.submit(preview)
        self.assertEqual(self.rows()[0]["subject"], old["subject"])

    def test_new_conflict_after_preview_rejected_at_transaction(self):
        old = self.add("Aku suka teh")
        preview = self.prepare(old, "Aku tidak suka kopi")
        concurrent = CapriMemoryConsent(self.path)
        new = concurrent.handle(
            {"character": "capri", "action": "prepare_add",
             "kind": "preference", "subject": "Aku suka kopi"},
            character="capri",
        )
        concurrent.handle(
            {"character": "capri", "action": "confirm",
             "token": new["token"], "challenge": new["challenge"]},
            character="capri",
        )
        with self.assertRaisesRegex(ValueError, "preference_conflict"):
            self.submit(preview)
        self.assertEqual(len(self.rows()), 2)
        self.assertIn("Aku suka teh", [x["subject"] for x in self.rows()])

    def test_replacement_same_text_rejected_without_mutation(self):
        old = self.add("Aku suka kopi")
        with self.assertRaisesRegex(ValueError, "invalid_replacement_subject"):
            self.prepare(old, "Aku suka kopi")
        self.assertEqual(self.rows()[0]["revision"], old["revision"])

    def test_second_confirm_replay_is_rejected(self):
        old = self.add("Aku suka kopi")
        preview = self.prepare(old, "Aku tidak suka kopi")
        self.submit(preview)
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.submit(preview)
        self.assertEqual(self.rows()[0]["revision"], old["revision"] + 1)

    def test_schema_requires_exact_replacement_fields(self):
        request = {
            "version": 1, "type": "caprimem.request",
            "request_id": "caprimem-" + "0" * 32,
            "payload": {
                "character": "capri", "action": "prepare_replace",
                "record_id": "1" * 32, "revision": 1,
                "subject": "Aku suka teh",
            },
        }
        self.assertIsNotNone(validate_capri_memory_request(json.dumps(request)))
        request["payload"].pop("subject")
        self.assertIsNone(validate_capri_memory_request(json.dumps(request)))
        request["payload"]["subject"] = "Aku suka teh"
        request["payload"]["kind"] = "preference"
        self.assertIsNone(validate_capri_memory_request(json.dumps(request)))

    def test_invalid_character_cannot_replace(self):
        old = self.add("Aku suka kopi")
        with self.assertRaisesRegex(ValueError, "capri_only"):
            self.owner.handle(
                {"character": "capri", "action": "prepare_replace",
                 "record_id": old["id"], "revision": old["revision"],
                 "subject": "Aku tidak suka kopi"},
                character="satou",
            )
        self.assertEqual(self.rows()[0]["subject"], old["subject"])

    def test_user_facing_errors_are_static_and_do_not_reflect_secrets(self):
        self.assertIn("dugaan", memory_error_message(
            "memory_review_uncertain_claim"))
        self.assertIn("berubah", memory_error_message(
            "stale_memory_revision"))
        message = memory_error_message("gsk_test-api-key-private")
        self.assertNotIn("gsk_", message)
        self.assertNotIn("private", message)
        self.assertIn("Muat ulang", message)

    def test_replacement_record_cannot_be_replayed_at_old_revision(self):
        old = self.add("Aku suka kopi")
        self.submit(self.prepare(old, "Aku tidak suka kopi"))
        with self.assertRaisesRegex(ValueError, "stale_memory_preview"):
            self.prepare(old, "Aku suka kopi")
        self.assertEqual(self.rows()[0]["subject"], "Aku tidak suka kopi")


if __name__ == "__main__":
    unittest.main()
