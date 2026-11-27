# C16-G19.2.3 — WinForms WFO1000 popup SelectedIndex serialization fix

**Date:** 2026-11-27 WIB
**Branch:** `feature/c16-g19-2-3-winforms-wfo1000-popup-fix`
**Parent:** `feature/c16-g19-2-2-mapping-dropdown-popover-fix`

## Actual owner evidence on parent G19.2.2

- Python curated gesture bundle: **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF).
- Desktop smoke: **726 checks / 0 failures PASS** (six new top-level popup placement checks).
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **FAILED** with **WFO1000** at `SettingsForm.cs(1994,22)`, the custom `CapriMappingPopupChoice.SelectedIndex` property not declaring a WinForms designer serialization policy.
- Other unrelated warning: `SettingsForm.receiveFacts` **CS0649** (preexisting).
- `.\Start-Capri-Full.cmd` **did NOT launch Voice/Gesture**, because it first tried to rebuild the desktop application and hit the same WFO1000 error. **No visual validation** of the new dropdown popup on this branch was possible.

## Root and minimal fix

The mapping popup control is a subclass of WinForms `Button` with a new runtime-only `SelectedIndex` property. In .NET 10 WinForms analyzers, designer serialization policy needs to be explicitly specified for a new custom control property (same class of issue that previously affected `CapriGestureDeadzonePreview.DeadzonePercent`).

Change `apps/satou-desktop/SettingsForm.cs` only:
- Add `using System.ComponentModel;`.
- Add `[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]` to `CapriMappingPopupChoice.SelectedIndex`.

This tells the designer not to serialize the runtime-only property, retaining the original setter behavior, event, popup geometry, scroll, mouse and keyboard handling. No suppression, analyzer disabling or change to startup, permissions, G15 legacy mapping or draft-only G19 mapping. No change to Python suite, .NET smoke file list or counts.

## Windows retest — targets, not yet observed on G19.2.3

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-3-winforms-wfo1000-popup-fix

python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Expected: Python **729/729**, smoke **726 checks/0 failures**, desktop build success (historical CS0649 may remain) and Capri Voice F9-ready.

Then validate **Settings → CAPRI AVATAR → Gesture Mapping** dropdowns (`Pilih pose`, `Aksi untuk pose`): popup above sibling fields, scrollable to Keyboard slots, mouse selection, arrows+Enter, ESC cancel, flip above near screen bottom, and saved choice persists. Verify separate Gesture Control is intact and typing/selecting a draft mapping does not start the camera or produce desktop input. Screenshots/user native validation required to confirm z-order; compiler success alone is not visual proof.

Do **not** run `git reset` / `git clean` or stage unrelated local untracked files.

[Project status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [G19.2.2 popup QA](C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md).
