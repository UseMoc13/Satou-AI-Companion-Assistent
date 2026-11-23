# H35-E — Productivity Desktop (read-only first)

**Branch:** feature/s13-d2d3h35e-productivity-desktop-readonly
**Base:** owner-validated feature/s13-d2d3h35d2-local-reminders-foundation.
**Status:** implementation committed; pending Windows build, unit regression and actual GUI acceptance. No new write-capable tools or notification scheduler.

## Owner's validation before H35-E

Windows log from 23–24 November 2026: H35-D2 Reminders 10/10; H35-D1 Todo 8/8; H35-B/C Calendar+Notes 17/17; UI-R 69/69; H21 FULL 2348 tests (2 skipped), H14–H17 mock audit 243/243, net10.0-windows build succeeded. These results belong to **H35-D2**, not this new branch.

## Implemented user flow

1. Start `python main.py --voice --avatar --character capri` with Assistant enabled.
2. Long-right-click avatar / open the radial menu, choose **PLAN**.
3. Choose Calendar, Notes, Todo or Reminders. A separate compact **Productivity — Satou / Capri** panel opens.
4. The panel requests one bounded page over typed local JSONL IPC via the existing Python VoiceEngine. There is no direct SQLite access in C#.
5. Inspect local entries; scroll through rows, select one to see a bounded text preview, navigate pages. Calendar also supports shifting the currently viewed month.
6. No create/update/delete/snooze/dismiss/acknowledge buttons exist in this panel. Read-only view **does not** mark a due reminder delivered and does not trigger a notification.

The panel uses a dark layout with explicit read-only label, up to 12 items per page, compact title/summary rows, and no automatic loading unless the user opens a category. The current-month Calendar list uses WIB for filtering. Other timestamp summaries are rendered using the system's local timezone.

## Implementation and guarantees

- `satou/productivity/desktop_read.py`: validates exactly 4 allowed categories, typed 0–10000 offset and calendar-only month delta -12..12; rejects duplicate JSON keys and extra payload fields. Provides `snapshot()` calling existing read methods only. Fields: id, title, summary, brief detail; output bounded by page size and text lengths.
- `satou/desktop_bridge/voice_feed.py`: validates the read request and enqueues the reply in the existing bounded voice feed. `productivity.result` is a dedicated typed packet; it never becomes a chat message or tool instruction.
- `satou/cli.py`: binds the callback to the VoiceEngine's event queue.
- `satou/voice/engine.py`: authenticates request origin as the active feed, requires Assistant mode and runtime idle; reads settings.data_dir through the local services, returns safe errors on SQLite failures. No privilege escalation, HTTP, auto-write, AI model or tool permission changes.
- `apps/satou-desktop/ProductivityForm.cs`: read-only WinForms UI and navigation, no SQLite dependency.
- `apps/satou-desktop/AvatarForm.cs`: guarded **PLAN** menu entries, visible panel integration, bounded packet sender, matched response routing, stale-UI invalidation on character switch.
- `tests/test_h35e_productivity_desktop.py`: synthetic local-DB + IPC + C# source contract tests. Prior radial tests are updated only where they assumed all Productivity items must remain disabled.

## Windows test commands

From repository root (on the H35-D2 branch with a clean working tree):

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h35e-productivity-desktop-readonly
python -m unittest discover -s tests -p "test_h35e_productivity_desktop.py" -v
python -m unittest discover -s tests -p "test_h35d*.py" -v
python -m unittest discover -s tests -p "test_h35[bc]_local_*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar --character capri
```

Manually select all four PLAN entries; confirm empty DB shows empty state without creating `productivity.db`, existing entries display after reopening, tabs/pages/month navigation work, and no writes or reminders fire. Check keyboard focus, scroll, screen edge, multi-monitor DPI, old Persona Fan layout, voice activity, character switch and disabled Assistant mode. Confirm no network or model use due to merely opening PLAN. User-created text may be private; only share redacted screenshots/logs.

## Next milestones

H35-F: typed, separately approved create/edit/delete routes for Calendar/Notes/Todo/Reminders via chat and voice, while preserving single-use preview, SQLite revision checks, and consent. Then UI-R5: optional user-controlled Windows notification presenter, fullscreen/quiet-hour rules, persistence/restart behavior and actual one-time shown acknowledgement. Neither is part of this branch.
