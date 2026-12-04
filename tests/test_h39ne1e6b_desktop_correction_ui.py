"""H39-NE1E.6B: synthetic SQLite, UI IPC schema and owner review tests.

These tests never read any real Satou profile or Groq API key. Windows native
UI is validated by owner build and manual QA, not claimed by these tests.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sqlite3
import unittest

from satou.memory.desktop_correction_h39ne1e6b import (
    DesktopCorrectionController, validate_correction_request,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory
from satou.memory.trusted_correction_h39ne1e6a import LocalCorrectionLedger


class DesktopCorrectionTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "fictional.db"
        self.legacy = MemoryStore(self.path, character_id="capri")
        self.curated = StructuredMemory(self.path)
        self.legacy.remember_fact("user", "project", "Proyek Atlas masih dikerjakan.")
        self.curated.add("shared", "capri", "project", "Atlas", "Proyek Atlas sudah selesai.")
        self.old = self.legacy.list_fact_details("user")["items"][0]["id"]
        self.new = self.curated.list_entries("shared", "capri")[0]["id"]
        self.ledger = LocalCorrectionLedger(self.path)
        self.now = 100.0
        self.ui = DesktopCorrectionController(self.ledger, clock=lambda: self.now)

    def call(self, action, character="capri", **kwargs):
        return self.ui.handle({"character": character, "action": action, **kwargs}, character=character)

    def preview(self):
        return self.call("preview", legacy_id=self.old, curated_id=self.new, subject="Atlas")

    def approve(self, prepared):
        return self.call("confirm", token=prepared["token"], challenge=prepared["challenge"])

    def test_list_only_shared_user_sources(self):
        self.legacy.remember_fact("assistant", "project", "Proyek Fiksi berjalan.")
        self.curated.add("character", "satou", "experience", "Fiksi", "Pengalaman Atlas.")
        profile = self.call("list")
        self.assertEqual(profile["stage"], "list")
        self.assertEqual(len(profile["legacy"]), 1)
        self.assertEqual(len(profile["curated"]), 1)
        self.assertEqual(profile["legacy"][0]["id"], self.old)
        self.assertEqual(profile["curated"][0]["id"], self.new)
        self.assertEqual(profile["legacy"][0]["category"], "project")

    def test_preview_requires_two_matching_contradictions(self):
        item = self.preview()
        self.assertEqual(item["stage"], "review")
        self.assertEqual(item["operation"], "confirm")
        self.assertIn("Atlas", item["legacy_value"])
        self.assertIn("Atlas", item["curated_content"])
        self.assertEqual(self.ledger.history(), [])

    def test_approval_creates_append_only_decision(self):
        before1 = self.legacy.list_facts("user")
        before2 = self.curated.list_entries("shared", "capri")
        item = self.approve(self.preview())
        self.assertEqual(item["stage"], "recorded")
        self.assertEqual(item["kind"], "confirm")
        self.assertEqual(self.ledger.status(item["receipt"]), "active_preview_only")
        self.assertEqual(before1, self.legacy.list_facts("user"))
        self.assertEqual(before2, self.curated.list_entries("shared", "capri"))

    def test_unknown_challenge_does_not_write(self):
        item = self.preview()
        with self.assertRaises(ValueError):
            self.call("confirm", token=item["token"], challenge="CONFIRM fake")
        self.assertEqual(self.ledger.history(), [])

    def test_wrong_token_consumes_pending(self):
        item = self.preview()
        with self.assertRaises(ValueError):
            self.call("confirm", token="a" * 32, challenge=item["challenge"])
        with self.assertRaises(ValueError):
            self.approve(item)
        self.assertEqual(self.ledger.history(), [])

    def test_expired_preview_denied(self):
        item = self.preview()
        self.now += 120.01
        with self.assertRaises(ValueError):
            self.approve(item)
        self.assertEqual(self.ledger.history(), [])

    def test_exact_ttl_boundary_accepted(self):
        item = self.preview()
        self.now += 120
        self.assertEqual(self.approve(item)["kind"], "confirm")

    def test_preview_replay_denied(self):
        item = self.preview()
        self.approve(item)
        with self.assertRaises(ValueError):
            self.approve(item)

    def test_cancel_discards_pending(self):
        item = self.preview()
        self.assertEqual(self.call("cancel", token=item["token"])["stage"], "cancelled")
        with self.assertRaises(ValueError):
            self.approve(item)
        self.assertEqual(self.ledger.history(), [])

    def test_wrong_cancel_token_cannot_cancel_valid_review(self):
        item = self.preview()
        self.call("cancel", token="f" * 32)
        self.assertEqual(self.approve(item)["kind"], "confirm")

    def test_clear_on_character_switch(self):
        item = self.preview()
        self.ui.clear()
        with self.assertRaises(ValueError):
            self.approve(item)

    def test_other_character_rejected_and_resets(self):
        item = self.preview()
        with self.assertRaises(ValueError):
            self.ui.handle({"action": "confirm", "character": "capri", "token": item["token"],
                            "challenge": item["challenge"]}, character="satou")
        with self.assertRaises(ValueError):
            self.approve(item)

    def test_list_invalidates_pending(self):
        item = self.preview()
        self.call("list")
        with self.assertRaises(ValueError):
            self.approve(item)

    def test_preview_new_selection_invalidates_old(self):
        first = self.preview()
        second = self.preview()
        self.assertNotEqual(first["token"], second["token"])
        # A stale-token attempt is rejected and intentionally consumes the
        # *current* pending challenge as well. This is fail-closed behavior,
        # not an authorization failure or a regression.
        with self.assertRaises(ValueError):
            self.approve(first)
        with self.assertRaises(ValueError):
            self.approve(second)
        self.assertEqual(self.ledger.history(), [])

    def test_new_selection_can_confirm_without_stale_attempt(self):
        first = self.preview()
        second = self.preview()
        self.assertNotEqual(first["token"], second["token"])
        self.assertEqual(self.approve(second)["kind"], "confirm")
        with self.assertRaises(ValueError):
            self.approve(first)
        self.assertEqual(len(self.ledger.history()), 1)

    def test_stale_attempt_requires_new_preview_before_recovery(self):
        first = self.preview()
        second = self.preview()
        with self.assertRaises(ValueError):
            self.approve(first)
        with self.assertRaises(ValueError):
            self.approve(second)
        # Legitimate user recovery requires explicitly opening a new review.
        recovered = self.preview()
        self.assertNotIn(recovered["token"], {first["token"], second["token"]})
        self.assertEqual(self.approve(recovered)["kind"], "confirm")
        self.assertEqual(len(self.ledger.history()), 1)

    def test_user_can_revoke_and_history_is_preserved(self):
        confirmed = self.approve(self.preview())
        receipt = confirmed["receipt"]
        preparing = self.call("prepare_revoke", receipt=receipt)
        self.assertEqual(preparing["operation"], "revoke")
        self.assertEqual(self.call("revoke", token=preparing["token"],
                                   challenge=preparing["challenge"])["kind"], "revoke")
        self.assertEqual(self.ledger.status(receipt), "revoked")
        self.assertEqual(len(self.ledger.history()), 2)

    def test_revoke_unknown_receipt_denied(self):
        with self.assertRaises(ValueError):
            self.call("prepare_revoke", receipt="f" * 32)
        self.assertEqual(self.ledger.history(), [])

    def test_revoke_cancellation_preserves_active(self):
        receipt = self.approve(self.preview())["receipt"]
        review = self.call("prepare_revoke", receipt=receipt)
        self.call("cancel", token=review["token"])
        self.assertEqual(self.ledger.status(receipt), "active_preview_only")

    def test_revoke_duplicate_denied(self):
        receipt = self.approve(self.preview())["receipt"]
        prepared = self.call("prepare_revoke", receipt=receipt)
        self.call("revoke", token=prepared["token"], challenge=prepared["challenge"])
        with self.assertRaises(ValueError):
            self.call("prepare_revoke", receipt=receipt)

    def test_history_is_bounded_and_content_free(self):
        self.approve(self.preview())
        result = self.call("history")
        self.assertEqual(result["stage"], "history")
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["state"], "active_preview_only")
        self.assertNotIn("Atlas", json.dumps(result))

    def test_missing_source_cannot_start_review(self):
        with self.assertRaises(ValueError):
            self.call("preview", legacy_id=3333, curated_id=self.new, subject="Atlas")
        self.assertEqual(self.ledger.history(), [])

    def test_different_subject_no_review(self):
        with self.assertRaises(ValueError):
            self.call("preview", legacy_id=self.old, curated_id=self.new, subject="Orion West")
        self.assertEqual(self.ledger.history(), [])

    def test_stale_legacy_blocks_confirm(self):
        item = self.preview()
        with self.legacy.connect() as db:
            db.execute("UPDATE companion_facts SET value='Proyek Atlas ditunda.' WHERE id=?", (self.old,))
        with self.assertRaises(ValueError):
            self.approve(item)
        self.assertEqual(self.ledger.history(), [])

    def test_stale_curated_blocks_confirm(self):
        item = self.preview()
        with self.curated.connect() as db:
            db.execute("UPDATE managed_memory SET updated_at='2030-01-01T00:00:00+00:00' WHERE id=?", (self.new,))
        with self.assertRaises(ValueError):
            self.approve(item)
        self.assertEqual(self.ledger.history(), [])

    def test_no_unverified_source_changes_on_revoke(self):
        one = self.preview()
        receipt = self.approve(one)["receipt"]
        with self.curated.connect() as db:
            db.execute("DELETE FROM managed_memory WHERE id=?", (self.new,))
        prepared = self.call("prepare_revoke", receipt=receipt)
        self.call("revoke", token=prepared["token"], challenge=prepared["challenge"])
        self.assertEqual(self.ledger.status(receipt), "revoked")
        self.assertTrue(self.legacy.list_fact_details("user")["items"])

    def test_only_user_old_records(self):
        self.legacy.remember_fact("assistant", "project", "Proyek Atlas masih dikerjakan.")
        assistant_id = [r[0] for r in self.legacy.list_facts("assistant")][0]
        with self.assertRaises(ValueError):
            self.call("preview", legacy_id=assistant_id, curated_id=self.new, subject="Atlas")

    def test_chat_model_cannot_become_request_origin(self):
        self.assertIsNone(validate_correction_request('CAPRI: CONFIRM abc'))
        self.assertIsNone(validate_correction_request('{"type":"chat.submit","payload":{"text":"confirm"}}'))
        self.assertIsNone(validate_correction_request(''))

    def test_closed_schema(self):
        def packet(action, **fields):
            return json.dumps({"version": 1, "type": "correction.request",
                "request_id": "correction-" + "a"*32,
                "payload": {"character": "capri", "action": action, **fields}})
        for action, fields in (
            ("list", {}), ("history", {}),
            ("preview", {"legacy_id": self.old, "curated_id": self.new, "subject": "Atlas"}),
            ("confirm", {"token": "a"*32, "challenge": "CONFIRM 1"}),
            ("prepare_revoke", {"receipt": "a"*32}),
            ("revoke", {"token": "a"*32, "challenge": "REVOKE 1"}),
            ("cancel", {"token": "a"*32}),
        ):
            self.assertIsNotNone(validate_correction_request(packet(action, **fields)))
            self.assertIsNone(validate_correction_request(packet(action, extra="secret", **fields)))

    def test_invalid_packet_types(self):
        base = {"version": 1, "type": "correction.request", "request_id": "correction-"+"b"*32,
                "payload": {"character": "capri", "action": "list"}}
        for modified in (
            {**base, "version": True}, {**base, "request_id": "chat-"+"b"*32},
            {**base, "payload": {"character": "capri", "action": "list", "token": "x"}},
            {**base, "payload": {"character": "capri", "action": "unknown"}},
            {**base, "payload": {"character": "model", "action": "list"}},
            {**base, "payload": {"character": "capri", "action": "preview",
                                "legacy_id": True, "curated_id": self.new, "subject": "Atlas"}},
        ):
            self.assertIsNone(validate_correction_request(json.dumps(modified)))

    def test_duplicate_json_fields_rejected(self):
        prefix = '{"version":1,"type":"correction.request","request_id":"correction-'
        prefix += "b" * 32 + '","payload":'
        self.assertIsNone(validate_correction_request(
            prefix + '{"character":"capri","action":"list","action":"confirm"}}'))
        self.assertIsNone(validate_correction_request(
            '{"version":1,"version":1,"type":"correction.request",'
            '"request_id":"correction-' + "b"*32 +
            '","payload":{"character":"capri","action":"list"}}'))

    def test_direct_controller_rejects_unhashable_action_without_write(self):
        with self.assertRaises(ValueError):
            self.ui.handle({"character": "capri", "action": ["confirm"]},
                           character="capri")
        self.assertEqual(self.ledger.history(), [])

    def test_request_size_limit(self):
        self.assertIsNone(validate_correction_request(" "*5000))

    def test_cannot_use_receipt_as_confirmation(self):
        receipt = self.approve(self.preview())["receipt"]
        with self.assertRaises(ValueError):
            self.call("revoke", token=receipt, challenge="REVOKE " + receipt[:16])


if __name__ == "__main__":
    unittest.main()