# H35-E3b — Modern workspace polish + cursor-following tab detach

**Branch:** `feature/s13-d2d3h35e3b-workspace-polish-drag`
**Base:** H35-E3 Universal Tool Workspace, Windows owner visual check on 2026-11-24.
**Status:** Source changes committed. **Windows .NET build, live OLE drag and visual acceptance remain to be tested by owner**.

## Owner feedback

- The shared Console, Calendar, Notes and Reminders windows work as a foundation.
- UI should be simpler, more minimal and modern.
- When dragging a tab away from its source window, the detached window used to appear at a fixed offset in front of the source instead of following the cursor.
- Initial H35-E3 Windows tests showed 26/27 Python tests passed; the single failing test was a false assertion that the explanatory text `cmd.exe` must be absent from the C# source. No actual `Process.Start` was used in that console. .NET build succeeded with 3 nullable warnings.

## What changed

### Browser-style tab drag

The old `DetachCategory` used `CreateWindow(source.Bounds)`, which placed a newly detached window at `source.Left + 34, source.Top + 34` regardless of the cursor. H35-E3b now:

1. Captures the user's mouse-down offset from the outer window (`dragGrabOffset`).
2. During the OLE `DoDragDrop` loop, `GiveFeedback` / `QueryContinueDrag` update a lightweight `WorkspaceDragPreview` **under the cursor** when it leaves the tab strip.
3. The drag preview never copies page text, private notes, or screenshots. It is a click-through, non-activating, opacity-reduced *window outline*, rather than a live duplicate of the content.
4. When the cursor moves over a Workspace tab bar, the preview hides so the bar can receive the merge.
5. After release over empty desktop (not canceled by Escape), a real window is created at the final preview-aligned position. Its page is reparented exactly once *after* the drag is resolved.
6. Geometry uses `Screen.FromPoint(pointer).WorkingArea`, retaining the pointer grab offset and keeping the window on the release monitor.
7. Escape cancels without detach. Drag onto another Workspace tab strip still merges. A single-tab window does not create a redundant detached window.

This avoids moving/disconnecting live WinForms controls in the middle of the OLE drag callback, which would risk disposed-control crashes.

### UI polish

- `ProductivityForm`: dark system titlebar via DWM when supported, native Windows minimize/maximize/resize retained; rounder subdued tabs and smaller +.
- `ProductivityPage`: simpler title, consistent spacing/color, centered *single* empty-state message instead of two oversized blank boxes, detail pane only after an item is selected, page controls shown only when useful (calendar month navigation always available).
- `WorkspaceTerminalPage`: minimal console header, less clutter, and pending status kept in a small header instead of leaving a stale `[Memproses...]` line in the transcript.
- Existing backend IPC, read-only data policy, and tool approvals unchanged.

### Regression maintenance

- Corrected H35-E3 test to check executable APIs instead of rejecting the word `cmd.exe` in a documentation comment.
- Added `tests/test_h35e3b_workspace_polish.py` source-level contracts.
- Added explicit null checks for WinForms `TabPages[category]` lookup paths implicated by previous CS8602/CS8604 warnings.

## Windows owner acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h35e3b-workspace-polish-drag

python -m unittest discover -s tests -p "test_h35e*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj

python main.py --voice --avatar --character capri
```

If the focused tests and build pass, perform the deeper full regression:

```powershell
python -m scripts.run_h21_validation --mode full --deep
```

**Manual drag matrix:** Open Console + Reminders as two tabs in one window. Grab Reminders near its left edge. Pull down outside the tab strip: a translucent window outline should track the cursor *while the mouse is held*. Release near the desktop's bottom-right: the new real window should appear there, aligned with the cursor grab offset (not at +34,+34 from source). Repeat toward top-left and another monitor. Escape should keep tabs unchanged. Drag the new Reminders tab back over Console's tab bar: it should merge. Try the same with Notes and Calendar, tab close during normal operations, Alt+Tab, maximize/minimize, and resize.

**Windows-specific limitations:** The WinForms-native titlebar stays in place for reliable OS window controls; this is a dark titlebar request, not a custom fully borderless Chrome replica. The drag preview is a ghost/outline (no private screenshot or live duplicated content). DWM dark caption support varies with Windows version. Actual tab gesture and DPI behavior require owner acceptance; source checks do not prove OS drag behavior.

If avatar closes unexpectedly, see `%LOCALAPPDATA%\\Satou\\desktop-errors.log` and redact sensitive paths/contents before sharing.
