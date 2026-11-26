# C16 G13 — Opt-In Physical Single Left Click from Deliberate Pinch

**Date:** 2026-11-26  
**Branch:** `feature/c16-g13-optin-pinch-left-click`  
**Based on:** `feature/c16-g12-3-thumb-near-touch-landmark-overlay`.

**STATE: Implementation committed; new 455/455 offline and real physical click verification PENDING.** Do not call G13 production-complete until owner Windows regression, F12 and real click checks pass. Existing owner evidence: G12.2 409/409 PASS; G12.3 targeted 25/25 run PASS because seven imported tests were re-discovered; G12.3 curated runner reported 25 observed vs 18 expected, zero test assertions failed, and owner camera-only preview ended on `window_closed` after 1558 frames, with physical clicks=0. The imported-`TestCase` collection issue was fixed in G13 (`tests/test_c16_g123_thumb_touch_skeleton.py` uses a module alias instead of importing another `TestCase` into its namespace), so the allowlisted G12.3 count stays 18. New G13 suite has 28 tests, making **455 total across 27 curated suites**.

## Exact behavior and trust boundary

G13 is **ONE new manual CLI mode**. Everything else still works in the same move-only mode as before:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth-status-f12-click-g13
```

The command opens the real webcam, moves the real Windows cursor (within G11's +/-450px from starting point, max 12px/frame), **AND may inject real LEFT mouse clicks into whatever window is under the cursor**. It requires a **new, separately typed, exact one-session authorization** in the PowerShell prompt:

```text
IZINKAN KAMERA KURSOR DAN KLIK G13
```

The old G11 and G6.3B authorization phrases CANNOT activate G13. Old CLI flags never enable click. G13 is not launched by Capri text, Groq, dock, app startup, status ingest, or tests; there is no auto-consent and no cloud I/O. The local G7 OS lock prevents competing participating Satou controllers; it does not prevent all third-party pointer controllers.

### How G13 pinch click works

The local existing `GestureIntentPreview` uses the MediaPipe Tasks 21-point hand landmarks and thumb-tip/index-tip separation; no new camera model. G13 selects a **separate `GestureConfig(hold_ms=500, cooldown_ms=1500)`** while all previous modes keep their old config.

`PinchClickGate` in `satou/control/gesture_click_gate_g13.py` is a separate fail-closed verifier:

1. G11 prearm stability and valid `GESTURE` lease/OS lock must already be active.
2. One OPEN hand must be continuously observed for **350ms** to arm clicking. A fresh hand coming in already pinched **cannot click**.
3. User moves the cursor into position by opening the hand and following the index fingertip. **At least one actual bounded cursor move** must have occurred earlier in the session.
4. Make thumb-tip and index-tip touch, then hold for **500ms**; movement pauses during pinch. G6's single `click_preview/pinch_confirmed` event is only candidate evidence, never sufficient without the second gate.
5. Right before injection, recheck lease, F12, held physical mouse buttons, and actual cursor coordinates vs the G11 gate's last expected coordinate within 6px. If missing or inconsistent, STOP without click.
6. Inject **one** Win32 `SendInput` sequence of LEFTDOWN+LEFTUP together, never drag/right/double/scroll. Failure or partial delivery stops the session; best-effort UP only, never retry DOWN. The click always occurs at the existing pointer position (no target coordinates injected).
7. Disarm immediately after click; another requires full release and 350ms OPEN hand, plus **1.5 seconds cooldown**. Maximum **5 clicks per session**. At cap, cursor may still move but further gestures do not click.

F12, physical mouse takeover, pressed hardware mouse button, ESC/Q, preview close, revoked lease, G7 lock loss, camera errors, 10-minute session limit and 120000-frame/60000-move failsafes remain in force. G11 may stop without reaching F12 for these safety reasons. `FingerSessionResult.clicks` and final local log report the bounded count (no cursor coordinates, window titles, frames or device error details). Five-finger classifier G12 stays **observation-only**; its hand skeleton still shows the 21 points, per-finger states and index-tip camera-motion trace. The click uses an independent thumb/index *pinch* with explicit dwell.

**NOT supported in G13:** right-click, double-click, drag/drop, scroll, keyboard typing, keyboard shortcuts, background desktop control, cloud-initiated click, clicking by voice, autonomous program actions, unrestricted cursor reach or production-level gesture automation.

## Windows verification checklist

### A. Offline first — no webcam or real mouse

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g13-optin-pinch-left-click

python -m unittest discover -s tests -p "test_c16_g123_thumb_touch_skeleton.py" -v
python -m unittest discover -s tests -p "test_c16_g13_optin_click.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

Expected: **G12.3 18/18** (not 25, no duplicate), **G13 28/28**, **aggregate 455/455** across 27 suites. Pure Python fake-input tests cover deliberate hold, cooldown, one click per pinch, F12, manual mouse takeover, no movement/no click, limited click count, consent and G7 lock, G11 old mode remaining click-free, Win32 SendInput packet format and safe failure handling. `test_c16_g13_optin_click.py` uses fake MediaPipe, fake OpenCV and fake cursor and cannot activate the user's webcam, move the Windows cursor or inject physical clicks. **Targets not observed yet on owner's Windows.**

### B. Real opt-in click acceptance — ONLY after A passes

Do not test on Explorer with valuable files, install/uninstall windows, UAC prompts, emails, payment forms, system settings or other destructive surfaces. Close other desktop pointer controllers. Use a harmless, blank Notepad window and keep the physical mouse in reach. For simpler test visibility, put Notepad *near the current cursor* because G11 still limits reach to +/-450px per axis from origin. Position the camera preview away from the click target before starting, as clicking its close button can exit the session.

Run the G13 command above manually; at the prompt type EXACTLY `IZINKAN KAMERA KURSOR DAN KLIK G13`. Verify:
- Open hand: cursor moves, with visible finger skeleton.
- Pinch briefly (<500ms): no click.
- Open hand steadily, then hold thumb/index together about 0.7s: a SINGLE mouse-left click into Notepad. The camera overlay shows `G13 CLICK: single_left_click | 1/5` (or the current state).
- Keep pinching: no repeated click or drag.
- Open hand again, wait >1.5s, then hold new pinch: second click after release.
- Press F12 while moving / waiting: webcam closes, no additional click, all injected buttons released.
- Separately verify manual physical mouse takeover still stops without moving cursor back.

Stop immediately if clicks occur without a deliberate hold or if it is difficult to control the pointer. Do not disable takeover/cooldown/permission checks to force it.

### C. Follow-up

If G13 single click is stable on real camera, evaluate right-click/scroll/drag in **separate future opt-in milestones**, each with a distinct action policy and safety acceptance; do not enable them automatically. For G13, the user's actual experience and window focus matter more than 455 mock tests alone.

## Privacy and rollback

No camera frames, raw hand coordinates, screen text, filename, window title, personal memory or OS cursor coordinates go to Groq/cloud. No video recording, screenshots, background camera startup or raw logs. G13 never touches the user `.env.backup`, virtualenv, local models, benchmarks or other untracked files. **No `git clean`, `git reset --hard`, `git add -A` or force push.** Compare or switch back to `feature/c16-g12-3-thumb-near-touch-landmark-overlay` nondestructively if any regression occurs.
