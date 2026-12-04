# C16-G19.1.2 — Independent vertical thumb-on-palm deadzone

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-1-2-vertical-deadzone`  
**Parent:** `feature/c16-g19-1-1-winforms-serialization-fix`  
**Status:** CODE + QA CONTRACT COMMITTED; WINDOWS / REAL-DEVICE ACCEPTANCE PENDING.

## Owner baseline, accurately scoped

On parent G19.1.1 the owner actually observed **698/698 desktop smoke PASS, failures=0** and **desktop .NET build SUCCESS** with only the earlier `SettingsForm.receiveFacts` warning CS0649. `.\Start-Capri-Full.cmd` reached voice ready; camera remained OFF. Owner also reports custom deadzone works. This does not prove a concurrent live-camera gesture session or the new vertical control. The separately documented parent G19.1 Python 10/10 and curated 702/702 had PASS before the WFO1000 fix.

## Intent and exact implementation

- This is **thumb-within-palm landmark recognition deadzone**, NOT pointer-motion jitter deadzone. Existing horizontal `ThumbDeadzonePercent` range **60–140%**, default **100%** remains unchanged.
- Add independent `ThumbDeadzoneHeightPercent` **60–140%**, default **100%**. Height rescales the old palm-axis interval [0.18,0.87] around center 0.525:  
  `min=.525-.345*height/100`, `max=.525+.345*height/100`. Width still uses `0.59*width/100` on both sides. At **100/100**, recognition and polygon match old geometry exactly; rotation/mirror invariance is preserved.
- In **Settings → CAPRI AVATAR → Gesture Control**, expose **Deadzone jempol · horizontal (%)** and **Deadzone jempol · vertikal (%)**, independently adjustable. Both immediately resize the local static cyan polygon and display width/height values; no device access occurs by opening Settings.
- Save a version-compatible local JSON preference with the new height value. **Old JSON profiles missing height** are migrated to 100, retaining horizontal value and all other saved options. The setting applies to the *next* explicitly approved G15 session only.
- C# process appends height as the 11th positional CLI argument; Python accepts this exact new 11-token grammar and the existing **legacy 10-token grammar with height=100**. Any other length or malformed/unsafe numeric value is rejected before camera.
- The same height/width parameters are used by Python thumb classification, camera-only local polygon overlay, and the WinForms schematic. Both custom-Control runtime properties explicitly use `DesignerSerializationVisibility.Hidden` to avoid repeating WFO1000.
- Existing G17.8 consent-first cv2/MediaPipe preloading, exact phrase `IZINKAN KONTROL GESTUR DESKTOP G15`, manually typed approval, input lease, F12/Stop, all cursor/scroll/mouse safety caps, Chat/All Chat and single Capri VoiceEngine remain unchanged. No new pose mapping, preview lifecycle, keyboard injection or cloud processing.

## Regression validation on owner Windows (NOT YET EXECUTED)

Close any running Capri process and preserve all local untracked files; run:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-2-vertical-deadzone

python -m unittest discover -s tests -p "test_c16_g192_vertical_deadzone_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Targets (not observed):** new focused **11/11** Python; old G19.1 **10/10**; curated **713/713** (702+11) offline camera=OFF/cursor_moves=0/cloud=OFF; WinForms smoke **706 checks/0 failures** (698+8); desktop build PASS (old CS0649 may remain).

If these pass, launch `.\Start-Capri-Full.cmd` and inspect **only Settings**, **without typing gesture consent / starting camera**:

1. Start from width 100 / height 100. Change **height** 60 → 100 → 140: cyan region should shrink/grow *vertically* while width stays fixed.
2. Change **width** 60 → 100 → 140 at height 100: cyan region should shrink/grow *horizontally* while vertical extent stays fixed.
3. Save width=85 / height=125, close and reopen Settings, confirm both persisted; optionally restore 100/100. No camera or desktop control should start.
4. If visual fails, report exact property/screenshot/exception and stop before any real gesture activation. Full native scroll/click/drag tuning remains intentionally deferred by owner until pose/action remapping exists; F12/Stop/button release required before G21 release.

## Handoff and limitations

- **Committed source:** `CapriGesturePreferences.cs`, `CapriGestureProcess.cs`, `CapriGestureDeadzonePreview.cs`, `SettingsForm.cs`, `gesture_tuning_g15.py`, `gesture_palm_deadzone_g141.py`, `gesture_runtime_g14.py`.
- **Committed QA:** new `tests/test_c16_g192_vertical_deadzone_contract.py` (11 fake-only checks), updated curated bundle and `apps/satou-desktop-smoke/Program.cs` (+8 guards). No physical gesture/window open by tests.
- **Pending:** actual Windows Python QA, native smoke/build, visual height/width independence and persistence acceptance. Do not mark G19 full mapping complete.
- **Next after acceptance:** G18 extended pose registry/classifier → G19 full custom pose/action mapping editor (Night City) → G20 slash popup/manual typed `Mulai Gesture` and preview lifecycle → G21+ gated actions. Keep the unrelated Capri provider log `model=gemma3:4b` vs planned Groq model as a separate S16 audit.

[Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Global status](PROJECT_STATUS.md) · [Full G17–G25 roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
