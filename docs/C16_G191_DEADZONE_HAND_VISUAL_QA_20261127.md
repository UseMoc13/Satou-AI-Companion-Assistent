# C16-G19.1 — Adjustable thumb deadzone + Night City hand visualization

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-1-deadzone-hand-visual`  
**Parent checkpoint:** `feature/c16-g17-8-1-qa-stability-checkpoint`  
**Scope:** First **G19 UI/config foundation** for custom gestures, not G18 pose recognition or full gesture-action mappings. **Code and tests committed, Windows G19.1 QA pending.**

## Owner actual G19.1 Windows results (2026-11-27) and successor fix

The owner checked out `feature/c16-g19-1-deadzone-hand-visual` and ran:
- Focused `test_c16_g191_deadzone_visual_contract.py`: **10/10 PASS**.
- Curated `gesture_qa_bundle_g9 --offline`: **702/702 PASS**, camera OFF, cursor moves 0, cloud OFF.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **FAILED TO COMPILE**, WFO1000 `CapriGestureDeadzonePreview.cs(60,18)` property `DeadzonePercent`. No 697/697 smoke acceptance.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **FAILED** same WFO1000; existing CS0649 warning is unrelated.
- No live visual Settings test or camera gesture test performed in this run. User's unrelated local untracked files/backups remain intact.

**G19.1.1 corrective branch:** `feature/c16-g19-1-1-winforms-serialization-fix`. Add `[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]` to `DeadzonePercent` and a headless assertion preventing this attribute from being removed. This change does **not** adjust deadzone geometry, saved settings, camera or G17.8 startup. **Expected** Windows smoke target becomes **698** (previous 697 + 1); .NET build success and visual acceptance **PENDING**, not yet observed. Follow [G19.1.1 WFO1000 QA](C16_G1911_WFO1000_WINFORMS_FIX_QA_20261127.md) and [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

## Owner Windows baseline (newly accepted evidence)

The owner checked out `feature/c16-g17-8-1-qa-stability-checkpoint` and ran:
- `test_c16_g178_prelock_native_import.py` **10/10 PASS**.
- Curated `gesture_qa_bundle_g9 --offline` **692/692 PASS; camera OFF; cursor_moves=0; cloud OFF**.
- Earlier G17.8 native gesture startup **owner-reported working**, but full cursor/scroll/Stop acceptance remains unmeasured.
- Previous G17.8 desktop smoke **691 checks/0 failures PASS** and .NET build success with existing CS0649. No newly run G19.1 WinForms test yet.

The owner explicitly requested **defer scroll/click/drag physical testing until pose→action mappings can be customized**. This is a *test scheduling choice*, not waiver of eventual fail-safe acceptance: F12/Stop/input release must still be tested before any G21 action release.

## Real source findings

- `CapriGesturePreferences.cs` already saved `ThumbDeadzonePercent = 100` with range **80–120** in local JSON. Existing G15 `ProcessStartInfo.ArgumentList` forwarded that number to `gesture_tuning_g15.py`, whose 10-argument consent-guarded grammar separately validated 80–120.
- `gesture_palm_deadzone_g141.py` uses **palm-depth [0.18,0.87]** and **half-width 0.59 × percent/100** relative to the wrist→middle MCP palm span; `thumb_inside_palm` suppresses a falsely extended thumb if its tip is inside that area. `palm_preview_polygon` projects the same shape onto the *existing* local camera OpenCV view when camera is explicitly active.
- Settings' **Deadzone jempol (%)** was a plain spinner with no hand drawing. It was already adjustable but not visually intuitive.
- **Separate concept:** the cursor motion/deadband logic (`PALM_MOTION_DEADZONE`) is *not* the thumb-in-palm deadzone. G19.1 does not silently alter cursor movement, jitter, or wheel thresholds.

## G19.1 implementation

1. Extend **only thumb-on-palm deadzone** settings from 80–120% to a bounded **60–140%** range. **Default 100% unchanged**. Existing JSON profiles (including 80,85,100,120) remain valid without migration. Cross-language validation is aligned: C# local preferences, G15 Python tuning, Python classification/preview. The current G15 CLI argument count, typed manual consent, Stop/F12, cursor/scroll rules and live startup import ordering remain unchanged.
2. Add `apps/satou-desktop/CapriGestureDeadzonePreview.cs`: a **locally drawn, static stylized hand** using Night City dark/purple/magenta with a translucent cyan palm region. Rendered geometry uses matching **0.18, 0.87, 0.59** ratios and is invariant to hand rotation in its pure polygon method. Its only input is the numeric percent; it does not load camera frames, collect landmarks, query the screen or call the model.
3. Place the visualizer directly beneath **Deadzone jempol (%)** in **Settings → CAPRI AVATAR → Gesture Control**. Numeric changes immediately redraw the cyan zone and percent/relative span width. The visual itself is **unsaved until Simpan preferensi** and only takes effect in the **next explicitly consented G15 gesture session**. Camera remains OFF in Settings; changes never grant Windows input. Existing local camera preview will draw the newly configured polygon during a later real session, using the unchanged G14 preview flow.
4. Preserve G16 Night City Chat/All Chat/Mic buttons, dock theme, legacy G15 consent, F12 and input lock; no gesture action mappings, pose catalog, hidden preview, keyboard injection or slash tool control added by this change.

### Validation targets (NOT YET Windows observed)

- New `tests/test_c16_g191_deadzone_visual_contract.py`: **10** fake-only tests for default, 60–140 G15 grammar, invalid values, area-width proportionality, constant palm depth, rotation, actual thumb classification boundary, OpenCV polygon lines without camera.
- Curated gesture bundle increases **692 → 702**; target **702/702 PASS**, camera OFF / no pointer movement / cloud OFF.
- C# smoke links `CapriGestureDeadzonePreview.cs` and adds **6** pure geometry/preferences checks; target **691 → 697 checks/0 failures**.
- .NET desktop build must still succeed (old CS0649 may remain), Night City Settings should visibly show the static hand and the cyan deadzone widening/narrowing as the spinner changes.
- Native physical scroll/click/drag still **DEFERRED** until owner-editable mapping exists. Do not claim G19 full completion or camera preview UI finished.

## Safe Windows test

Close old Capri/gesture session first; keep untracked owner files/backups untouched.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-deadzone-hand-visual

python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

If all pass, run `.\\Start-Capri-Full.cmd`, wait until Voice F9-ready, then **ONLY** open Settings → CAPRI AVATAR → Gesture Control. Do **NOT** type G15 consent or press START GESTURE for this visual check. Confirm:
- Hand schematic drawn inside the Night City pane without a camera.
- Choose **60**, **100**, **140** in the numeric editor: cyan polygon visibly **narrow → medium → wide**, wrist-to-knuckle depth stays fixed.
- Hit **Simpan preferensi** at a selected value, reopen Settings and confirm persistence. Restore **100** to get the previous default.
- Confirm standard Voice/Mic/Chat/All Chat remain available, and Camera is still OFF unless separately consented.
- Report any UI clipping, scaling/DPI, invalid bounds, wrong colour or saving issue. The diagram is intentionally **not live camera tracking**.

**Do not** re-run a physical input/scroll test just to validate this camera-free diagram.

## Resume / sequencing decision

**Checkpoint:** G17.8.1 Python 10/10 and 692/692 real Windows PASS; G19.1 UI/config implementation committed, Windows 10/702/697/build and visual QA PENDING.

Next implement **G18 pose registry/recognition** (ring_only/shaka/OK/horns/ILY, protect neutral/open palm) followed by **G19 custom mapping editor and versioned profile schema**, then G20 permissions/preview controls and G21 actions. Only **after** mapping/actions exist will physical cursor/scroll/click/drag acceptance be scheduled, with mandatory F12/Stop/release gate before declaring safe release.

See [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md), [roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md), and [PROJECT_STATUS](PROJECT_STATUS.md).
