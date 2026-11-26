# C16 G12.1 — Thumb '?' Calibration: CVZone-Adapted Reach Fallback

**Date:** 2026-11-26
**New branch:** `feature/c16-g12-1-thumb-geometry-fallback`
**Baseline:** `feature/c16-g12-cvzone-finger-preview-only` (owner Windows **389/389** offline PASS, 30/30 G12 specific PASS).

## Owner's real-camera feedback

The owner opened `--finger-preview-g12` successfully with explicit consent. The 120-second read-only webcam session processed **3584 frames**, stopped by `session_limit`, and reported `Physical clicks=0; mouse=OFF; cloud=OFF`. The user observed the thumb frequently classified as unknown, yielding **`?0000`** and **`?1111`** even when other fingers were stable.

The optional real G11 movement + G12 visual overlay was also exercised with explicit long-session consent: **1123 frames, 364 cursor moves**, stopped via `manual_pointer_takeover`; physical clicks=0, cloud=OFF. The overlay did not grant gestures any new OS authority.

## Root cause

The G12 CVZone-inspired five-finger reader `gesture_finger_states_g12.py` used a *single* thumb/IP displacement projected onto the thumb-MCP-to-index-MCP sideways axis. Real thumbs pointing slightly forward, upward or diagonal can sit in the strict uncertain band even if their actual tip displacement is substantial, especially under webcam perspective. This is not an ML failure; it is a heuristic threshold limitation.

## Minimal targeted G12.1 patch

Kept CVZone MIT attribution and the existing MediaPipe Tasks 21-landmark model. No new dependencies. Changed the thumb-only path:

1. Preserve original lateral direction cue (MP landmark 2 thumb MCP, 3 thumb IP, 4 thumb TIP, 5 index MCP).
2. Add a normalized radial-reach cue: `(distance(thumb tip, index MCP) - distance(thumb IP, index MCP)) / palm_span`, plus thumb tip reach relative to thumb MCP/IP separation.
3. For strong evidence of extension/flexion, use this second cue to recover tilted/diagonal thumbs; otherwise retain the old lateral cue.
4. If the thumb side axis or joint segment collapses/occludes or cues remain inconclusive, leave `?` and `UNSURE`; never invent a count for ambiguous input.
5. Keep the other four fingers' geometry, camera preview, camera consent, F12/ESC/Q controls, G7 cooperative lock, cursor movement gate, motion smoothing, PC control and privacy boundaries unchanged. G12 finger recognition is **display-only** and cannot click/drag/scroll.

A dedicated `tests/test_c16_g121_thumb_geometry.py` adds **10 pure offline tests** for synthetic `?0000` / `?1111` corrections (raised and folded thumb), rotated/mirrored samples, and deliberately ambiguous/degenerated thumb landmarks. Existing 389 cases remain in the allowlisted suite. **New target: 399/399 across 24 suites.** This is PENDING the owner's native Windows regression; no claim of live thumb correction until user visually checks it.

## Owner QA (no webcam automatically)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g12-1-thumb-geometry-fallback
python -m unittest discover -s tests -p "test_c16_g121_thumb_geometry.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

Then, if the offline QA passes, independently permit **one** camera-only finger test:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_camera_g6_1 --finger-preview-g12
```

Manually type `AKTIFKAN KAMERA JARI G12` only if you wish to activate the webcam. Camera-only mode does **not** move a physical cursor or click. In the local preview compare old symptom `?0000` and `?1111` with the new `00000`, `11111`, or another determined thumb state. Rotate and mirror the hand; if `?` persists when the thumb is partially hidden or side-on, do not weaken the safety thresholds without reliable observations. Press ESC/Q to stop.

**Important:** Do not conflate 399/399 synthetic pass with measured physical accuracy; the owner has not supplied annotated video/ground-truth thumb labels, and no video is saved or sent to cloud. For more reliable future calibration, consider temporary in-memory local-only numeric cue overlay and adaptive hysteresis after inspecting real misclassifications. Do not log raw camera frames, coordinates, screen contents, secrets, user memory or private names.

**Recovery:** The G12 parent branch remains available. Preserve all untracked user files (including `.env.backup`, model data, local audio manifests, benchmarks) and avoid destructive git commands or force pushes.
