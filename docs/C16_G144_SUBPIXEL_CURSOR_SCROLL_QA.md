# C16 G14.4 — Subpixel Cursor Smoothing, Stronger Four-Way Scroll, 150 ms Arming

**Date:** 2026-11-26  
**Branch:** `feature/c16-g14-4-subpixel-smooth-easier-scroll`  
**Parent/rollback:** `feature/c16-g14-3-four-way-scroll-low-latency`  
**Status:** implementation and regression fixtures committed. **592/592 curated offline cases and native Windows acceptance still PENDING**; do not misrepresent them as tested.

## Saved project evidence and owner feedback

The owner had previously tested G14.2 in Windows: targeted `test_c16_g142_open_palm_smooth_holds.py` **28/28 PASS**; G9 curated regression was **NOT PASS** because the old `test_fist_holds_drag_then_releases_on_neutral` failed (37 observed, one assertion failure). Three real G14.2 sessions logged 3551/1932/405 frames, 705/381/98 cursor moves, 12/5/0 LEFT holds, 0/1/0 RIGHT holds, 2/0/0 drags, all stopped by `manual_pointer_takeover`. These were local-action counts, not proof of smoothness.

G14.3 replaced fist drag with four-way wheel scrolling and changed the old drag tests to wheel behavior. The owner then stated **"sudah benar"** (behavior accepted in general), but identified three refinements: slow cursor motion still appears jerky, fist scrolling is hard to initiate and scrolls too little, and the **170 ms neutral-pose arming threshold should become 150 ms**. No G14.3 Windows unit-test transcript or measured scroll rate was provided in the current request, so G14.3's **575/575 remains a target**, not a claimed historical result.

The G14.3 screenshot and palm exclusion geometry remain relevant. **G14.4 does not change the thumb classifier or its visible deadzone**; user feedback in this iteration concerns pointer motion, scrolling, and pose response timing.

## G14.4 behavior — unchanged gesture mapping

| Hand | Cursor | Windows event |
| --- | --- | --- |
| ✊ Five folded fingers | Frozen | Scroll UP/DOWN/LEFT/RIGHT according to fist displacement from its entry anchor |
| Thumb + index only | Moves | Sustain LEFTDOWN after deliberate dwell; release on pose loss/change/F12 or 15 s cap |
| ✌️ Index + middle only | Moves | Sustain RIGHTDOWN under the same safeguards |
| 🖐️ All five extended | Frozen | No scroll or click; releases held button, may rearm after **150 ms** |
| 👆 Index only and other visible one-hand patterns | Moves cursor only | No buttons; confidently classified neutral movement may rearm after **150 ms** |
| No hand or multiple hands | Frozen | No mouse action, held buttons released |
| Ambiguous single-hand pattern | Move-only | Never arms a click/scroll without a valid neutral pose |

No fist dragging or automatic double-clicking, keyboard injection, screenshots, video capture, file reading, cloud access, autostart or Capri UI integration. Current scroll relies on native Windows `MOUSEEVENTF_WHEEL`/`MOUSEEVENTF_HWHEEL`; horizontal scrolling depends on application support.

### Root cause: slow cursor movement looked stair-stepped

Old G14.3 `ThreeGestureGate._move` stopped all motion while the difference between the current smoothed landmark and the last accepted landmark remained below a hard normalized threshold (palm `0.0045`). Once crossed, the **entire accumulated delta** was converted into an integer screen step, creating a noticeable jump. Additional sub-1-pixel movements were discarded by screen-pixel rounding. High sensitivity alone would not solve both jitter and slow movement.

### G14.4 cursor algorithm

- Adaptive exponential smoothing is still applied **in normalized landmark coordinates** (alpha `0.35–0.83`).
- A **start-motion hysteresis** wakes deliberate movement once smoothed displacement reaches `0.00135` for palm-only movement or `0.0010` for action finger movement; tiny alternating jitter below those thresholds remains suppressed.
- On the wake frame, soften the initial displacement by `0.0008` instead of applying an abrupt full deadzone-sized jump.
- Once active, process every subsequent small movement rather than waiting to cross the deadzone again. A five-frame continuous `0.00009` quiet condition resets to the idle state. This makes slow deliberate movement much less stop-start.
- Store `virtual_position` as **floating-point screen pixels**, retaining fractional residuals across camera frames. Only the actual Win32 `cursor.move(x, y)` call is rounded to integer pixels. Idle/gesture transitions reset the filtered landmarks and fractional target to the last expected pointer location.
- Preserve existing full virtual desktop mapping (including monitors with negative coordinates) and strict per-frame maximum displacement: **Balanced 54 pixels per axis** / **Fast 96 pixels per axis**. Full-range movement remains; no old +/-450px origin cap.
- Manual pointer takeover remains **6 px positional tolerance** and is checked before and after injected movement. F12 and hardware mouse-button guards unchanged. This branch does **not** secretly weaken safety because some prior sessions ended in `manual_pointer_takeover`.

These changes are intended to reduce jerky motion. Real webcam inference FPS, occlusion, Windows mouse drivers and low frame rates still limit perceived smoothness. No artificial timers, untrusted background threads, camera frame logging or sub-frame blind cursor injection were added.

### Easier, stronger, bounded fist scroll

| Control | G14.3 | G14.4 |
| --- | ---: | ---: |
| Minimum fist offset to scroll, normalized | 0.032 | **0.017** |
| Return-to-center quiet zone, normalized | 0.015 | **0.006** |
| Minimum gap between scroll commands | 105 ms | **100 ms** |
| One native wheel command | 120 units | **240 units** |
| Neutral pose arming | 170 ms | **150 ms** |
| Fist scroll pose dwell | 160 ms | 135 ms |
| Maximum scroll commands per session | 100 | **100 (unchanged)** |
| Maximum continuous fist scroll | 15 seconds | **15 seconds (unchanged)** |

A steady fist away from its origin intentionally causes repeated scroll at the bounded rate. Return the fist to its original hand position to pause. A diagonal motion too close to 45 degrees is rejected, reducing accidental unintended-axis events. Increasing to 240 wheel units can scroll roughly twice as far where an application honors Windows wheel units; precise scroll distance is application/mouse-settings dependent. There is **no Shift+wheel keyboard emulation**.

The G14.3 palm-thumb exclusion dimensions, privacy guard, model asset and local-only posture recognition have not been altered.

## Offline QA: exact reproducible commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-4-subpixel-smooth-easier-scroll

# Synthetic input only: no real camera, mouse, network or cloud.
python -m unittest discover -s tests -p "test_c16_g144_subpixel_scroll.py" -v
python -m unittest discover -s tests -p "test_c16_g143_four_way_scroll.py" -v
python -m unittest discover -s tests -p "test_c16_g142_open_palm_smooth_holds.py" -v
python -m unittest discover -s tests -p "test_c16_g141_palm_deadzone_cursor_only.py" -v
python -m unittest discover -s tests -p "test_c16_g14_three_gesture_desktop.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Targets, not Windows-confirmed:** G14.4 focused **17/17**; G14.3 **36/36**; G14.2 **28/28**; G14.1 **19/19**; G14 base **37/37**; aggregate **592/592 in 32 curated suites**.

The G14.4 cases exercise: exact 150ms arming, 1-pixel-scale slow movement over multiple frames, fractional residual retention, alternating-jitter rejection, pointer takeover/F12, bounded 54px/frame jumps, open-palm reset, scroll activation at smaller fist offsets, four axes/return quiet zone, Win32 240-unit wheel packet regression and old approval rejection.

If a test fails, **do not run live G14.4** until the failing method and traceback are inspected. Do not fix acceptance by disabling safety, editing expected counts arbitrarily or broadening permissions. No physical camera or mouse execution was performed by this assistant.

## Optional live Windows acceptance — only if offline QA passes

For scrolling, use a safe disposable page with long content and (for left/right) a horizontal scrollbar. Notepad without a horizontal scrollbar **cannot** meaningfully validate HWHEEL support. Avoid moving/deleting files, system dialogs, payment forms, mail, or installing apps. Close other pointer controllers. Keep F12 and the physical mouse in reach.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"

# Faster is optional later; start with balanced for control.
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

The command **opens the webcam and can move the real Windows cursor, scroll content, and sustain real left/right mouse button presses**. Type this NEW single-session authorization yourself:

```text
IZINKAN KONTROL GESTUR DESKTOP G14.4
```

1. Show open palm for at least 150ms: cursor must stay still and all button holds end.
2. Show index-only. Move your hand **very slowly** across the frame: pointer should move through many small increments, not stop and then jump tens of pixels. Move it quickly: no unbounded jump and full desktop reach remains.
3. With a stationary cursor over disposable scroll content, open palm then fist ✊. Move fist gently **0.02–0.03 normalized frame width** upward/downward: should now scroll. Hold off-center for bounded repeated scroll, return to its original position to stop.
4. Repeat left/right on an app supporting HWHEEL. Observe distance per tick (now 240 units). Scroll direction is relative to mirrored live preview.
5. Confirm thumb+index holds LEFT and peace holds RIGHT only following intended neutral, dwell and hover; open palm, no hand, F12, ESC/Q, window close and physical mouse takeover must end or release appropriately.
6. Inspect the terminal's local stop reason. If `manual_pointer_takeover` recurs without physically touching mouse, collect the short sanitized end-state log only. Never disable the takeover guard to hide it.

**Acceptance criteria:** smooth slow-motion pointer, responsive fist scrolling in all supported axes, no scroll-induced pointer movement or left mouse drag, neutral 150ms, no false clicks, full safety-stop behavior, and user-confirmed interaction quality.

## Future design integration

Capri settings are a separate milestone, still pending. Map locally validated settings to speed (balanced/fast), smoothing sensitivity, scroll magnitude/interval, and gesture trigger timing, with explicit runtime permission and no cloud exposure. Preserve independent old branches for rollback.

**Privacy and file safety:** webcam images, raw landmark coordinates, screen content, mouse coordinates and personal files are not saved, sent to Groq, or logged in these changes. The new wheel parameter is a fixed 240-unit packet, not arbitrary untrusted script input. No dependency or model change. Do not use `git clean`, `git reset --hard`, force push, or `git add -A` on the owner's local environment.
