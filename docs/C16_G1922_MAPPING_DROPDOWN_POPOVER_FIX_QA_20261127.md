# C16-G19.2.2 — Gesture Mapping Night City dropdown overlay / z-order repair

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g19-2-2-mapping-dropdown-popover-fix`  
**Parent:** `feature/c16-g19-2-1-smoke-mapping-source-link-fix`  
**Windows native UI acceptance of THIS BRANCH: PENDING.**

## Owner evidence on parent (observed; don't relabel as G19.2.2 PASS)

Owner checked out G19.2.1 and shared actual terminal output:

- Python gesture curated: **729/729 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`.
- .NET desktop smoke: **720 checks / 0 failures PASS**. This verifies G19.2.1's explicit `CapriGestureMappingPreferences.cs` source-link hotfix.
- .NET desktop main `dotnet build`: **SUCCESS**, historical `SettingsForm.receiveFacts` **CS0649** warning only.
- `Start-Capri-Full.cmd`: Capri Voice F9-ready, Whisper and Supertonic initialized; still displays `model=gemma3:4b`, unrelated S16 provider audit.
- Owner screenshot in Settings → Capri Avatar → Gesture Mapping shows selected **Kepalan** and **Scroll 4 arah**. The action dropdown list draws **beneath sibling setting rows / partially outside form's bottom edge**, leaving lower entries (Mic, Keyboard 1–5) visible underneath the Settings window instead of as an overlay. This is a presentation issue; Python and smoke checks cannot prove popup z-order.

## Code changes

The two Gesture Mapping selectors, **Pilih pose** and **Aksi untuk pose**, no longer use the generic WinForms `MakeChoice` / owner-drawn `ComboBox`. The generic combo behavior in other Settings pages is unchanged.

New nested `CapriMappingPopupChoice : Button` in `apps/satou-desktop/SettingsForm.cs`:

1. Styled Night City push selector with selected label and arrow.
2. Click or keyboard activation creates a native **`ToolStripDropDown`**, hosting a themed owner-drawn, scrollable `ListBox` with a **real top-level popup**; it is not clipped or ordered behind sibling `FlowLayoutPanel` rows.
3. Uses bounded screen placement from `CapriMappingPopupPlacement.Place` in `SettingsVisualTheme.cs`. Opens below when space permits, otherwise flips above and clamps to current monitor `WorkingArea`. Long action list scrolls.
4. Mouse click commits an option; keyboard arrows navigate, Enter commits, ESC cancels; losing focus dismisses popup. Selection changes still fire the same `SelectedIndexChanged` callback for draft capture and the protected release / scroll cursor-disabled rules. No G15 state, consent or OS input altered.

**New smoke checks: six** pure placement assertions in `apps/satou-desktop-smoke/Program.cs` (below, above, screen right clamp, cramped displays, negative-X second monitor, invalid work area). Since placement helper is in already-linked `SettingsVisualTheme.cs`, no new csproj link needed.

**Safeguards unchanged:** mapping draft remains inactive in runtime; no new camera, Mic, keyboard, scroll, click, shell/cloud action or tool permission; manual G15 typed consent and F12/STOP preserved. Existing gesture tunings and two JSON stores are unchanged, as are local owner files.

## Owner Windows regression and visual QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-2-mapping-dropdown-popover-fix

python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

**Targets for G19.2.2 (NOT yet observed):** curated offline **729/729 PASS**, desktop smoke **726 checks / 0 failures** (+6), desktop build SUCCESS (prior CS0649 warning may remain).

**Manual UI checks (all with gesture camera OFF):**

1. Close prior Capri Settings instance; relaunch after successful build. Open Settings → CAPRI AVATAR → **Gesture Mapping**.
2. Click **Aksi untuk pose** around the middle of the Settings window. All entries must overlay the rows below it, not appear under the Settings window, and list must be scrollable to Mic / Keyboard 1–5.
3. Scroll the page down near the bottom; click **Pilih pose** or **Aksi untuk pose** again. Popup should open **above** if needed rather than behind/outside the monitor. Verify use on a second monitor and Windows display scaling when available.
4. Test mouse selection, keyboard arrows → Enter, Escape cancel and click outside to dismiss. A selection should update the same draft field; close/reopen Settings after Save to confirm persisted action/pose.
5. Check protected `open_palm` / `neutral_none` still only release, scroll selection still disables move cursor, draft action selection does **not** click, scroll, type, activate Mic or start camera.
6. Verify other Settings dropdowns (speed, smoothing, models, etc.) remain unchanged. G15 legacy mapping toggles, 10–200% deadzones, F12/STOP and Capri Chat/Mic should remain normal.

**Acceptance:** only owner screenshot/live Windows UI can demonstrate dropdown z-order repair; offline geometry and smoke tests don't validate real native popup stacking.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [G19.2.1 QA](C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md).
