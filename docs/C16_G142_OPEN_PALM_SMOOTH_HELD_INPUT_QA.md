# C16 G14.2 — Open Palm Pause, Smooth Cursor, Smaller Deadzone, Held Mouse Buttons

**Date:** 2026-11-26  
**Branch:** `feature/c16-g14-2-open-palm-pause-smooth-hold`  
**Parent:** `feature/c16-g14-1-palm-deadzone-cursor-only-default`  
**State:** implementation committed. **New owner Windows 539/539 offline and physical hand-gesture acceptance still PENDING.**

## Verified input baseline from owner

The operator tested parent G14.1 on Windows and reported:

- `test_c16_g141_palm_deadzone_cursor_only.py`: **19/19 passed**
- `test_c16_g14_three_gesture_desktop.py`: **37/37 passed**
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **511/511 passed**, camera/cursor/cloud OFF
- An explicitly authorized G14.1 physical Windows session recorded **3,712 camera frames, 858 cursor moves, 9 left clicks, 1 right click, 1 drag**, stopped at `manual_pointer_takeover`. These counters show reported native actions but do not prove smooth movement or interaction accuracy.

Owner requests:
1. 🖐️ **Five-finger open palm should STOP cursor movement**.
2. Improve visibly stuttered / jerky pointer movement.
3. Make the thumb-on-palm detection deadzone a little smaller.
4. When **thumb+index** or **peace** pose is **kept held**, send and maintain the corresponding Windows mouse-button DOWN until gesture changes (not a momentary DOWN+UP click).

## Updated G14.2 gesture map

| Pose | Cursor | Windows mouse behavior |
| --- | --- | --- |
| 🖐️ Open palm, all five reliably up | **FROZEN**; no movement | Releases held LEFT/RIGHT immediately; after 280ms can safely re-arm next action |
| ✊ Fist | Move after button-down | Hold **LEFTDOWN**, drag while fist moves; **LEFTUP** on pose change/loss/stop |
| 👍+👆 Thumb+index only | Move | After stable pose 700ms and hover stillness 460ms: **LEFTDOWN remains held** until pose changes, tracking fails, F12, session stop, or max hold |
| ✌️ Index+middle only | Move | After same stability/hover checks: **RIGHTDOWN remains held** until release/stop/max hold |
| 👆 Index only, thumb only, any other visible non-action pose | **MOVE ONLY** | No button output; a certain continuous nonaction pose for 280ms can rearm the next action |
| No hand / invalid landmark / multiple hands | **FROZEN** | Release held button; no new OS action |
| Ambiguous finger classification with valid single hand | MOVE ONLY | Cannot arm new destructive action |

Holding **LEFT/RIGHT is genuinely different from the previous G14.1 single click**. It can drag/select, open context menus, or interact with whatever is under the pointer, and may behave differently by Windows application. The new G14.2 session requires a NEW, exact, manually typed consent phrase; prior G14/G14.1 consent is rejected.

- The held button is released when the operator opens the palm, switches to a different pose, loses the hand, hits F12, closes preview, clicks a physical mouse button (except same synthetic key while held), or triggers manual mouse takeover.
- A **15-second independent maximum continuous hold** releases automatically and disarms until a new neutral pose is observed. It is a safety backstop, not a repeated press/click timer.
- A gesture held steadily sends **exactly one DOWN**, not repeated clicks or double clicks. It does NOT send UP until the pose exits/limit/stop.
- LEFT/RIGHT synthetic button states are mutually exclusive. G14 Windows backend ignores only the key it injected when polling GetAsyncKeyState, because a held synthetic key appears pressed. Physical input of the SAME button cannot be distinguished from the synthetic hold by GetAsyncKeyState; F12, other physical buttons and pointer takeover remain guarded.
- All error and exit paths attempt UP-only release, with bounded cleanup retry for native API faults. No keyboard, scrolling, screen reading, file operations, webcam recording or Groq/cloud.

## Smoother movement

Previous G14.1 used a hard, per-frame palm movement threshold **0.012 normalized**, causing intermittent larger steps. G14.2 reduces palm motion deadzone to **0.007** and applies adaptive exponential smoothing to validated landmark positions **before** mapping to virtual desktop pixel deltas, with alpha in **0.28–0.78** depending on movement. Slow intentional motion accumulates between accepted samples; alternating micro-jitter remains filtered. Existing per-frame maximums, full virtual desktop bounds and speed profiles remain: **Balanced 54 px/axis/frame, Fast 96 px/axis/frame**. This does NOT guarantee uniformly smooth physical movement at low frame rates; webcam inference FPS and Windows input behavior still matter.

The *separate* visual thumb palm deadzone is slightly smaller: depth min **0.14 → 0.16**, depth max **0.94 → 0.90**, and half width **0.68 → 0.64** palm spans. A thumb folded deep into the palm should still classify 0; an outward partially extended thumb has more room to count as 1. This is a 2D heuristic and needs owner visual validation.

## Offline QA before any hardware

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-2-open-palm-pause-smooth-hold

# No camera, OS input or cloud.
python -m unittest discover -s tests -p "test_c16_g142_open_palm_smooth_holds.py" -v
python -m unittest discover -s tests -p "test_c16_g141_palm_deadzone_cursor_only.py" -v
python -m unittest discover -s tests -p "test_c16_g14_three_gesture_desktop.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Expected, not yet verified on user's Windows:** new G14.2 **28/28**, G14.1 **19/19**, adapted G14 **37/37**, full curated **539/539 across 30 suites**. The suite uses fake cameras/cursors plus stubbed SendInput packet senders. It checks:
- Open palm stationary, no position change even with large hand motion; rearm after ~280ms.
- Other poses still move cursor only without clicking.
- Left and right held DOWN until release, never repeat DOWN on sustained pose; moving while held works.
- No hand, F12, cursor takeover and changing gestures release held buttons; cannot switch directly to a second action without neutral rearming.
- 15-second continuous hold safety cap, recovery after transient right-UP failure and right-button self-detection guard.
- Adaptive smoothing and slow-move accumulation, jitter suppression, smaller thumb deadzone and distinct session consent.

If any test fails, **do not use live G14.2 input** until the error is inspected.

## Optional real hardware acceptance (only after offline QA PASS)

Open a NEW blank unsaved Notepad window; close other pointer controllers. Have F12 and physical mouse available. Do not test on Explorer with important files, browsers with financial/payment/email controls, installers, system settings, or drag targets containing valuable information.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

**This activates the real webcam and potentially holds real Windows LEFT/RIGHT buttons.** Type exactly `IZINKAN KONTROL GESTUR DESKTOP G14.2` yourself at the per-session prompt. Use **Balanced** first; Fast is optional in a separately approved session:

```powershell
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-fast
```

1. 🖐️ Show all five fingers raised and MOVE the hand widely — cursor **must freeze**, display `open_palm_cursor_frozen`; no click or drag.
2. 👆 Index only — cursor should travel smoothly, across windows/desktop, without clicks. Compare slow and fast hand movement and palm deadzone.
3. 👍+👆 Thumb+index, other fingers folded — hold still until `left_hold_started`; confirm LEFT mouse button remains DOWN in harmless Notepad context; move a little while holding, then return to open palm to release. No repeated DOWN events.
4. ✌️ Index+middle only — after safe rearming and dwell, confirm RIGHTDOWN stays held (right menu/drag semantics depend on application); open palm to send RIGHTUP. Do not touch important controls.
5. ✊ Fist — LEFT drag only, release on open palm.
6. Hold one action and press F12: camera closes and button should be released. Test manual mouse takeover separately; unexpected `manual_pointer_takeover` is still fail-closed and warrants investigation, not disabling its guard.
7. If the hand is hidden, any held button must release; no movement without a valid hand.
8. Stop immediately if the button remains held, moves/drag occurs unexpectedly, or other programs react unexpectedly; do NOT force repeated tests on sensitive windows.

## Privacy, scope and rollback

No new pip dependencies, models, camera streaming or cloud activity. Existing local 21 MediaPipe landmarks and CVZone-MIT-derived five-finger geometry are reused. The preview only shows current pose, per-finger state, click/hold counters and palm deadzone, **not raw frames in files or cloud**. Capri settings UI is not yet wired; movement speed is selected by local CLI preset.

G14.1 remains an intact rollback branch. Preserve user's local untracked files, .env backups, model binaries and venv. NEVER use `git clean`, `git reset --hard`, force pushes, or blanket `git add -A`.
