# C16-G19.2.5 — Capri Gesture Mapping: per-pose Trigger / Hold checkbox modes

> **Historical baseline:** This page describes the G19.2.5 **draft-only** behavior and owner QA. The new G19.3a branch connects a **default-OFF, manually consented next-session mouse/scroll runtime mapping**. See [C16-G19.3a active runtime QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md) for the current behavior and safety limits. Do not use the old draft-only description as the latest implementation status.

**Date:** 2026-11-27 WIB
**Branch:** `feature/c16-g19-2-5-trigger-hold-mode-checkboxes`
**Parent:** `feature/c16-g19-2-4-2-popup-disposal-race-fix`
**Windows QA:** PENDING (source committed; Windows native build, smoke and menu acceptance not run by connector).

## Owner baseline (actual Windows evidence on G19.2.4.2)

- `dotnet build apps/satou-desktop/Satou.Desktop.csproj` **SUCCESS**, only historical `SettingsForm.receiveFacts` CS0649 warning.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` **734 checks / 0 failures PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline` **729/729 PASS**, camera OFF, cursor_moves 0, cloud OFF.
- `Start-Capri-Full.cmd` reached Capri Voice F9-ready. User reports G19.2.4.2 mapping dropdown appears stable; this is owner subjective live acceptance, not exhaustive F12/gesture real-camera test. Prior `ToolStripDropDown ObjectDisposedException` is not observed in the supplied G19.2.4.2 output.

## User request and implementation

On **Capri → Settings → CAPRI AVATAR → Gesture Mapping → POSE → ACTION / DRAFT**, each of the 13 poses now has two independent **checkboxes**:

| Trigger | Hold | Meaning in future dispatcher (DRAFT only today) |
| --- | --- | --- |
| ✅ | ☐ | Once, after the pose has been stable for `Trigger dwell (ms)` |
| ☐ | ✅ | Hold after `Hold start (ms)` until pose release / max hold / F12; repeat applies to future eligible hold actions |
| ✅ | ✅ | Trigger once plus Hold on the same pose, governed by their separate timing settings |
| ☐ | ☐ | Allowed only for a **disabled** draft; **enabled** pose requires at least one selected mode |

**Important:** the Trigger/Hold combo is not yet connected to native mouse, scroll, keyboard, mic or any other OS action. Existing G15 live Hold Kiri/Hold Kanan/Scroll toggles and explicit session consent remain separate and unchanged.

UI behavior:
- New Night City row `Mode aksi (draft)` has `Trigger` and `Hold` checkboxes side by side.
- `Trigger dwell` input is enabled when Trigger is checked. `Hold start`, `Max hold`, and `Repeat` inputs are enabled when Hold is checked. `Cooldown` requires at least one mode. Disabled timing values are retained in the draft (not cleared).
- Mode preview updates: Trigger saja / Hold saja / Trigger + Hold. If Enabled is checked but both modes unchecked, preview warns and Save refuses with a direct explanation.
- Selecting a different pose captures the old pose flags; reopening Settings restores both flags from the stored JSON.
- Protected `neutral_none` and `open_palm` remain noneditable release states: only `pause_release`, enabled, `TriggerEnabled=true`, `HoldEnabled=false`, cursor OFF. These are safety/freeze/release states.
- No changes to the popup lifecycle/fix from G19.2.4.2.

## File/schema compatibility

- Changes to `apps/satou-desktop/CapriGestureMappingPreferences.cs`: add public init-only `TriggerEnabled=true` and `HoldEnabled=false` properties **on the v1 record body**, not positional constructor parameters. Thus older `capri-gesture-mapping-v1.json` documents omitting these properties load with those safe defaults, while retaining all previous selected pose IDs, action IDs and timing. `SchemaVersion=1` remains unchanged.
- Stored draft location remains `workspace/avatar/capri-gesture-mapping-v1.json`; existing G15 active `capri-gesture-preferences.json` remains unchanged. No new migration or overwrite of unrelated local files.
- Profile validation rejects enabled poses with BOTH modes false. Disabled rows with both false are allowed for editing. Protected release states reject unsafe mode flags. Existing bounded timing, no arbitrary action ids, scroll-cursor stationary checks remain.
- `SettingsForm.cs` adds only two checkbox controls, per-pose load/capture, mode preview/validation, and timing enablement.
- `apps/satou-desktop-smoke/Program.cs` adds **9** pure .NET smoke assertions: defaults, trigger-only, hold-only, both, invalid none when enabled, allowed none when disabled, protected release, two-mode JSON persistence with G15 isolation, and **legacy JSON without mode keys** still loading saved action/timing with default mode.

## Windows QA commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-5-trigger-hold-mode-checkboxes

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Targets only, NOT yet observed for G19.2.5:** .NET main build PASS (old CS0649 may remain), **743 checks / 0 failures desktop smoke** (734 + 9), **729/729 Python curated**, Voice F9-ready.

**Manual camera-OFF acceptance:**

1. Settings → CAPRI AVATAR → Gesture Mapping. Open `Shaka`, select an arbitrary draft-only action (`Klik tengah`, for example); check **Trigger** only and observe only Trigger dwell enabled; save draft, close/reopen Settings, confirm flag and action persist.
2. Select **Hold** only; observe Hold start, Max hold and Repeat enabled while Trigger dwell disabled. Save, reopen, confirm.
3. Check **Trigger and Hold** together; confirm timing inputs available and both checkboxes survive pose switching and application relaunch.
4. Check neither while `Aktif dalam draft` is ON → warning `DRAFT TIDAK VALID`; Save must refuse with no corrupted file. Uncheck Enabled, then Save with both OFF → allowed, persisted disabled draft.
5. Inspect `Tidak terdeteksi` and `Telapak terbuka`: release mode checkboxes should be locked (Trigger ON, Hold OFF); action/enable settings protected.
6. Test scrolling and changing pose/action dropdown at least 20 times; click outside and ESC; no WinForms `ObjectDisposedException`, avatar/Settings remain alive. G19.2.4.2 popup fix retained.
7. Compare existing **G15 active toggles**, deadzone and sensitivity before/after saving draft; they must not change. Selecting Trigger/Hold must not start the camera or execute a single click, scroll, keyboard key or Mic action.
8. If UI error occurs, inspect latest entries of `%LOCALAPPDATA%\Satou\desktop-errors.log` and compare timestamps; never delete the file or local untracked data.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
