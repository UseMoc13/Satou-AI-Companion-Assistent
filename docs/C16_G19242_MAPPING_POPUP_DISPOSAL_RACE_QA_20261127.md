# C16-G19.2.4.2 — Gesture Mapping ToolStripDropDown disposed during native mouse/closing

**Date:** 2026-11-27, Asia/Jakarta  
**Branch:** `feature/c16-g19-2-4-2-popup-disposal-race-fix`  
**Parent:** `feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix`  
**Windows build, smoke and native UI acceptance for THIS branch: PENDING.**

## Owner's actual G19.2.4.1 test result

- Python G9 curated offline gesture: **729/729 PASS**, camera OFF, cursor_moves 0, cloud OFF.
- Desktop smoke: **730 checks / 0 failures PASS** (prior `CS0165 resumedPacket` fixed).
- Desktop .NET 10 build: **SUCCESS** with only legacy `SettingsForm.receiveFacts` **CS0649** warning.
- `Start-Capri-Full.cmd`: Voice F9 ready and Capri Settings opens.
- User screenshot shows WinForms **Satou — Kesalahan antarmuka** while opening/choosing a Gesture Mapping selector. Actual `%LOCALAPPDATA%\Satou\desktop-errors.log` includes two **System.ObjectDisposedException** cases with `Object name: 'System.Windows.Forms.ToolStripDropDown'`:
  1. Native `ToolStripManager.ModalMenuFilter.CloseActiveDropDown` → `SetVisibleCore` → `CreateHandle`: WinForms still closing native dropdown after it was disposed.
  2. `SettingsForm.CapriMappingPopupChoice.<OnClick>g__CommitSelected` around `SettingsForm.cs:2114`, then `ListBox.WmMouseUp`: explicit `popup.Close(...ItemClicked)` attempted after disposal.
- The older log `lifecycle voice_feed_eof` and `avatar_form_closing_UserClosing` at 12:31 are from an earlier closing context; the **12:33 ObjectDisposedException** specifically identifies the problematic Mapping popup lifetime. No need to guess that the voice feed triggered this popup exception. New G19.2.4 packet guards remain in place.

## Root cause confirmed in source, targeted source fix

Prior `SettingsForm.CapriMappingPopupChoice` did:
- `popup.Close(...)` synchronously inside `ListBox.MouseUp` or Escape.
- `popup.Closed += ... popup.Dispose()` synchronously inside WinForms' native modal menu filter.
- `picker.Dispose` also directly disposed the still-open `ToolStripDropDown`.

This is a **native menu lifecycle/reentrant dispose race**, not a G9/Python pose detector, voice-model routing, or mapping JSON issue.

G19.2.4.2:
1. Changes only the two custom mapping pickers; generic Settings ComboBoxes are unchanged.
2. Captures the existing WinForms `SynchronizationContext`; **posts** Close/Dispose for a later UI message instead of running in `WM_MOUSEUP`/`Closed` event. If no current context is present, a live picker uses `BeginInvoke`.
3. Adds a per-popup `CapriMappingPopupCloseGate`: first close request wins, duplicate mouse/keyboard events cannot queue a second close; native `Closed` marks that popup terminal.
4. `CommitSelected()` checks picker/list/popup not disposed, then updates the selected draft and **requests** deferred close; Enter/ESC/second click all use deferred closing, not native `Close` inside input callback. The `Closed` handler **never synchronously disposes** its popup.
5. If Settings/picker is disposed with popup still open, cleanup is also **posted to the UI**; a closed popup is only disposed on a subsequent message. No additional background thread, retry timer, automatic camera/input or popup autorelaunch.
6. The existing 13 pose/20 actions, mapping draft validation/persistence, protected open-palm release, cursor-stationary scroll, G15 typed consent, F12/Stop and Capri Voice/Mic are not modified.

## Smoke + Windows QA

Four pure headless close-gate smoke tests were added to the already linked `SettingsVisualTheme.cs` helper. These assert one queued close only, duplicate rejection, terminal state, and independent new popup reopen. This raises the expected C# smoke total **730 → 734**; native WinForms mouse z-order and disposal still require owner Windows interaction.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-4-2-popup-disposal-race-fix

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Expected, NOT YET owner-tested on G19.2.4.2:** desktop build success (old CS0649 may remain), **734 checks/0 failures** C# smoke, **729/729** Python curated, Voice F9-ready.

**Manual regression (leave gesture camera OFF):**

1. Close previous Capri instance; open Settings → **Gesture Mapping** in freshly built desktop. Open **Pilih pose**; click between Kepalan / Shaka / OK / Peace at least 20 times. Then repeat **Aksi untuk pose**, including items at bottom such as Mic and Keyboard 1–5. Selection is **draft only**, no Windows action executed.
2. While dropdown is open, hit **ESC**, click outside to dismiss, reopen, press up/down + **Enter**; double-click/rapidly repeat. No **Satou — Kesalahan antarmuka** warning.
3. Scroll Settings to the bottom and open dropdown when near display bottom; popup should still overlay panel (G19.2.2 placement) and scroll normally.
4. Close Settings while dropdown is open, reopen Settings, navigate to Gesture Control and back, then try opening both mapping selectors again. Avatar/dock/Settings should remain alive.
5. Keep Settings open and edit mapping draft for 5–10 minutes. Confirm Voice F9-ready, avatar stays visible, and the previous `System.ObjectDisposedException` **does not recur with a new timestamp**.
6. Confirm `SIMPAN DRAFT G19` persists after re-opening Settings and legacy G15 toggles/deadzone are unaffected.

If the error recurs, **before stopping Voice**, use another PowerShell:

```powershell
Get-Content "$env:LOCALAPPDATA\Satou\desktop-errors.log" -Tail 70
Get-CimInstance Win32_Process -Filter "name = 'dotnet.exe'" |
  Where-Object { $_.CommandLine -like '*Satou.Desktop.dll*' } |
  Select-Object ProcessId, CommandLine
```

Review machine paths in the log before posting. Older errors may remain in the file: use timestamps to isolate the new exception. No automatic restart, deletion of local untracked backups, or keyboard/mic/camera permission escalation.

[Project status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [G19.2.4 lifecycle audit](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).
