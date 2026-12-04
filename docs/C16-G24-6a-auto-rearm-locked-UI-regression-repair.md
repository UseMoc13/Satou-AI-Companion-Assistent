# C16-G24.6a — Explain locked Auto Rearm + repair two false-failing synthetic tests

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix`
**Base:** `feature/c16-g24-6-optin-same-pose-auto-rearm`
**Status:** Source, tests, desktop smoke and documentation committed; **new owner Windows acceptance pending**. No merge to main.

## Evidence and root cause (owner screenshot + G24.6 Windows log)

Owner displayed **Capri → Gesture Mapping** with **Hold ON**, **Trigger OFF**, but **Move cursor checked** (`Izinkan cursor saat pose`). Auto Rearm toggle, delay and repeat count were greyed out. The user described the selected action as **Tahan klik kiri**.

The behavior is deliberate G24.6 input safety, **not a broken toggle nor a rate-limit problem**: prior Settings eligibility requires `enabled && !cursor.Checked`, and both Python snapshot parser and C# persist/validation refuse Auto Rearm for mouse Hold with `MoveCursor=true`. Mouse Hold + pointer motion is drag-like; allowing automatic retriggers here could generate repeated unrequested drags. Do **not** bypass this by forcing a checkbox enabled while leaving `MoveCursor ON`.

To enable safe same-pose Auto Rearm, select:
- **Tahan klik kiri** or **Tahan klik kanan**
- **Enabled ON / Trigger OFF / Hold ON / Move cursor OFF**
- then choose **Auto Rearm ON**, 300–5000ms delay, and 1–5 additional repeats.

When Move cursor is ON because the user actually wants a drag, leave Auto Rearm OFF. There is no auto-drag capability in G24.6. The UI **must clearly explain** the lock and must not silently convert drag-like holds into repeated presses.

Owner's `Pasted text(20261128-084155).txt` on G24.6 Windows:
- Existing preceding G23.3–G24.5c focused suites all PASS, including keyboard **36/36**, preview **43/43**, theme **49/49**, hover **29/29**, state feedback **37/37**, hold prepress **22/22**.
- New `test_c16_g246_same_pose_auto_rearm.py` **24 run, 2 FAIL**: `test_off_mode_always_requires_normal_rearm_for_click` expected `mapped_requires_new_neutral` but saw **`tracking_gap`**; `test_while_button_held_no_rearm_even_after_delay` expected **holding** but saw **paused**.
- Script stops on this first failed suite; full G9 **1526**, native desktop build and smoke **977** were **NOT reached** by that acceptance run.
- Separately `Start-Capri-Full.cmd` started successfully with historical CS0649 warning, but **startup alone is not G24.6 full acceptance**.

### Why those two tests were wrong (real safety code correctly fired)

Real gate's `MAX_FRAME_GAP_MS = 700` means an observation interval larger than 700ms forces synthetic button release, clears pose authorization, and returns `tracking_gap`. The failed test used simulated timestamps **225→1200 (975ms)** in the OFF test; the hold test included **1250→2000 (750ms)** and **2000→3100 (1100ms)**. The real safety mechanism was **correct to refuse those sequences**. It is not safe to increase the 700ms threshold merely to make the synthetic tests pass.

## G24.6a implementation

1. In `CapriGesturePoseMapping`, centralize the existing exact Auto Rearm eligibility into static `CanAutoRearm(action,enabled,moveCursor,trigger,hold)`. Both C# persistence validation and Settings now reuse that same predicate. Python's independent strict fixed allowlist and owner-gate input logic remain unchanged.
2. In Settings > Gesture Mapping, show a visible, contextual reason immediately below Auto Rearm:
   - `TERKUNCI: Move cursor masih ON...`, with instructions to uncheck the earlier **Izinkan cursor saat pose** box and explanation about unintended auto-drag;
   - other safe reasons for disabled pose or Trigger/Hold modes;
   - `TERSEDIA` when Hold-only/Click-only is valid;
   - when ON, explain **Max Hold duration + Auto Rearm delay + Hold Start**, so an owner with `Max Hold=15000ms` understands why re-trigger isn't immediate.
   The Move Cursor row itself explains the constraint. Existing colors/theme/layout/permission remain.
3. Correct two synthetic tests to provide continuous valid camera frame intervals **<=700ms**, preserving their original assertions for OFF mode and already-held no-repeat.
4. Add **3 new tests**: left Hold with Move cursor ON is refused but OFF is allowed; a real >700ms tracking gap during active Hold immediately releases the mouse button; and a real >700ms gap during Auto Rearm countdown cancels the repeat. No assertions removed; 27 focused tests total.
5. Add **1 desktop smoke assertion** for Left Hold/Move Cursor ON vs OFF using the exact predicate. Smoke new target 978 (previous 977).
6. Update QA bundle totals: **1529** curated offline tests (previous 1526 +3). Neither gesture rate nor click/drag/hold safety cap is modified.

## Windows retest (PENDING)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix

python -m unittest discover -s tests -p "test_c16_g246_same_pose_auto_rearm.py" -v
powershell -ExecutionPolicy Bypass -File .\scripts\g24_6a_windows_acceptance.ps1
```

If the branch already exists locally, use `git switch feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix` followed by `git pull --ff-only`. Do not clean/reset or delete any untracked local logs/assets/.env backups.

**Expected, not observed PASS:** focused G24.6 Auto Rearm **27/27**, feedback **37/37**, G24.5c Hold stability **22/22**, curated G9 **1529/1529**, desktop build **SUCCESS** (historical CS0649 may remain), desktop smoke **978/978**.

### Native visual acceptance

1. Start Capri fresh. Go to Gesture Mapping and choose **Tahan klik kiri**, **Trigger OFF**, **Hold ON**, **Move cursor ON**, Enabled ON. Auto Rearm must remain disabled, and explicit orange lock message must explain **Move cursor ON / possible auto-drag**. Delay/repeats must remain disabled.
2. Uncheck Move cursor. Auto Rearm must become editable immediately. Enable it, choose delay 800ms and repeats 2, Save, STOP old gesture, and approve next START. In a harmless app with an empty document, simulate one Hold until Max Hold releases, then observe new repeat only if uninterrupted same pose, after both Auto Rearm delay + HoldStart. If Max Hold remains 15000ms, first release occurs only after that long safety cap; for this manual test, owner may choose temporary Max Hold 1000ms.
3. Toggle Move cursor back ON: Auto Rearm should be switched OFF, and UI explain why. Don't save an invalid repeat+move combination.
4. Verify F12/STOP, Open Palm, no hand, changed gesture, mouse takeover and 700ms frame tracking gap all preserve immediate release, cancel scheduled repeats and require normal rearm.
5. Confirm no involuntary auto-drag, no unrequested extra LEFT/RIGHT DOWN, and keyboard/mic/preview behavior is unchanged.

If the owner specifically wants **auto-repeat while moving cursor**, that is a distinct auto-drag permission/UX milestone and is intentionally NOT implemented by this fix. G25 Final QA/Stable Checkpoint remains after owner's Windows and physical acceptance.
