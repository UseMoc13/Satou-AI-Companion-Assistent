# H35-E3 — Universal Tool Workspace: browser tabs + crash hardening

**Branch:** `feature/s13-d2d3h35e3-universal-tool-workspace`
**Base:** `feature/s13-d2d3h35e2-productivity-dockable-windows`
**Status:** Implementation candidate; **unverified on the owner's Windows host**. Do not claim runtime acceptance from source contracts.

## User goal (24 Nov 2026)

- A simple browser/Windows Terminal-like tab bar with a compact **+** action, no always-present `Pisahkan` or `Gabung` toolbar buttons.
- Drag any feature tab onto another workspace tab bar to merge; drag out to create a separate window; preserve the feature control and current page state. Right-click tab remains an accessibility fallback.
- Use the same desktop workspace for more tool surfaces over time; initial accessible tabs are model **Console**, Calendar, Notes, Todo and Reminders.
- Fix the current `Cannot access a disposed object: System.Windows.Forms.ContextMenuStrip` crash and make unexpected desktop GUI exits diagnosable without stopping Python voice.

## Delivered shell and boundaries

`ProductivityForm.cs` remains the implementation filename/class for backward compatibility, but the visible window is now **Satou Workspace**. A single workspace manages several independent top-level windows and re-parents already-open controls rather than duplicating per-feature state.

The **Console** (`WorkspaceTerminalPage.cs`) is a safe typed model chat surface. It sends to the *existing*, authoritative `chat.submit`/`tools.catalog` bridge via `AvatarForm.SendTypedChat`; chat result messages route by request ID to the terminal. It is **not PowerShell, cmd.exe, a ConPTY shell or a general Python REPL**. No arbitrary OS commands are executed by this surface. `/tools` is the only slash catalog command supported here; tool execution/approval remains through the existing validated ChatPanel palette. The console chat ID conforms to Python's `^chat-...` validator and the input is bounded to 500 characters. A 120-second watchdog prevents an indefinitely locked input if a reply never arrives.

The four existing Productivity tabs remain **read-only**, with data served over the validated `productivity.request`/`productivity.result` IPC. This work does not grant write permissions, move data, run extra web research, or create new providers.

### Menu and drag safety

- The old `ContextMenuStrip.Closed` callback disposed the menu synchronously. Menu retirement is now deferred to the next UI message; remaining menus are disposed when their host form is disposed.
- Menu actions that close or move the hosting tab/form also post to the UI event queue, avoiding disposal while WinForms is still processing the menu item.
- Cross-window tab drops schedule reparenting after `DoDragDrop` completes.
- `Program.cs` records recoverable UI exceptions locally at `%LOCALAPPDATA%\\Satou\\desktop-errors.log`. Python's `VisualVoiceFeed` reports unexpected nonzero child GUI exits while the voice loop remains active. **This is detection, not an automatic relaunch**.

## Open behavior and keyboard shortcuts

| Action | UX |
|---|---|
| PLAN > Console model | Open/focus Console in its own Workspace window |
| PLAN > Calendar / Notes / Todo / Reminders | Open/focus existing feature window |
| Click + (or Ctrl+T) | Choose an available tool; existing feature moves into this window |
| Drag tab to another Workspace tab bar | Move tab into destination, preserving content |
| Drag tab outside its window | Detach into a new window when source has multiple tabs |
| Right click tab | Detach, move to another window, close |
| Ctrl+W | Close focused tab |
| Ctrl+Shift+N | Detach focused tab (when source has >1 tabs) |

**Known scope limitations:** A one-tab window is already standalone; dragging its only tab into empty desktop space does not create a duplicate window. The tab strip is native WinForms owner-drawn rather than a full custom titlebar. This candidate does not yet embed existing ChatPanel or system terminal, list every tool in the + menu, or persist a restored layout across restarts. Extensibility is staged: each future tool supplies a dedicated View + typed backend client + explicit permission policy, registered into this shell rather than creating another unrelated window.

## Owner Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h35e3-universal-tool-workspace

python -m unittest discover -s tests -p "test_h35e*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj

python main.py --voice --avatar --character capri
```

Manual acceptance, in order:

1. Open Notes and Calendar separately. Their window titles must say `Satou Workspace` and only tabs + a compact `+` appear (no persistent Pisahkan/Gabung).
2. Drag Notes onto Calendar's tab bar; source window closes, destination shows both. Drag Notes out to desktop: separate again.
3. Use + to bring an already-open Todo to the active group. Switch between notes and calendar without losing pagination or month.
4. Open PLAN > Console model; type `Halo Satou`, then `/tools`; confirm response and no hanging input. `!dir` must not execute shell commands. Tool approvals still occur only through existing ChatPanel.
5. Repeat tab merge/close/context menu rapidly, including closing the last tab. There must be no `System.Windows.Forms.ContextMenuStrip` disposed-object dialog.
6. While voice runtime runs, open/close Workspace repeatedly. Avatar/dock and terminal voice loop must stay responsive; check for accidental character state crossovers.
7. Test window resizing, moving across multiple monitors, ALT+TAB, keyboard shortcuts, DPI scaling, and long text wrapping.
8. If GUI unexpectedly disappears, collect `%LOCALAPPDATA%\\Satou\\desktop-errors.log` and a short terminal log with the exit-code warning. **Do not upload logs without redacting sensitive paths/chat content.**

## Follow-up architecture milestones

- **H35-E4:** independent desktop ApplicationContext + explicit GUI session lifecycle, optional owner-approved GUI reopen, robust tool page registry, move chat transcript/tool previews into Console, and editable/restorable workspace layout.
- **H35-F:** user-approved Productivity CRUD through typed backend; not implied by a tab view.
- **H36+:** screens/OCR, file explorer, web research, system status and tool execution panels use common per-tool permissions, not direct WinForms local commands.
