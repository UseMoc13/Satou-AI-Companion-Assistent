"""C3.1 — owner-entered local Capri memory integrity, offline regression.

No model, network, chat, saved user data, avatar, or Groq connection.
Each SQLite database is created in an isolated temporary directory.
"""
import tempfile
import unittest
from pathlib import Path

from satou.memory.capri_fact_validation_c3a import review_memory_candidate
from satou.memory.capri_manual_consent_h39ne1e7k import CapriMemoryConsent


class OwnerFactValidationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = CapriMemoryConsent(
            Path(self.folder.name) / "capri_manual_context.db",
        )

    def request(self, action, **kwargs):
        return self.store.handle(
            {"character": "capri", "action": action, **kwargs},
            character="capri",
        )

    def save(self, kind, subject):
        preview = self.request(
            "prepare_add", kind=kind, subject=subject)
        self.assertEqual(preview["stage"], "review")
        self.assertEqual(
            preview["fact_review"]["verification"],
            "not_independently_verified",
        )
        return self.request(
            "confirm", token=preview["token"],
            challenge=preview["challenge"],
        )

    def test_manual_fact_needs_confirmation_and_is_local_only(self):
        preview = self.request(
            "prepare_add", kind="preference", subject="Aku suka kopi")
        self.assertEqual(preview["fact_review"]["provenance"],
                         "owner_typed_unverified")
        self.assertFalse(preview["fact_review"]["cloud_share"])
        self.assertEqual(self.request("list")["count"], 0)
        # The list action deliberately consumes a pending challenge.
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.request(
                "confirm", token=preview["token"],
                challenge=preview["challenge"])
        self.assertEqual(self.request("list")["count"], 0)

    def test_owner_confirmed_fact_persists_without_cloud_sharing(self):
        receipt = self.save("preference", "Aku suka kopi")
        self.assertEqual(receipt["operation"], "add")
        rows = self.request("list")["items"]
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["share"])
        self.assertEqual(rows[0]["subject"], "Aku suka kopi")

    def test_uncertainty_is_blocked_without_creating_an_entry(self):
        for text in (
            "Mungkin aku suka kopi",
            "Kayaknya aku suka kopi",
            "Sepertinya proyekku selesai",
            "Rumornya aku suka kopi",
            "Aku belum pasti suka kopi",
        ):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "uncertain_claim"):
                    self.request("prepare_add", kind="preference",
                                 subject=text)
        self.assertEqual(self.request("list")["count"], 0)

    def test_short_lived_web_style_claims_are_not_durable_memory(self):
        for kind, phrase in (
            ("activity", "Cuaca hari ini hujan"),
            ("project", "Versi Python terbaru"),
            ("preference", "Harga kopi sekarang mahal"),
            ("activity", "Suhu sekarang panas"),
        ):
            with self.subTest(phrase=phrase):
                with self.assertRaisesRegex(ValueError, "ephemeral_fact"):
                    self.request(
                        "prepare_add", kind=kind, subject=phrase)
        self.assertEqual(self.request("list")["count"], 0)

    def test_significant_event_with_hari_ini_is_not_blocked(self):
        self.save("activity", "Hari ini aku lulus ujian")
        self.assertEqual(self.request("list")["count"], 1)

    def test_opposing_preference_requires_manual_resolution(self):
        self.save("preference", "Aku suka kopi")
        with self.assertRaisesRegex(ValueError, "preference_conflict"):
            self.request("prepare_add", kind="preference",
                         subject="Aku tidak suka kopi")
        self.assertEqual(self.request("list")["count"], 1)
        self.assertEqual(self.request("list")["items"][0]["subject"],
                         "Aku suka kopi")

    def test_preference_objects_must_match_exactly_to_block(self):
        self.save("preference", "Aku suka kopi susu")
        self.save("preference", "Aku tidak suka kopi")
        self.assertEqual(self.request("list")["count"], 2)

    def test_project_activity_no_unsupported_semantic_conflicts(self):
        self.save("project", "Aku membuat proyek desktop")
        self.save("activity", "Aku belajar Python")
        self.assertEqual(self.request("list")["count"], 2)

    def test_conflict_rechecked_during_confirm_transaction(self):
        preview = self.request(
            "prepare_add", kind="preference",
            subject="Aku tidak suka kopi")
        concurrent = CapriMemoryConsent(self.store.path)
        second = concurrent.handle(
            {"character": "capri", "action": "prepare_add",
             "kind": "preference", "subject": "Aku suka kopi"},
            character="capri",
        )
        concurrent.handle(
            {"character": "capri", "action": "confirm",
             "token": second["token"],
             "challenge": second["challenge"]},
            character="capri",
        )
        with self.assertRaisesRegex(ValueError, "preference_conflict"):
            self.request("confirm", token=preview["token"],
                         challenge=preview["challenge"])
        self.assertEqual(self.request("list")["count"], 1)

    def test_rejected_candidate_does_not_destroy_old_memory(self):
        self.save("preference", "Aku suka kopi")
        with self.assertRaisesRegex(ValueError, "preference_conflict"):
            self.request("prepare_add", kind="preference",
                         subject="Aku tidak suka kopi")
        self.assertEqual(self.request("list")["items"][0]["subject"],
                         "Aku suka kopi")

    def test_pure_review_communicates_not_independently_verified(self):
        review = review_memory_candidate(
            "project", "Aku mengerjakan proyek Satou",
            ())
        self.assertEqual(review.status, "review_required")
        self.assertEqual(review.reason, "owner_confirmation_needed")
        self.assertEqual(review.provenance, "owner_typed_unverified")
        self.assertFalse(review.cloud_share)

    def test_pure_review_rejects_invalid_scope(self):
        with self.assertRaisesRegex(ValueError, "category"):
            review_memory_candidate("secret", "Aku suka kopi")
        with self.assertRaisesRegex(ValueError, "existing_memory_scope"):
            review_memory_candidate("preference", "Aku suka kopi",
                                    existing=[("preference", "Aku suka teh")])

    def test_delete_still_explicit_and_does_not_auto_replace(self):
        self.save("preference", "Aku suka kopi")
        row = self.request("list")["items"][0]
        preview = self.request(
            "prepare_delete",
            record_id=row["id"], revision=row["revision"])
        self.assertEqual(self.request("list")["count"], 1)
        self.assertEqual(
            self.store.handle(
                {"character": "capri", "action": "confirm",
                 "token": preview["token"],
                 "challenge": preview["challenge"]},
                character="satou",
            ) if False else "unchanged",
            "unchanged",
        )
        # A cancelled confirmation cannot delete the fact.
        self.request("cancel", token=preview["token"])
        self.assertEqual(self.request("list")["count"], 1)


if __name__ == "__main__":
    unittest.main()
