# H35-E2 — Dockable Productivity Windows

**Branch:** `feature/s13-d2d3h35e2-productivity-dockable-windows`
**Base:** H35-E read-only Productivity panel, owner-validated 24 November 2026.
**Status:** Code implementation; Windows build and live desktop acceptance required.

## Goal

Calendar, Notes, Todo and Reminders each open as **their own independent window** from the existing PLAN radial menu. Windows may remain separate so several features can be visible on screen at once. The user can also **join features into a tabbed window**, akin to browser tabs, and detach a tab into its own window. Existing tabs and page state should survive moving between windows.

## Proposed UX

1. From avatar radial menu, choose PLAN > Calendar. Calendar opens in its own window.
2. Choose PLAN > Notes. Notes opens in another window rather than silently replacing Calendar.
3. Use the **+ Tab** action in a window to attach another already-open feature (or open an available feature directly in that window). Switching tabs does not erase the other feature.
4. Detach a tab using its tab menu or a dedicated **New window** action. Moving a tab into another window should not duplicate the same module.
5. An existing module requested again via PLAN should focus its current window and select its tab, not create duplicate state.
6. Closing one window must not destroy an unrelated window. Closing the avatar or changing active character disposes private UI references and cancels stale result routing.

This is a **layout refactor only**. No backend service, SQLite table, content, memory, permissions or tool approvals are changed. Keep Python the authoritative read-only data source over typed `productivity.request`/`productivity.result`. The GUI never accesses SQLite directly. There is no automatic creation/edit/delete, scheduling or reminder acknowledgment.

## Architecture

- `ProductivityPage.cs`: reusable read-only content control per feature; maintains pagination/month state and its own pending request ID.
- `ProductivityForm.cs`: desktop workspace and tabbed host windows, attach/detach navigation and lifecycle.
- `AvatarForm.cs`: opens independent or existing feature windows through the workspace and passes replies to the matching page.
- `tests/test_h35e2_productivity_dockable.py`: source and behavior-oriented contracts; existing H35-E and radial tests must continue passing.

## Owner Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h35e2-productivity-dockable-windows

python -m unittest discover -s tests -p "test_h35e*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar --character capri
```

**Manual matrix:** two separate windows simultaneously; merge into one tab group; split again; reopen a feature from PLAN; independent pagination/month per feature; close one window without closing others; scroll with mouse/keyboard; taskbar, resize, Alt+Tab; screen edges, DPI scaling and multiple monitors; quick character switch/voice processing; no accidental SQL writes or tool prompts.

If a menu action or drag/drop shortcut is not supported by the delivered build, note that discrepancy explicitly; don't treat source-level tests as proof of working Windows interactions.

## Later work

H35-F remains user-approved write flows via conversation. Reminders background scheduler/Windows notifications are a separate milestone; opening a view is never delivery acknowledgement.
