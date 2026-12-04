import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.voice.engine import VoiceEngine, VoicePhase

from satou.productivity.desktop_read import snapshot
from satou.productivity.notes import LocalNotes, NoteDraft
from satou.productivity.workspace import WorkspaceChanges, validate_workspace_request


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.now = 10
        self.workspace = WorkspaceChanges(self.path, clock=lambda: self.now)

    def prepare(self, category, action, fields=None, item=None):
        data = {"action": action, "category": category, "fields": fields or {},
                "id": item["id"] if item else "", "revision": item["revision"] if item else 0}
        packet = {"version": 1, "type": "workspace.change",
                  "request_id": "productivity-" + "a" * 32, "payload": data}
        ident, validated = validate_workspace_request(json.dumps(packet))
        self.assertEqual(ident, packet["request_id"])
        return self.workspace.handle(validated)

    def confirm(self, preview, accepted=True):
        return self.workspace.handle({"action": "confirm", "token": preview["token"],
                                      "accepted": accepted})["saved"]

    def test_crud_uses_shared_migrations_and_preserves_prior_records(self):
        old = LocalNotes(self.path).prepare_create(NoteDraft("Existing", "Preserve", ("old",)))
        old.confirm(old.preview, accepted=True)
        for category, dates in (
            ("notes", {}), ("todo", {}), ("reminders", {"trigger_utc": "2026-11-24 13:00"}),
            ("calendar", {"start_utc": "2026-11-24 13:00", "end_utc": "2026-11-24 14:00"}),
        ):
            with self.subTest(category=category):
                fields = {"title": "New", **dates}
                self.assertTrue(self.confirm(self.prepare(category, "create", fields)))
                from datetime import date
                def item_named(title):
                    data = snapshot(self.path, category, today=date(2026, 11, 24))
                    return next(item for item in data["items"] if item["title"] == title)
                item = item_named("New")
                self.assertTrue(self.confirm(self.prepare(category, "update", {"title": "Edited"}, item)))
                with self.assertRaises(ValueError):
                    self.prepare(category, "delete", item=item)
                if category == "todo":
                    self.assertTrue(self.confirm(self.prepare(category, "complete", item=item_named("Edited"))))
                    self.assertIn("Selesai", item_named("Edited")["summary"])
                self.assertTrue(self.confirm(self.prepare(category, "delete", item=item_named("Edited"))))
        self.assertEqual(LocalNotes(self.path).search()[0].details.tags, ("old",))

    def test_cancel_expiry_and_replay_do_not_create_database(self):
        preview = self.prepare("notes", "create", {"title": "Declined"})
        self.assertFalse(LocalNotes(self.path).path.exists())
        self.assertFalse(self.confirm(preview, False))
        with self.assertRaises(ValueError):
            self.confirm(preview)
        preview = self.prepare("notes", "create", {"title": "Expired"})
        self.now += 120
        with self.assertRaises(ValueError):
            self.confirm(preview)
        self.assertFalse(LocalNotes(self.path).path.exists())

    def test_engine_accepts_current_feed_only_and_drops_preview_if_busy(self):
        feed = Mock()
        engine = VoiceEngine.__new__(VoiceEngine)
        engine._visual_feed = feed
        engine.settings = SimpleNamespace(data_dir=self.path, assistant_enabled=True)
        engine._phase = VoicePhase.IDLE
        engine._terminal_editing = False
        engine._pending_transcript = None
        engine._pending_correction = None
        engine._worker = None
        engine._confirmation_worker = None
        data = {"action": "create", "category": "notes",
                "fields": {"title": "Guarded"}, "id": "", "revision": 0}
        ident = "productivity-" + "a" * 32
        self.assertTrue(engine._handle("workspace_change", (ident, data, Mock())))
        feed.publish_productivity_result.assert_not_called()
        self.assertTrue(engine._handle("workspace_change", (ident, data, feed)))
        token = feed.publish_productivity_result.call_args.args[3]["token"]
        approval = {"action": "confirm", "token": token, "accepted": True}
        engine._phase = VoicePhase.PROCESSING
        self.assertTrue(engine._handle("workspace_change", (ident, approval, feed)))
        self.assertFalse(feed.publish_productivity_result.call_args.args[1])
        engine._phase = VoicePhase.IDLE
        self.assertTrue(engine._handle("workspace_change", (ident, approval, feed)))
        self.assertFalse(feed.publish_productivity_result.call_args.args[1])
        self.assertFalse(LocalNotes(self.path).path.exists())

    def test_validator_rejects_ambiguous_and_untyped_packets(self):
        valid = {"version": 1, "type": "workspace.change", "request_id": "productivity-" + "a" * 32,
                 "payload": {"action": "confirm", "token": "b" * 32, "accepted": True}}
        wire = json.dumps(valid)
        self.assertIsNotNone(validate_workspace_request(wire))
        self.assertIsNone(validate_workspace_request(wire.replace('"accepted": true',
                                                                   '"accepted": false, "accepted": true')))
        self.assertIsNone(validate_workspace_request(wire.replace("true", "1")))
        self.assertIsNone(validate_workspace_request(wire + " " * 4096))

