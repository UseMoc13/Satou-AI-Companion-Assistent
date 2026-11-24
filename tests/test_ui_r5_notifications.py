from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from satou.productivity.notifications import ReminderDelivery
from satou.productivity.reminders import LocalReminders, ReminderDraft
from satou.productivity.workspace import WorkspaceChanges, validate_workspace_request


class ReminderDeliveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.now = datetime.now(timezone.utc)
        self.time = 0
        self.delivery = ReminderDelivery(self.path, clock=lambda: self.time, now=lambda: self.now)
        self.reminders = LocalReminders(self.path)

    def create(self, delta):
        change = self.reminders.prepare_create(ReminderDraft("Minum", self.now + delta))
        return change.confirm(change.preview, accepted=True)

    def test_read_only_poll_and_revision_bound_idempotent_ack(self):
        self.assertEqual(self.delivery.poll(), {})
        self.assertFalse(self.reminders.path.exists())
        self.create(timedelta(minutes=1))
        due = self.create(-timedelta(minutes=1))
        offer = self.delivery.poll()
        self.assertEqual(self.delivery.poll(), offer)
        self.assertEqual(self.reminders.get(due.reminder_id).state, "pending")
        with self.assertRaises(ValueError):
            self.delivery.shown("b" * 32)
        receipt = self.delivery.shown(offer["ticket"])
        self.assertEqual(receipt["revision"], due.revision + 1)
        self.assertEqual(self.delivery.shown(offer["ticket"]), receipt)
        self.assertEqual(self.delivery.poll(), {})
        self.assertEqual(ReminderDelivery(self.path, now=lambda: self.now).poll(), {})

    def test_stale_and_expired_ticket_cannot_ack_new_revision(self):
        due = self.create(-timedelta(minutes=1))
        offer = self.delivery.poll()
        self.time = 60
        with self.assertRaises(ValueError):
            self.delivery.shown(offer["ticket"])
        offer = self.delivery.poll()
        edited = self.reminders.prepare_update(due.reminder_id, due.details)
        edited.confirm(edited.preview, accepted=True)
        with self.assertRaises(ValueError):
            self.delivery.shown(offer["ticket"])
        self.assertEqual(self.reminders.get(due.reminder_id).state, "pending")

    def test_shown_reminder_can_be_snoozed_and_dismissed_with_approval(self):
        due = self.create(-timedelta(minutes=1))
        receipt = self.delivery.shown(self.delivery.poll()["ticket"])
        workspace = WorkspaceChanges(self.path)

        def act(action, revision, accepted):
            preview = workspace.handle({
                "action": action, "category": "reminders", "id": due.reminder_id,
                "revision": revision, "fields": {},
            })
            return workspace.handle({"action": "confirm", "token": preview["token"],
                                     "accepted": accepted})["saved"]

        self.assertFalse(act("dismiss", receipt["revision"], False))
        self.assertTrue(act("snooze", receipt["revision"], True))
        self.assertEqual(self.delivery.poll(), {})
        self.now += timedelta(minutes=11)
        receipt = self.delivery.shown(self.delivery.poll()["ticket"])
        self.assertTrue(act("dismiss", receipt["revision"], True))
        self.assertEqual(self.reminders.get(due.reminder_id).state, "dismissed")
        self.assertEqual(self.delivery.poll(), {})

    def test_ack_packet_cannot_choose_item_revision_or_time(self):
        packet = {"version": 1, "type": "workspace.change", "request_id": "productivity-" + "a" * 32,
                  "payload": {"action": "notification.shown", "ticket": "b" * 32}}
        self.assertIsNotNone(validate_workspace_request(json.dumps(packet)))
        packet["payload"]["revision"] = 7
        self.assertIsNone(validate_workspace_request(json.dumps(packet)))
