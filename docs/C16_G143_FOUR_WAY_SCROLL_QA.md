# C16 G14.3 — Fist Four-Way Scroll + Faster Smoothing + Smaller Thumb Palm Zone

**Date:** 2026-11-26  
**Parent:** `feature/c16-g14-2-open-palm-pause-smooth-hold`  
**Branch:** `feature/c16-g14-3-four-way-scroll-low-latency`  
**Status:** code committed for Windows operator acceptance. **575/575 is an offline test target, NOT a measured PASS yet.**

## Evidence from operator's G14.2 trial

On G14.2, `test_c16_g142_open_palm_smooth_holds.py` ran **28/28 PASS**. The curated G9 runner stopped at `test_c16_g14_three_gesture_desktop.py` with **37 observed, 1 failing**: `test_fist_holds_drag_then_releases_on_neutral`. The known regression occurred in the older legacy drag test after movement smoothing changed; G14.3 *replaces fist drag entirely with scrolling* and updates the old regression expectations accordingly.

Three approved real camera sessions reported:
- 3551 frames, 705 moves, 12 left holds, 0 right holds, 2 drags, `manual_pointer_takeover`.
- 1932 frames, 381 moves, 5 left holds, 1 right hold, 0 drags, `manual_pointer_takeover`.
- 405 frames, 98 moves, 0 holds/drag, `manual_pointer_takeover`.

These are local action counters, not proof that the cursor is smoothly controlled. Continued `manual_pointer_takeover` is a follow-up audit: **the guard has not been disabled or widened**.

The provided screenshot showed the live hand skeleton and a blue rectangular palm thumb-exclusion zone close to the base of the thumb. G14.3 makes this region slightly smaller while retaining central thumb fold detection.

## Exact control map for G14.3

| One visible hand pattern | Cursor movement | Windows input |
| --- | --- | --- |
| ✊ All five fingers folded | **Frozen** | **4-way scroll** by moving fist relative to the location at which it became stable |
| Fist moves upward / downward | Frozen | Vertical wheel UP / DOWN |
| Fist moves left / right | Frozen | Horizontal wheel LEFT / RIGHT (only when app supports horizontal wheel) |
| 👍+👆 Thumb+index only | Can move | LEFTDOWN sustained after dwell; LEFTUP on change/loss/stop/15s cap |
| ✌️ Index+middle only | Can move | RIGHTDOWN sustained after dwell; RIGHTUP on change/loss/stop/15s cap |
| 🖐️ Five fingers fully extended | **Frozen** | Releases any held mouse button; neutral arm available after 170ms |
| 👆 Index only, other single-hand poses | Move-only | Never press a button; stable certain nonaction pose can rearm after 170ms |
| No hand, two hands, invalid landmarks | Frozen | No input; release any held button |
| Single hand with uncertain finger pattern | Move-only | Never arm a destructive action |

All three exclusive action poses require a short stable dwell; a direct action-to-action switch requires a new visible neutral pose before it can emit input. No key presses, screen reads, file access, autonomous desktop control, background camera startup, cloud traffic, video saving or voice-triggered OS actions.

### Four-way fist scroll behavior

- ✊ does **not** call `cursor.move`, `press_left`, `press_right`, or drag. It does not move desktop icons/files.
- Stable fist dwell: **160ms**, with immediate calibration anchor at palm landmark 9. This anchor is captured on the first authorized fist frame, so scrolling can begin immediately after the 160ms dwell when the hand has already moved. It is reset whenever fist pose exits or tracking is lost. Re-enter fist from a visible stable neutral pose.
- A relative displacement `>=0.032` normalized hand coordinates triggers scrolling. Movement `<=0.015` around the center is a quiet zone. In between, no new ticks are emitted until the displacement clearly exceeds the trigger.
- Dominant movement axis must exceed the other by **1.2x** to prevent diagonal gesture confusion.
- At most one **120-unit Windows wheel tick per 105ms**, at most **100 scroll ticks per session** and a maximum **15s uninterrupted fist gesture**, after which the pose disarms until neutral. Keeping fist offset beyond the trigger can scroll repeatedly at the bounded rate, while returning to anchor stops.
- Horizontal scrolling uses native `MOUSEEVENTF_HWHEEL (0x1000)`, negative LEFT and positive RIGHT; vertical uses `MOUSEEVENTF_WHEEL (0x0800)`, positive UP and negative DOWN. Some apps do not support horizontal wheel; there is **no simulated Shift+wheel** or keyboard fallback.

### Pointer and thumb classifier improvements

- Pointer normalized motion deadzones: `DEADZONE: 0.004 -> 0.0025`, `PALM_MOTION_DEADZONE: 0.007 -> 0.0045`. Smaller deadzones enable lower-displacement movements without long pauses. Tiny oscillations should still be attenuated.
- Adaptive smoothing `alpha: 0.28-0.78` previously in G14.1, then `0.28-0.78` G14.2; now **0.39-0.87**, scaled more aggressively when the user moves their hand. The filter still clamps per-frame pointer travel at the unchanged Balanced 54 and Fast 96 px/axis thresholds. Real smoothness is limited by webcam inference FPS and Windows cursor environment.
- Gesture response reduced: neutral arming `280 -> 170ms`, pose stable `180 -> 100ms`, hold click dwell `700 -> 490ms`, hover stillness `460 -> 250ms`. Action guards remain; shorter dwell may increase false positives with noisy camera, so operator must validate.
- Thumb folded-into-palm 2D zone: min depth `0.16 -> 0.18`, max depth `0.90 -> 0.87`, half width `0.64 -> 0.59`. The blue boundary and `THUMB DEADZONE: INSIDE/OUTSIDE` overlay remain visible. Folded thumb at palm center should count `0`; camera occlusion can still be ambiguous. There is no new MediaPipe model or pip dependency.
- G11/G13 and G14.1/G14.2 branch code paths are not overwritten.

## Windows QA sequence

Use a fresh Git working tree, preserve all untracked local data, model binaries and venv. Never run `git clean`, `git reset --hard`, `git add -A` or force push.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-3-four-way-scroll-low-latency

# Offline only; none of these commands opens webcam / injects native input.
python -m unittest discover -s tests -p "test_c16_g143_four_way_scroll.py" -v
python -m unittest discover -s tests -p "test_c16_g14_three_gesture_desktop.py" -v
python -m unittest discover -s tests -p "test_c16_g141_palm_deadzone_cursor_only.py" -v
python -m unittest discover -s tests -p "test_c16_g142_open_palm_smooth_holds.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Targets, unverified on user's machine:** G14.3 **36/36**, adapted G14 **37/37**, G14.1 **19/19**, G14.2 **28/28**, curated total **575/575 across 31 suites**. These are mock landmark/cursor/Win32 packet tests and preserve no camera/cloud/file output. If any case fails, capture its exact method/traceback and **do not run physical G14.3 yet**.

### Live controlled acceptance, only after offline QA passes

Only test on a safe app such as a blank Notepad or disposable plain browser test page with a vertical and horizontal scrollbar (vertical AND horizontal scroll support needed for all directions). Avoid Explorer with important files, Settings, payment interfaces, installers, launchers or anything with destructive mouse targets. Disable other pointer controllers and have physical mouse and F12 immediately available.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

G14.3 can issue **real Windows scrolling and held LEFT/RIGHT mouse input**. It requires NEW exact typed one-session consent:

```text
IZINKAN KONTROL GESTUR DESKTOP G14.3
```

1. Open palm for >170ms: cursor frozen, buttons released, action re-armed.
2. Index-only, move slowly then quickly: compare smaller steps, responsiveness and reach across screen. The entire virtual desktop remains accessible without old +/-450px origin clamp.
3. Open palm, form fist ✊, pause around 0.2s, then move the whole fist visibly upwards/downwards. Cursor stays fixed but the test document scrolls. Return fist to its starting camera position to stop. Test left/right on an application/window that **supports horizontal scrolling**.
4. Fist must not drag text or icons, press the left mouse button, or move the cursor. No input for ambiguous diagonal movement, no unexpected runaway repeated scroll on an idle fist. F12 always stops.
5. Thumb+index hold LEFT; peace hold RIGHT; hold behavior from G14.2 remains; release via open palm. Test in a harmless blank text area.
6. Press F12 during each kind of action (including right hold) and confirm cleanup. Test physical pointer takeover separately; any unexpected `manual_pointer_takeover` still requires diagnosis, not removing the guard.

## Limitations and future Capri UI

Horizontal wheel is **application-dependent**, not a promise that every app supports it. Camera FPS may still produce stutter; G14.3 improves landmark-to-cursor filtering but does not make Windows input continuous between camera frames. No settings UI inside Capri yet. Proposed future local-only settings: speed, alpha/smoothing, thumb deadzone, click dwell, scroll speed/direction, action enable toggles, and F12 emergency stop display.

**Rollback:** `feature/c16-g14-2-open-palm-pause-smooth-hold` retains the G14.2 owner tested implementation. In G14.3 the earlier failing `test_fist_holds_drag_then_releases_on_neutral` semantics have been replaced by a fist scroll test.
