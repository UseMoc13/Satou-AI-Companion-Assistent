# H35-D2 — Local Reminders foundation (Satou / Capri)

**Status:** Prototype service on this branch, pending Windows validation. The service is NOT yet wired to WinForms, chat, voice, Windows notifications, background timers, or LLMs.

## Scope and contract

Reminders are stored 100% locally, sharing the Productivity SQLite database with Calendar, Notes and Todo. The user must explicitly review and approve a single-use preview for every create, edit, delete, snooze or dismiss. No external service, network access, or Windows scheduler is used.

Modules:
- satou/productivity/storage.py: atomic SQLite migration to schema **v4**, table reminders and indexes; existing v1–v3 data preserved. Migration happens only after an approved first reminder creation.
- satou/productivity/reminders.py: ReminderDraft, Reminder, LocalReminders, ReminderChange and ReminderChangedError. Timezone conversion reuses resolve_zone/local_to_utc from Calendar, supporting WIB, WITA, WIT, UTC and installed IANA names. Ambiguous/nonexistent local times are rejected.
- tests/test_h35d2_local_reminders.py: ten tests using isolated temporary databases, including preview rejection, replay, persistence, overdue reads, snooze/dismiss, Todo foreign key, schema migration, rollback, UTC validation and protection against a non-Satou database.

Behavior:
- prepare_create / prepare_update / prepare_delete / prepare_snooze / prepare_dismiss return immutable previews. Client must display the preview and require explicit acceptance before calling confirm.
- get / list_reminders / list_due are read-only and never create a database. Due list returns pending one-shot reminders whose effective trigger time (snoozed_until_utc or trigger_utc) is reached. No automatic scheduling or display occurs.
- acknowledge_shown(reminder_id, expected_revision) is only for a trusted future UI notification handler, after a notification has actually appeared. It atomically verifies due time, revision and pending state and marks delivered. If the UI fails before acknowledgement, the reminder remains pending for later retry; duplicates must be handled in future GUI integration.
- The optional todo_id must link to an existing Todo in the same database. Deleting a Todo removes the link but retains the reminder.
- Local reminder state is isolated from persona and personal memory. It never automatically updates a Todo or grants tools/desktop permissions.

Compatibility:
Schema v4 is NOT supported by older H35-B, H35-C or H35-D1 checkouts. Do not downgrade a live productivity database without an offline backup. Tests never use the user's personal database.

## Windows validation

Run from the repo checkout directory:

    git fetch origin
    git switch --track origin/feature/s13-d2d3h35d2-local-reminders-foundation
    python -m unittest discover -s tests -p "test_h35d2_local_reminders.py" -v
    python -m unittest discover -s tests -p "test_h35d1_local_todos.py" -v
    python -m unittest discover -s tests -p "test_h35[bc]_local_*.py" -v
    python -m unittest discover -s tests -p "test_ui_r*.py" -v
    python -m scripts.run_h21_validation --mode full --deep
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Next: H35-E Productivity panel (read-only first) and H35-F chat/voice routes. UI-R5 will connect those to the radial category without bypassing the typed backend approval gateway. The optional actual Windows reminder presenter, quiet hours, retry rules and full-screen awareness must be designed and validated separately.

**Do not mark H35-D2 accepted based on source checks alone.**