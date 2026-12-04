"""Opt-in, revision-bound desktop delivery for local reminders."""
from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4

from satou.productivity.desktop_read import _brief
from satou.productivity.reminders import LocalReminders, ReminderChangedError


class ReminderDelivery:
    def __init__(self, data_dir, *, clock=monotonic, now=lambda: datetime.now(timezone.utc)):
        self.reminders = LocalReminders(data_dir)
        self.clock = clock
        self.now = now
        self.offer = None
        self.receipt = None

    def poll(self):
        due = self.reminders.list_due(self.now(), limit=1)
        if not due:
            self.offer = None
            return {}
        reminder = due[0]
        if (self.offer is None or self.offer[1] != reminder
                or self.clock() >= self.offer[2]):
            self.offer = uuid4().hex, reminder, self.clock() + 60
        return {
            "ticket": self.offer[0], "id": reminder.reminder_id,
            "revision": reminder.revision, "title": _brief(reminder.details.title, 120),
            "message": _brief(reminder.details.message, 300),
        }

    def shown(self, ticket):
        if self.receipt is not None and self.receipt[0] == ticket:
            return self.receipt[1]
        if (self.offer is None or self.offer[0] != ticket
                or self.clock() >= self.offer[2]):
            raise ValueError("Notifikasi tidak lagi tersedia.")
        reminder = self.offer[1]
        try:
            shown = self.reminders.acknowledge_shown(
                reminder.reminder_id, expected_revision=reminder.revision,
                shown_utc=self.now(),
            )
        except ReminderChangedError:
            self.offer = None
            raise
        receipt = {"ticket": ticket, "id": shown.reminder_id, "revision": shown.revision}
        self.receipt = ticket, receipt
        self.offer = None
        return receipt
