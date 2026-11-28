"""H39-NE1E.6B: offline synthetic tests for owner GUI correction review.

All source memories fictional. No real user database, subprocess, Groq,
Ollama, microphone, network or desktop window is touched.
"""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from satou.memory.correction_gui_h39ne1e6b import (
    DesktopCorrectionController, validate_correction_request,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


def envelope(data, request_id="correction-" + "a" * 32):
    return json.dumps({"version": 1, "type": "correction.request",
                       "request_id": request_id, "payload": data},
                      ensure_ascii=False)


class GuiCorrectionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "fictional.db"
        self.old = MemoryStore(self.path, character_id="capri")
        self.new = StructuredMemory(self.path)
        self.old.remember_fact("user", "project", "Proyek Atlas masih dikerjakan.")
        self.new_id = self.new.add("shared", "capri", "project", "Atlas",
                                   "Proyek Atlas sudah selesai.")
        self.ctrl = DesktopCorrectionController(self.path)
        self.character = "capri"

    def request(self, action, *, now=10.0, **kw):
        return self.ctrl.handle({"character": self.character,
                                 "action": action, **kw},
                                current_character=self.character, now=now)

    def prepare(self, *, now=10.0):
        return self.request("prepare", now=now, old_id=1,
                            new_id=self.new_id, subject="Atlas")[3]

    def approve(self, review, *, now=11.0):
        return self.request("approve", now=now, token=review["token"],
                            typed=review["challenge"])

    def test_strict_valid_request_and_identity(self):
        data = {"character": "capri", "action": "list"}
        parsed = validate_correction_request(envelope(data))
        self.assertEqual(parsed[1], data)
        self.assertIsNone(validate_correction_request(envelope(data, "library-" + "a"*32)))

    def test_parser_rejects_invalid_action_type_and_extra_fields(self):
        for item in ({"character": "capri", "action": "delete"},
                     {"character": "capri", "action": "list", "force": True},
                     {"character": "capri", "action": []},
                     {"character": "invalid", "action": "list"},
                     {"character": "capri", "action": "prepare", "old_id": True,
                      "new_id": 1, "subject": "Atlas"},
                     {"character": "capri", "action": "approve",
                      "token": "bad", "typed": "CONFIRM 000"}):
            with self.subTest(item=str(item)):
                self.assertIsNone(validate_correction_request(envelope(item)))

    def test_parser_rejects_big_unicode_and_malformed_json(self):
        self.assertIsNone(validate_correction_request("{"))
        self.assertIsNone(validate_correction_request(envelope(
            {"character": "capri", "action": "list", "filler": "🧪" * 1100})))
        self.assertIsNone(validate_correction_request(None))

    def test_duplicate_json_fields_are_denied_not_overwritten(self):
        packet = (
            '{"version":1,"type":"correction.request",'
            '"request_id":"correction-' + 'a'*32 + '",'
            '"payload":{"character":"capri","action":"list","action":"approve"}}'
        )
        self.assertIsNone(validate_correction_request(packet))

    def test_nonfinite_time_rejected(self):
        for value in (float("nan"), float("inf"), -float("inf"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.request("list", now=value)

    def test_read_only_inventory_contains_only_shared_user_sources(self):
        self.old.remember_fact("assistant", "project", "Proyek Atlas masih aktif.")
        self.old.remember_fact("user", "other", "Catatan lain.")
        self.new.add("character", "satou", "note", "Atlas Satou",
                     "Proyek Atlas masih aktif.")
        profile = self.request("list")[3]
        self.assertEqual(len(profile["legacy"]), 1)
        self.assertEqual(len(profile["curated"]), 1)
        self.assertEqual(profile["legacy"][0]["category"], "project")
        self.assertEqual(profile["curated"][0]["title"], "Atlas")
        with self.old.connect() as db:
            self.assertIsNone(db.execute(
                "SELECT name FROM sqlite_master WHERE name='memory_correction_events_h39ne1e6a'"
            ).fetchone())

    def test_inventory_truncation_and_fixed_curated_limit(self):
        for number in range(65):
            self.old.remember_fact("user", "project", f"Proyek Fiksi{number:02d} aktif.")
        profile = self.request("list")[3]
        self.assertEqual(len(profile["legacy"]), 60)
        self.assertTrue(profile["legacy_truncated"])

    def test_prepare_is_read_only_and_shows_both_real_source_texts(self):
        before = self.old.list_facts("user")
        review = self.prepare()
        self.assertEqual(review["legacy_value"], "Proyek Atlas masih dikerjakan.")
        self.assertEqual(review["curated_content"], "Proyek Atlas sudah selesai.")
        self.assertTrue(review["challenge"].startswith("CONFIRM "))
        self.assertEqual(len(review["token"]), 32)
        self.assertEqual(self.old.list_facts("user"), before)
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_correct_gui_challenge_only_appends_decision(self):
        review = self.prepare()
        before1 = self.old.list_facts("user")
        before2 = self.new.list_entries("shared", "capri")
        ok, message, action, profile = self.approve(review)
        self.assertTrue(ok)
        self.assertEqual(action, "approve")
        self.assertEqual(len(profile["receipt"]), 32)
        self.assertEqual(self.old.list_facts("user"), before1)
        self.assertEqual(self.new.list_entries("shared", "capri"), before2)
        events = self.request("history")[3]["events"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["kind"], "confirm")

    def test_wrong_typed_text_is_one_use_rejection(self):
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.request("approve", token=review["token"], typed="yes")
        with self.assertRaises(ValueError):
            self.approve(review)
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_wrong_token_cannot_be_replayed(self):
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.request("approve", token="0"*32, typed=review["challenge"])
        with self.assertRaises(ValueError):
            self.approve(review)

    def test_expiry_and_clock_rollback_reject(self):
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.approve(review, now=70.1)
        review = self.prepare(now=100)
        with self.assertRaises(ValueError):
            self.approve(review, now=99)

    def test_expiry_boundary_60_seconds_inclusive(self):
        review = self.prepare(now=20)
        self.assertTrue(self.approve(review, now=80)[0])

    def test_cancel_clears_pending_without_database_events(self):
        review = self.prepare()
        self.assertTrue(self.request("cancel")[0])
        with self.assertRaises(ValueError):
            self.approve(review)
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_list_and_history_invalidate_earlier_challenge(self):
        review = self.prepare()
        self.request("list")
        with self.assertRaises(ValueError):
            self.approve(review)
        review = self.prepare()
        self.request("history")
        with self.assertRaises(ValueError):
            self.approve(review)

    def test_new_prepare_replaces_old_pending(self):
        first = self.prepare()
        second = self.prepare(now=10.5)
        with self.assertRaises(ValueError):
            self.approve(first)
        with self.assertRaises(ValueError):
            self.approve(second)

    def test_character_change_rejects_and_clears_challenge(self):
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.ctrl.handle({"character": "capri", "action": "approve",
                              "token": review["token"],
                              "typed": review["challenge"]},
                             current_character="satou", now=11)
        with self.assertRaises(ValueError):
            self.approve(review)

    def test_source_edit_between_preview_and_approval_fails(self):
        review = self.prepare()
        with self.old.connect() as db:
            db.execute("UPDATE managed_memory SET content='Proyek Atlas selesai kemarin.' WHERE id=?",
                       (self.new_id,))
        with self.assertRaises(ValueError):
            self.approve(review)
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_unrelated_and_historical_conflicts_abstain(self):
        with self.old.connect() as db:
            db.execute("UPDATE companion_facts SET value='Dulu Proyek Atlas masih aktif.' "
                       "WHERE owner='user' AND key='project'")
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_revoke_requires_second_distinct_challenge(self):
        receipt = self.approve(self.prepare())[3]["receipt"]
        details = self.request("revoke_prepare", receipt=receipt)[3]
        self.assertEqual(details["receipt"], receipt)
        self.assertTrue(details["challenge"].startswith("REVOKE "))
        with self.assertRaises(ValueError):
            self.request("revoke", token=details["token"], typed="REVOKE wrong")
        self.assertEqual(self.ctrl._ledger.status(receipt), "active_preview_only")
        details = self.request("revoke_prepare", receipt=receipt)[3]
        self.assertTrue(self.request("revoke", token=details["token"],
                                     typed=details["challenge"])[0])
        self.assertEqual(self.ctrl._ledger.status(receipt), "revoked")

    def test_double_revocation_and_unknown_receipt_fail_closed(self):
        receipt = self.approve(self.prepare())[3]["receipt"]
        details = self.request("revoke_prepare", receipt=receipt)[3]
        self.request("revoke", token=details["token"], typed=details["challenge"])
        with self.assertRaises(ValueError):
            self.request("revoke_prepare", receipt=receipt)
        with self.assertRaises(ValueError):
            self.request("revoke_prepare", receipt="0"*32)

    def test_no_concurrent_active_decisions_after_first_confirm(self):
        self.approve(self.prepare())
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.approve(review)
        self.assertEqual(len(self.request("history")[3]["events"]), 1)

    def test_reconfirm_after_revoke_preserves_history(self):
        receipt = self.approve(self.prepare())[3]["receipt"]
        rev = self.request("revoke_prepare", receipt=receipt)[3]
        self.request("revoke", token=rev["token"], typed=rev["challenge"])
        second = self.approve(self.prepare())[3]["receipt"]
        self.assertNotEqual(receipt, second)
        self.assertEqual(len(self.request("history")[3]["events"]), 3)

    def test_rejection_never_mutates_sources(self):
        before_legacy = self.old.list_facts("user")
        before_curated = self.new.list_entries("shared", "capri")
        review = self.prepare()
        with self.assertRaises(ValueError):
            self.request("approve", token=review["token"], typed="no")
        self.assertEqual(self.old.list_facts("user"), before_legacy)
        self.assertEqual(self.new.list_entries("shared", "capri"), before_curated)

    def test_no_external_provider_or_tool_module_in_controller(self):
        import satou.memory.correction_gui_h39ne1e6b as module
        self.assertFalse(any(name in module.__dict__ for name in
                             ("GroqProvider", "OllamaClient", "ToolRegistry", "DesktopForm")))

    def test_gui_only_wiring_rejects_normal_chat_commands(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "satou" / "desktop_bridge" / "voice_feed.py").read_text(encoding="utf-8")
        engine = (root / "satou" / "voice" / "engine.py").read_text(encoding="utf-8")
        avatar = (root / "apps" / "satou-desktop" / "AvatarForm.cs").read_text(encoding="utf-8")
        self.assertIn("validate_correction_request(line)", source)
        self.assertIn('action == "correction_request"', engine)
        self.assertIn("feed is not self._visual_feed", engine)
        self.assertIn("self.phase != VoicePhase.IDLE", engine)
        self.assertIn('RequestProfile("correction", payload)', avatar)

    def test_user_must_type_challenge_in_settings_without_auto_approval(self):
        root = Path(__file__).resolve().parents[1]
        settings = (root / "apps" / "satou-desktop" / "SettingsForm.cs").read_text(encoding="utf-8")
        self.assertIn("BuildMemoryCorrection()", settings)
        self.assertIn('mode == "approve"', settings)
        self.assertIn('string.Equals(typed.Text, requiredText, StringComparison.Ordinal)', settings)
        self.assertIn('["action"] = action', settings)
        self.assertIn("Review sudah ditutup", settings)
        self.assertNotIn("correction.request", settings)  # serialized by owner AvatarForm

    def test_preview_and_history_read_only_before_confirm(self):
        self.request("list")
        self.prepare()
        with self.old.connect() as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='memory_correction_events_h39ne1e6a'"
            ).fetchone())
        self.request("history")
        self.assertEqual(self.request("history")[3]["events"], [])

    def test_reject_wrong_character_even_for_read(self):
        with self.assertRaises(ValueError):
            self.ctrl.handle({"character": "satou", "action": "list"},
                             current_character="capri")
