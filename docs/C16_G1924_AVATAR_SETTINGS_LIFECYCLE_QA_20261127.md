# C16-G19.2.4 — Capri avatar disappears during Gesture Mapping / Settings

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-2-4-avatar-settings-lifecycle-audit`  
**Parent:** `feature/c16-g19-2-3-winforms-wfo1000-popup-fix`  
**Status:** source change committed; Windows build/native recurrence validation PENDING.

## Owner observed, G19.2.3 Windows

- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS** with historical `SettingsForm.receiveFacts` CS0649 warning. G19.2.2's WFO1000 `SelectedIndex` failure fixed.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **726 checks / 0 failures PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **729/729 PASS**, camera OFF, cursor_moves=0, cloud OFF.
- `Start-Capri-Full.cmd` twice reaches Voice F9-ready, Supertonic/Whisper warmed; `model=gemma3:4b` appears, separate S16 routing issue. Owner manually closes Voice with `Ctrl+C` / `Terminate batch job` after noticing **avatar/Settings vanish during longer Settings gesture editing** while terminal Voice still runs.
- **Do not claim proven root cause**: supplied terminal log does not contain desktop crash stack, desktop PID/exit code at disappearance, or `%LOCALAPPDATA%\Satou\desktop-errors.log`. Could be hidden avatar, desktop exit 0/exception, popup lifetime, or a voice feed transport EOF.

## Code audit findings

1. **Confirmed risky close path:** `AvatarForm.ReadVoicePhaseLoopAsync` had a single outer catch for `JsonException`; **one malformed JSON display packet** ended the entire reader; its `finally` immediately dispatched `Close()` on the main avatar form. This can terminate UI with exit code 0 while Voice Python survives, even though an invalid **display-only** packet should just be dropped. This is a vulnerability regardless of whether it caused this owner's disappearance.
2. **Missing visibility diagnostics:** the legacy avatar `Hide`, main `FormClosing` and normal stdin EOF were not recorded as explicit lifecycle reasons; `VisualVoiceFeed._read_gui_loop` printed unexpected exit only for nonzero code, so normal exit 0 could look like no error in terminal.
3. **Popup lifecycle audit:** Night City mapping selectors created a fresh top-level `ToolStripDropDown` on each opening; now each control tracks and owns at most one popup and disposes it when disposed to reduce stale windows during prolonged Settings editing.
4. **Existing exception file:** `Program.cs` already catches and writes WinForms background/UI exceptions to `%LOCALAPPDATA%\Satou\desktop-errors.log`. The parent launches the GUI with suppressed stderr to avoid leaking user content. The owner did not share this file; don't infer stack trace.

## G19.2.4 committed changes

- New `apps/satou-desktop/VisualVoicePacketGuard.cs`: bounded `JsonDocument` parsing with `MaxDepth=32`, reject non-objects, oversized >48K, invalid JSON; typed recoverable per-packet data errors.
- `AvatarForm.ReadVoicePhaseLoopAsync`: catch/reject individual malformed or invalid JSON packets, **continue reading** next event rather than implicitly closing main window. Only a real pipe EOF or stream transport error retains the existing cleanup/close behavior. Log up to the first 3 rejected packets without packet contents.
- `Program.LogDesktopLifecycle`: local, bounded, content-free markers `avatar_hidden`, `avatar_form_closing_<reason>`, `voice_feed_eof`, `voice_feed_error_<exception-type>`, `voice_packet_rejected/invalid`, in `%LOCALAPPDATA%\Satou\desktop-errors.log`. No new personal records, transcripts, gesture frames or coordinates.
- Python `satou/desktop_bridge/voice_feed.py`: unexpected GUI stdout termination now prints exit code **including 0** or an unknown process state in the terminal; does not restart GUI or affect Voice.
- `SettingsForm.CapriMappingPopupChoice`: tracks at most one active popup per picker; ensures its popup is disposed if picker Settings is disposed, reducing unowned popup HWNDs. No new actions or permission.
- `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` links new guard; 4 additional pure tests in `Program.cs` verify valid/invalid/out-of-bounds JSON, resume after malformed packet, distinct IO error classification.

**Unchanged:** legacy G15 explicit typed consent, camera OFF default, F12/STOP, all G19 draft mapping JSON and toggle persistence, active click/scroll, voice engine/STT/TTS, old Git untracked files.

## G19.2.4 Windows owner validation and G19.2.4.1 hotfix (2026-11-27 WIB)

**Observed on G19.2.4:** .NET desktop build SUCCESS (only historical CS0649), Python offline curated **729/729 PASS**, launcher Voice F9-ready. **Desktop smoke FAILED TO COMPILE** at `apps/satou-desktop-smoke/Program.cs(4325,5)` with `CS0165` `resumedPacket`; therefore **730 checks did not execute**. This was a short-circuit `&&` definite-assignment error in the new smoke fixture, not an avatar runtime error. **G19.2.4.1** `feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix` splits the two `TryParse` expressions into independent statements, keeping the same guard assertions and target **730/0 (pending)**. No production code changed on hotfix. Continue planned UI regression/long-session avatar disappearance diagnosis after clean smoke result.

## Windows QA for G19.2.4 (targets, NOT YET observed)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-4-avatar-settings-lifecycle-audit

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Expected:** desktop build success (old CS0649 may persist), smoke **730 checks / 0 failures**, curated Python **729/729**. Need owner Windows run to verify.

**Native reproduction:** leave Capri Settings → Gesture Mapping open, switch pose/action, scroll and save a draft, then keep the Settings window open for several minutes. Confirm avatar/dock/Settings stay visible; dropdown is in front, ESC/Enter/mouse work; Voice F9 works; no camera/OS gesture starts by editing. Also test closing the Settings window and reopening from dock, and deliberately hiding/re-summoning avatar to distinguish expected hide.

**If avatar disappears again while Voice terminal stays alive**, before closing Voice, capture:

```powershell
Get-CimInstance Win32_Process -Filter "name = 'dotnet.exe'" |
  Where-Object { $_.CommandLine -like '*Satou.Desktop.dll*' } |
  Select-Object ProcessId, CommandLine
Get-Content "$env:LOCALAPPDATA\Satou\desktop-errors.log" -Tail 35
```

Process may already have exited (no matching dotnet row), or may still run with a hidden avatar. Log markers: `avatar_hidden` = intentional/inadvertent Hide without proof of crash; `avatar_form_closing_...` = normal Form closing; `voice_feed_eof` = managed visual pipe ended; `voice_packet_rejected/invalid` = malformed packet dropped while GUI should remain; `WinForms UI` / `Unhandled (fatal)` = exception and stack. **Review log before sharing:** stack paths might include machine/user paths; never post private chat transcripts, .env or API keys.

Do not automatically relaunch desktop or auto-start camera; final goal requires no change in user-authorized gesture session semantics. If logs show a different cause, fix based on actual evidence rather than assuming the packet parser was definitive.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).
