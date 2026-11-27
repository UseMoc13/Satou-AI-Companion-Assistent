# C16-G20.1 — Shared Consent Popup / Direct Slash Start Hotfix

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g20-1-shared-consent-popup-slash-start-fix`  
**Parent:** `feature/c16-g20-local-consent-slash-dropdown-stability`  
**State:** Code committed, **Windows G20.1 QA pending**. No claim that the native popup, cursor or mic was tested here.

## Owner G20 Windows evidence (actual, 20261127-090458)

- Branch G20 checked out; py_compile SUCCESS.
- G20 focused Python consent **8/8 PASS**.
- G15 focused Python backward-compatibility **24/24 PASS**.
- G9 curated offline **822/822 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`.
- Main desktop `dotnet build` **SUCCESS** with the existing `CS0649 SettingsForm.receiveFacts` warning.
- Desktop smoke **FAILED**, first failure: `G20 local dialog summarizes chosen mapping, timer and real mouse risk`, Program.cs around 4737. Source shows exact cause: smoke expected case-sensitive `Mouse Windows` while popup summary displayed `mouse Windows`. Therefore **778/0 was NOT reached**.
- `.\Start-Capri-Full.cmd` reached Voice F9-ready, but this does NOT prove gesture modal, native F12, camera input or UI behavior passed.
- Owner clarifies: **Settings dropdown is fine**. The problem is Start Gesture confirmation popup not visible, and **Chat `/` START must open the SAME popup directly**, instead of the Settings page. Do NOT rework stable dropdowns.

## Hotfix implementation

1. **Fix exact desktop smoke blocker:** `CapriGestureConsentPolicy.SessionSummary` now visibly writes `AKSI · Mouse Windows ...`, matching the supported C# string assertion. It still summarizes profile, session time, preview hidden/shown and F12 risk. Main dialog uses explicit short-lived `TopMost` and `Shown` Activate/BringToFront to avoid being obscured by Capri's independent topmost avatar / owned Settings HWND. This is an implementation mitigation, not proof the original no-popup symptom has been reproduced.
2. **Single shared consent path:** `CapriGestureStartFlow.PromptAndStart` in `CapriGestureConsentDialog.cs` owns the exact same modal from BOTH local UI buttons; `TryApprovedStart` is a pure/testable fail-closed gate. It saves/starts only after modal returned OK and exact typed `Mulai Gesture`. Cancel/Esc, wrong capitalization/extra spaces, invalid tuning and failed Save never launch; typed approval is never cached, pre-filled, or stored in preferences.
3. **Settings START:** `SettingsForm.BuildCapriGesture` invokes `CapriGestureStartFlow.PromptAndStart(this, Snapshot(), root, theme, saveGesture, startGesture)`. Existing unsaved tuning editor controls are respected only after Save succeeds following explicit consent. Status and feedback preserved. **Settings remains available** as the detailed tuning/status/STOP page, but clicking START must show the modal, not directly invoke Python.
4. **Capri Chat slash START:** The existing *Capri-only, local trusted UI callback* from `ChatPanel.OpenToolMenu` now displays **`Start Gesture`**, instead of `Gesture Control`. It invokes `AvatarForm.OpenCapriGestureControlFromPalette` (method kept for delegate compatibility), which directly opens that same modal on top of ChatPanel, **without opening Settings**. It uses `CapriGesturePreferences.Load(root)` saved tuning, and invokes the existing `gestureProcess.Start` ONLY on valid per-session typed confirmation; it does **not** rewrite preferences. If gesture is already running it shows a harmless status hint instead of relaunching. Slash callback remains local UI only, never part of Python tools, LLM tool catalog or Cloud companion context.
5. **No dropdown changes:** Existing G20 deferred WinForms mapping popover and normal ComboBoxes are untouched. No changes to G19.6 freshest-frame reader, G19.5 middle-click, G19.5.1 cursor smoothing, existing F12/Stop, mapping permissions, voice/mic, or Capri Night City assets.
6. **QA contracts:** Additional 6 C# smoke checks verify shared flow cancellation, wrong phrase, one Save+Start after approval, slash Start without Save, denied Save, invalid tuning. Desktop smoke **new target 784/0** (771 accepted at G19.6 + G20 7 + G20.1 6), **not yet Windows verified**. Python unchanged: G20 focused **8/8**, G15 focused **24/24**, curated **822/822** inherited as owner-verified G20 parent; rerun on this branch.

## Owner Windows instructions (camera must stay OFF for automated checks)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g20-1-shared-consent-popup-slash-start-fix

python -m py_compile satou/control/gesture_runtime_g14.py satou/control/gesture_tuning_g15.py
python -m unittest discover -s tests -p "test_c16_g20_versioned_gesture_consent.py" -v
python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, not observed on G20.1 Windows:** Python 8/8, 24/24 and 822/822; .NET build success (old CS0649 permitted); C# smoke **784 checks, failures=0**. Repair any failure before testing native Start.

## Native acceptance after all offline checks

1. Launch `.\Start-Capri-Full.cmd` with camera OFF. In Capri Settings → Gesture Control, click **START GESTURE**: a visible topmost Night City modal MUST appear *before* any camera access. No nested Settings navigation.
2. Try BATAL/Esc, old phrase, lowercase and trailing whitespace. Must not start or save on Cancel/invalid phrase. Reopen and verify the field is blank.
3. Open Capri Chat's local `/` menu. Select **Start Gesture**: directly show the SAME Night City modal, without navigating to Settings. On Cancel remain at Chat, camera remains OFF. Changes previously saved in Settings are used; unsaved edits are not silently loaded.
4. For **one explicit, human-approved session** on disposable empty desktop, type exactly `Mulai Gesture`, click MULAI, verify camera/gesture startup and Stop/F12/release. Restarting through Chat while active must NOT spawn second session. Preview OFF remains camera-active ONLY after approval.
5. Confirm Settings Gesture Mapping dropdowns stay working, Capri Chat/All Chat and F9 mic remain unaffected, and no native modal is hidden behind avatar/dock. If popup still does not appear, capture a sanitized lifecycle reason or screenshot, not camera frames or personal data.

## Next milestone

**G21** restricted mapped mouse/scroll dispatcher, **after** this direct popup + 784/0 desktop smoke + native Stop/F12 acceptance. Do not expand input actions when consent entrypoint remains unverified.

**Protect:** owner's untracked files (`.env.backup`, benchmarks, local JSON/test manifests), all previous Capri versions and voice/chat. No `git reset --hard`, `git clean`, force push, blanket git add, background camera startup, or automation of typed consent.
