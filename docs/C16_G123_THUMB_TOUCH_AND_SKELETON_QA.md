# C16 G12.3 — Less-Spread Thumb + Visible 21-Landmark Hand Skeleton

**Date:** 2026-11-26
**Branch:** `feature/c16-g12-3-thumb-near-touch-landmark-overlay`
**Based on:** `feature/c16-g12-2-thumb-folded-palm-detection`
**State:** G12.3 committed for Windows testing; **new offline 427/427 and physical thumb calibration pending**.

## Actual owner baseline (not simulated)

On parent G12.2, owner verified:
- `test_c16_g122_thumb_palm_fold.py`: **10/10 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **409/409 PASS**, all camera/cursor/cloud OFF.
- Consent-based camera-only G12 preview ended at `session_limit` after **1862 frames**; physical clicks=0, mouse=OFF, cloud=OFF.
- **Remaining usability defects** seen by owner: thumb must spread too far before becoming `1`; as thumb approaches another fingertip it is sometimes prematurely interpreted as `0`; no visible skeletal lines to show which finger landmarks are being read.

## Changes in G12.3

### Thumb classifier (same existing CVZone-MIT-adapted MediaPipe Tasks model)

`satou/control/gesture_finger_states_g12.py` changes ONLY the heuristic for the thumb. Keep G12.2's palm/wrist geometry and near-fold priority.

- A thumb with moderate extension can now count `1` using slightly more permissive **combined** cues (normalized MCP-to-tip ratio at least `1.39` plus positive fingertip reach; or lateral projection of at least `0.075` with adequate joint extension). This replaces the wider-spread thresholds `1.55 / 0.08` and `0.12` respectively, **without** marking every small change as extended.
- For a thumb tip within `0.20` palm spans of any **other fingertip** (not the finger's base), don't force `0` merely from approaching the other finger. Count `1` only when remaining extension evidence is credible; otherwise output `?`/UNSURE. `?` is intentional to avoid incorrect pinch-click assumptions.
- A thumb clearly folded into the palm still counts `0`. Existing fist, thumb-tucked, rotated/mirrored, fully open and degenerate-landmark cases remain under regression test.
- These are 2D heuristics, not an accuracy benchmark. In particular, camera perspective and fingertip occlusion can remain ambiguous. **No hand pattern produces OS actions in G12.3.**

### Local preview lines + fingertip trajectory

New `satou/control/gesture_finger_skeleton_g123.py` implements a tiny read-only renderer with no native OpenCV imports at import time. When the opt-in G12 finger overlay is active, it draws:

- **21 landmark dots**, connected by **21 anatomical bone segments**, including thumb and palm.
- Thumb bones in a distinct pink/purple hue and index finger bones in yellow; other bones in muted cyan.
- A small colored ring on each fingertip: green for classified raised (`1`), red for folded (`0`), grey for uncertain (`?`).
- A short, **12-point in-memory trail** and crosshair at the **index fingertip** to visualize its camera movement. This is deliberately labeled **camera** movement, NOT the physical Windows cursor path.

It draws directly on the already flipped local OpenCV preview frame using `cv2.line` and `cv2.circle`; validated normalized coordinates are clamped to frame dimensions. Ambiguous/missing/multiple hands reset the trajectory instead of drawing a misleading skeleton. No screenshots, image files, raw landmarks, cursor positions, camera data, personal files or cloud uploads are created.

Both existing explicitly consented modes now show the skeleton:
- **Camera only:** `python -m satou.control.gesture_camera_g6_1 --finger-preview-g12` — visual-only, physical cursor OFF. The original legacy `--camera-preview` does not acquire new drawing or gesture powers.
- **Optional G11 physical move-only + finger preview:** `python -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth-status-f12-fingers` — same 10-minute backup, G7 cooperative lock, F12/manual takeover/ESC stop and exact G11 per-session consent. The new skeleton is **visual only**; **the cursor does not use the newly adjusted five-finger classifier**, and click/drag/scroll stay OFF.

## Windows owner QA — preserve all untracked files

No `git clean`, `git reset --hard`, `git add -A`, changes to `.env.backup`, model files, or local voice recordings.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g12-3-thumb-near-touch-landmark-overlay

# FIRST: fake cameras / fake cursor / no network. Do not open webcam.
python -m unittest discover -s tests -p "test_c16_g123_thumb_touch_skeleton.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Targets:** G12.3-specific **18/18**, aggregate **427/427** across 26 suites. These targets are not yet verified on the owner's Windows PC; inspect failing method names/tracebacks rather than trying the camera if any suite fails.

### Real camera-only acceptance (only after offline PASS and with fresh manual consent)

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_camera_g6_1 --finger-preview-g12
```

At prompt, type `AKTIFKAN KAMERA JARI G12` **yourself**, not from automated scripts. The webcam opens for a maximum of 120 seconds, 7200 frames; ESC/Q/close stops. **No Windows pointer movement or clicks.**

Check physically: raise thumb partly (previously needed a wide spread) → should become `1` sooner; lower thumb toward index or another fingertip → ideally remains `1` with credible extension, or `?` if genuinely ambiguous, rather than an early wrong `0`; fully tuck the thumb toward the palm → `0`. Verify skeleton joints/bones match the visible anatomy, thumb-tip ring changes with the digit, and index-tip trail tracks the visible fingertip. Compare open hand, fist, tilt and left/right mirrored hand. The original status `click_previews` count is an **internal preview only**, never physical clicks.

### Optional movement recheck

Only if wanted and after camera-only acceptance, owner may manually start the established G11 mode with `--finger-move-prearm-smooth-status-f12-fingers`, and type the longer G11 consent. The landmark graphics are not responsible for cursor motion; old movement gate still uses the original open-hand classifier. Test F12 and manual mouse takeover on a blank desktop.

## Next if thumb is still marginal

We should not keep guessing new geometry thresholds indefinitely. Add an optional **privacy-preserving visual cue meter** using only normalized categorical bins displayed *on screen* (thumb reach, fold proximity, fingertip gap), no raw point logging/file capture. If needed, use a manually labeled collection of poses with consent, but never automatically record/share camera frames. Only then consider hysteresis or more elaborate handpose models.

## Acknowledgments

Five-finger count remains adapted from MIT-licensed CVZone `fingersUp()` with original license and copyright retained in `third_party_licenses/CVZONE_LICENSE.txt`. MediaPipe Tasks still supplies the existing 21 landmarks. No new pip installs or new ML models.

**Rollback:** Parent branch `feature/c16-g12-2-thumb-folded-palm-detection` retains the owner-verified 409-case baseline. Keep G12.3 isolated until physical acceptance.
