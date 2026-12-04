# C16-G19.2.1 — Missing mapping source link in smoke csproj (Windows QA pending)

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-2-1-smoke-mapping-source-link-fix`  
**Parent:** `feature/c16-g19-2-gesture-mapping-separated-ui`

## Owner actual G19.2 Windows logs

- `git switch --track origin/feature/c16-g19-2-gesture-mapping-separated-ui` succeeded.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **729/729 PASS**, camera OFF, cursor_moves 0, cloud OFF.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **FAILED TO COMPILE** with many CS0103/CS0246 at `Program.cs` approximately lines 4312–4380: `CapriGestureMappingPreferences` was not found. Therefore **720 checks/0 failures was NOT achieved** on G19.2.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS** with one previous warning `SettingsForm.receiveFacts` CS0649. This is a separate WinForms build; it does not prove the smoke test passed.

## Confirmed cause and one-file patch

`apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` uses manually enumerated `<Compile Include="../satou-desktop/…"` paths. G19.2 added `CapriGestureMappingPreferences.cs` and consumed its types in the smoke runner without adding the new source file to that explicit `ItemGroup`. The main desktop .csproj uses SDK default globbing, so it compiled the new source successfully while the smoke project could not resolve the type.

G19.2.1 adds **only** this line adjacent to the existing `CapriGesturePreferences.cs` link:

```xml
<Compile Include="../satou-desktop/CapriGestureMappingPreferences.cs" Link="CapriGestureMappingPreferences.cs" />
```

**No code paths changed:** UI (Gesture Control separate from Gesture Mapping), draft-only mapping profile, G15 consent, G17.8 camera startup, F12/Stop, OS mouse/scroll, voice/chat/mic and JSON values are unchanged. Preserve user's untracked local files.

## Owner Windows QA (NOT YET OBSERVED G19.2.1)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-1-smoke-mapping-source-link-fix
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Targets only:** Python **729/729**, .NET desktop smoke **720 checks / 0 failures**, desktop build SUCCESS (pre-existing CS0649 may persist). We cannot run native Windows .NET smoke/build from connected GitHub edits; don't claim until owner sends logs. After successful automated QA, launch `.\Start-Capri-Full.cmd` and verify Capri Settings two separate **Gesture Control** and **Gesture Mapping** sidebar entries, then test safe Settings-only persistence per [G19.2 QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md) with camera OFF. Draft pose action selection must never invoke new OS input.

If the new build fails, collect precise source error lines; do not guess or reset/clean working tree.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).
