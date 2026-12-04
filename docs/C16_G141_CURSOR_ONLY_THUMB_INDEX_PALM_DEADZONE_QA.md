# C16 G14.1 — Cursor-Only Default + Thumb/Index Click + Palm Deadzone

**Date:** 2026-11-26
**Branch:** `feature/c16-g14-1-palm-deadzone-cursor-only-default`
**Based on:** `feature/c16-g14-full-desktop-three-gesture-control`
**State:** committed; NEW offline **511/511** and physical Windows confirmation **PENDING**.

## Owner evidence: G14 verified and feedback

The owner tested G14 on Windows: **37/37 G14 targeted** tests and **492/492 offline** checks passed. Three manually consented Balanced native sessions ended in `manual_pointer_takeover`:
- 186 frames, 0 moves, 0 left/right clicks, 0 drags.
- 429 frames, 2 moves, 1 left click.
- 1,578 frames, 33 moves, 2 left clicks, 1 right click, 1 drag.
These are evidence that Win32 actions were emitted, **not** proof that pointer control is usable or that drag release is physically perfect. Several sessions unexpectedly stopped on pointer takeover; the explicit F12/manual-input safety guard remains unchanged in G14.1.

Owner's correction: **poses OTHER than the special three should still MOVE the cursor, but not click/drag.** Left click requires **both thumb and index raised**, not index-only. A thumb **folded inside palm** can still appear extended due to 2D landmarks, so add a palm deadzone. G14.1 implements this requested correction without affecting earlier G11/G13 modes.

## New G14.1 map

| Visible hand pose | Windows effect | Timing/safety |
| --- | --- | --- |
| **✊ FIST**, five fingers folded | DRAG (LEFTDOWN while moving, LEFTUP on pose change/stop) | 500ms stable fist, max 4 drags/session |
| **👍+👆 THUMB_INDEX**, thumb and index extended and other three folded | MOVE cursor then **single LEFT click** | 700ms stable pose + 460ms still cursor, max 12 click actions shared with right-click |
| **✌️ PEACE**, only index and middle extended | MOVE cursor then **single RIGHT click** | same click dwell/cooldown |
| **Any OTHER visible pose**, including open palm, index-only, thumb-only, other fully/partly classified finger patterns | **MOVE CURSOR ONLY** | Never press any mouse button. Ambiguous pose is move-only but cannot arm an action |
| No hand, invalid 21-point geometry, multiple hands | **NO MOVEMENT / NO CLICK** | If dragging, release LEFTUP immediately; reset any pending actions |

A visible, fully classified cursor-only pose for **280ms** is needed before any destructive click/drag pose can arm. Gesture switching directly from one action to another never grants an immediate new action. F12/physical mouse takeover/held mouse buttons/camera loss/ESC/Q/preview close and 10min failsafe remain active. Fail-close and up-only drag release/cleanup are unchanged.

## G14.1 deadzone

New local-only helper `satou/control/gesture_palm_deadzone_g141.py` checks the thumb tip landmark 4 against a conservative, rotation/mirror-invariant region aligned with wrist landmark 0 and middle MCP landmark 9. When the thumb tip falls into that **central palm region**, it is classified as folded (0), even if G12's heuristic suggested extended. This primarily fixes false thumb extension while thumb rests on the palm; it cannot guarantee perfect depth perception with a single webcam. The G14 camera preview draws a thin orange/blue rectangle around this zone so the operator can compare the thumb tip location with the exclusion area. G12 camera-only classifier, G13 pinch policy and old G14 branch are untouched.

For MOVE-only poses, palm/wrist point 9 anchors cursor displacement. There is a slightly larger **1.2% normalized motion deadzone** for palm movement to damp jitter while nearly still; small intentional displacements accumulate against the last accepted palm point so slow motion does not become permanently stuck. For the three special action poses, click/right use index tip 8 and drag uses palm 9, with the existing bounded full virtual-desktop speed presets (balanced: 54px per axis/frame; fast: 96px per axis/frame). G14.1 retains full-screen reach and does **not** reinstate G11's +/-450px origin box.

No additional pip dependencies, MediaPipe models, webcam devices, video recording, screen capture, local file search, cloud calls or changes to Groq/privacy guard. Future Capri settings can expose speed/controls later; **no Capri settings UI is wired in this stage**.

## Separate consent and commands

G14.1 uses the **same CLI flags** but a **NEW exact typed consent phrase** because other poses now move and index-only no longer clicks.

```powershell
# At project repository root:
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-1-palm-deadzone-cursor-only-default

# ONLY fake cameras, fake OS cursor, no cloud. 19 new cases, 510 total:
python -m unittest discover -s tests -p "test_c16_g141_palm_deadzone_cursor_only.py" -v
python -m unittest discover -s tests -p "test_c16_g14_three_gesture_desktop.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Target:** **19/19 G14.1, 37/37 updated G14, and 511/511 across 29 curated offline suites.** This is a target **not verified by the owner yet**, so do not run real input unless offline QA passes. The new tests cover palm-zone classification (including mirror/rotation), thumb/index-only distinction, non-action movement, palm jitter suppression, unknown hand nonauthorization, separate consent and unchanged G14 safety regression.

### Real test: explicitly approved Windows input

**Real camera + real cursor + real left/right clicks + real drag**. Only run after QA passes. Close other pointer controllers; use a harmless, unsaved Notepad document. Avoid File Explorer, desktop icons/files, delete dialogs, browsers with payments, Settings and other destructive windows. Keep F12 and the physical mouse within reach.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"

# Start with balanced for accuracy; switch to fast in a NEW approved session
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced

# Optional:
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-fast
```

Type **`IZINKAN KONTROL GESTUR DESKTOP G14.1`** yourself at the new per-session approval prompt. Old `IZINKAN KONTROL GESTUR DESKTOP G14` is intentionally rejected.

Check movement-only first: open palm and move hand, index only, thumb only and other poses must move across the full desktop without clicking; briefly stop and see cursor settle via palm deadzone. Hide hand: pointer should freeze. Examine the palm-zone outline around the thumb while the thumb is folded inwards; G14 should show thumb=0 rather than accidentally classifying it as raised. Check index only (must NOT click), then thumb+index (must give single left click only after stable hover). Raise index+middle with thumb folded for one right click. Finally fist for drag and open palm to release. Press **F12 during drag** to ensure LEFTUP and camera cleanup; test physical mouse takeover separately.

### Acceptance is NOT just a green offline suite

Owner should confirm **cursor reach outside terminal**, accurate palm deadzone on their camera, left-click gesture no longer index alone, right-click still peace, drag releases on exit/F12, no clicks from cursor-only poses, no unexpected Windows actions, manual takeover remains possible. The earlier `manual_pointer_takeover` ended 3 G14 sessions; if it keeps stopping when no physical mouse has moved, audit event evidence and Windows injection/driver behavior before weakening the takeover guard.

## Rollback

The G14 parent branch is preserved with verified offline **492/492** and its old policy. All changes are isolated in G14.1. Never run destructive `git clean`, `git reset --hard`, `git add -A` or force push: user has untracked `.env.backup`, local benchmarks, audio manifests and various personal files. Read `git status` and preserve untracked files. 
