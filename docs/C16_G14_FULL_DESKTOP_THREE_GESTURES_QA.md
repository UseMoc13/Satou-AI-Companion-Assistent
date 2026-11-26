# C16 G14 — Full Desktop Three-Gesture Control (Experimental)

**Date:** 2026-11-26
**Branch:** `feature/c16-g14-full-desktop-three-gesture-control`
**Parent:** `feature/c16-g13-optin-pinch-left-click`
**State:** code, policy and fake tests committed; **native 492/492 Windows QA and physical cursor/left/right/drag tests PENDING**. Do not claim full desktop physical acceptance until verified by the operator.

## Owner evidence and motivation

User verified G13 **455/455 offline tests PASS**, plus native manually approved camera session: 2,509 frames, **798 bounded cursor moves**, **5 left clicks**, 0 cloud activity, stopped by `manual_pointer_takeover`. They could not move outside the vicinity of terminal because G11/G13 clamped the pointer to **+/-450 pixels per axis around its starting position** and at most 12 px/frame. User specifically requested:

| Hand pose | Action |
| --- | --- |
| ✊ FIST (five fingers folded) | **Drag** (hold left mouse down; move fist; release on pose change) |
| 👆 INDEX_ONLY (index raised; all others down) | **Left click** |
| ✌️ PEACE (index + middle raised, other fingers down) | **Right click** |
| Anything else, hand absent, two hands, uncertain fingers | **No cursor movement, no click and no drag** |

The explicit user map **replaces** G13's thumb/index pinch click in G14 only. Old G11 and G13 CLI flags retain their prior isolated functionality and are NOT changed.

## Movement: across virtual desktop, faster, no 450px origin cap

- The new `ThreeGestureGate` uses per-frame **relative landmark delta** scaled by the **entire Windows virtual desktop** (supports negative monitor origins). It clamps each frame to the screen bounds and an individual maximum step, **not** a small +/-450px box around terminal or mouse origin.
- Speed presets are **balanced** (gain 2.4, max 54 px/axis/frame) and **fast** (gain 4.2, max 96 px/axis/frame). The full-screen mapping should allow reaching other application windows, but accuracy and practical time remain to be tested on the real desktop. They are fixed, vetted presets rather than unbounded OS-supplied settings.
- Only valid recognized poses are permitted to move: INDEX_ONLY and PEACE use landmark 8 (index tip), FIST uses landmark 9 (palm MCP, since index tip curls into fist). Moving from one pose to another always resets its motion anchor, preventing a pointer jump at pose transition.
- NO cursor movement on open palm, thumb-only, ambiguous/unknown finger states, or camera tracking loss. **A continuously visible classified neutral pose for at least 280ms** must be seen before ANY control gesture can start; missing hand does not rearm an action.
- When index-only or peace is held, the cursor can move relative to finger motion. A single corresponding click occurs only when the pose is stable for 700ms AND the cursor has been settled for at least 460ms. It is one click **per pose**, no repeated clicks while keeping fingers up. Return to a real visible neutral pose to rearm.
- With FIST, do not move/drag until the fist has been continuously recognized for **500ms**; then send one left-button DOWN, move relative to palm and send an UP immediately when the hand changes, disappears or session ends. Maximum four drag initiations. If the held button fails to release, stop and report it.
- At most 12 click actions total; cooldown 1400ms. No double-click, keyboard, scroll or other actions. Five-finger CVZone-derived classifier remains local MediaPipe Tasks geometry (not high-confidence ML gesture classification); partial occlusion can still produce uncertain/no action.

## Consent and two manual CLI profiles

**These commands activate the REAL camera, move the REAL desktop pointer and MAY perform real left/right clicks and drag in applications under that pointer. They are experimental, not enabled at app launch, in Chat, Groq/cloud or dock/status polling.**

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"

# Recommended after offline QA: faster than G11/G13, full virtual desktop
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-fast

# Alternative if too fast or difficult to control
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

One-time explicit **new** manual consent per session:

```text
IZINKAN KONTROL GESTUR DESKTOP G14
```

Old G13 click consent does NOT authorize G14 drag/right-click/full desktop movement. All G14 actions are local Windows `SetCursorPos` movement / `SendInput` mouse events, with cooperative G7 input locking, active GESTURE lease, and per-frame F12/physical-button/manual-takeover checks. No webcam frame, screen content, OS cursor coords, raw landmark data, user personal files or memory are logged or sent to Groq/cloud. The preview uses the existing 21-dot skeleton and labels, plus current state/move/button-action count only.

### Safety and limitations

- F12, ESC/Q, close preview, physical mouse takeover, app errors or time cap stop. A **10-minute** independent backup limit remains, no unlimited background controller.
- A held synthetic left button is released on pose exit, tracking gap, every normal stop, F12, manual pointer takeover, camera failure, revoked lease, and exceptions. The backend uses a best-effort UP-only recovery if a DOWN/UP call fails; it never retries DOWN. Native Windows API behavior still requires physical testing.
- During synthetic drag, Win32 `GetAsyncKeyState` sees synthetic LEFTDOWN as pressed, so the backend monitors RIGHT/MIDDLE physical buttons and cursor position/F12, but cannot reliably distinguish an independent physical LEFT press from its own synthetic held LEFT. Manual pointer takeover still stops without repositioning the pointer.
- G7 lock is **cooperative** across participating Satou processes, not a Windows-wide guard against third-party controllers. The user must stop other desktop input controllers.
- Pose/classification must be stable. `INDEX_ONLY` & `PEACE` rely on all five fingers being classified (no `?`). This means some real postures may require adjustment or a visual cue; do not loosen gating and risk unexpected clicks.
- Not yet wired to Capri settings. The code exposes `SPEEDS` and the gesture mapping as a small local trusted configuration contract; a future Capri UI can expose validated profiles, permission toggles and hand mapping without sending frames/cloud data. The user requested prioritizing working actions now, so this milestone does **not** add settings UI.

## Test procedure

### First: 100% offline fake-input regression

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-full-desktop-three-gesture-control
python -m unittest discover -s tests -p "test_c16_g14_three_gesture_desktop.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Target (not verified yet):** new G14 **37/37** fake-only tests; combined **492/492** across 28 suites (verified parent G13 baseline 455/455 + 37). Pure tests cover all three exclusive poses, no action on open palm/unknown/no hand, per-pose stable dwell, no direct action switching, no hand auto-arming, fast vs balanced, full virtual desktop and negative monitor origins, continuous drag, forced drag release on F12/takeover/lease revoke, duplicate-click prevention, camera cleanup and stub Win32 LEFT/RIGHT dispatch. Running these commands does **NOT** open a real camera, move a real cursor, press actual Windows mouse buttons or contact the cloud.

### Second: real acceptance — use ONLY a harmless text editor

After QA passes, close input controllers and keep physical mouse and F12 accessible. Open a **new unsaved Notepad** document containing harmless test text (e.g., `GESTURE TEST G14`). Do NOT start around File Explorer, important files, desktop icons, installed apps, deletion/move dialogs, browser finance/email, games, or system settings. Be aware an unrestricted virtual desktop pointer may now reach other windows or monitors.

1. Start the G14 **balanced** mode first if you want the gentlest physical introduction; manually grant the distinct G14 permission. Preview shows current classifications and status.
2. Show open palm for ~0.4s (arming only, pointer OFF). Raise only the index finger and move hand across desktop; cursor should move beyond the prior 450px boundary. Hold index still about 1 second over harmless Notepad to generate **one** left click.
3. Show open palm again for ~0.4s. Raise index and middle ✌️; move and hold still over blank Notepad. Expect one native right-click (context menu).
4. Return to open palm; form fist ✊ and hold ~0.6s to begin left-down; move the fist over harmless text to select, or over blank text (drag). Open the hand: left-button UP immediately and movement stops. No action should continue while palm remains open.
5. Test F12 **during drag**: button must release and webcam close. Verify real mouse moves normally. Then test physical mouse takeover in a separate run.
6. If fast is desired, start the new **fast** session with **fresh typed consent** and compare reach; stop if shaky. The test is **not complete** solely because status counters increment; user must actually observe movement and actions in the Windows application.

### If tests fail

Do not disable F12/takeover/pose checks or drag cleanup. Save the Python traceback/test names for audit; do not run physical G14 yet. If accidental clicks or drag occur, F12 immediately, close the preview, and use the physical mouse to regain control.

## Rollback and privacy

G13 parent `feature/c16-g13-optin-pinch-left-click` is kept intact (owner confirmed 455/455). This G14 implementation does NOT modify avatar/dock/UI, G11's 450px limits, G13's old 5-click test mode or cloud privacy guard. Preserve untracked files (.env backups, model files, environments, tests, benchmarks). NEVER use `git clean`, `git reset --hard`, `git add -A` or force push. Once native controls pass, design Capri-side settings with per-action toggles and speed values locked to safe bounds.
