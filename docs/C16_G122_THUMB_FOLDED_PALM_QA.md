# C16 G12.2 — Folded-into-Palm Thumb Correctness

**Date:** 2026-11-26  
**Branch:** `feature/c16-g12-2-thumb-folded-palm-detection`  
**Parent:** `feature/c16-g12-1-thumb-geometry-fallback`  
**State:** committed, **offline 409/409 and native G12.2 camera acceptance PENDING**.

## Why this change

The owner explicitly verified G12.1 **10/10** targeted thumb tests and **399/399** complete offline QA on Windows. Then the opt-in **camera-only G12 finger preview** completed `frames=2735`, `session_limit`, `Physical clicks=0; mouse=OFF; cloud=OFF`.

The owner reported that the thumb is still counted `1` when lowered/folded **onto the palm**, while the display changes to `0` only when the thumb lies **parallel to the index finger**. This is real-hand behavior not represented in the previous synthetic examples.

## Root cause

The G12.1 thumb heuristic uses joint `2 -> 3 -> 4` reach length and distance relative to index MCP landmark `5`. A thumb that folds *downward onto the palm* can still have a long distal segment and increasing tip distance from index MCP. The ordered rule `extension >= 1.55 and reach_gain >= 0.08` incorrectly classifies it as extended before considering whether its tip is **inside the palm**.

## Minimal G12.2 correction

Only `satou/control/gesture_finger_states_g12.py` was changed in runtime code; the existing CVZone MIT attribution, Tasks HandLandmarker, G11 gesture movement, webcam startup/consent, F12, click/scroll OFF policy, and privacy controls remain unchanged.

For the thumb classification path:

1. Use existing wrist landmark `0`, middle MCP `9` to establish a normalized, rotation-invariant palm axis.
2. Check whether thumb tip `4` lies in a conservative palm region: from `0.08` to `0.78` wrist-to-knuckle palm depth, and within `0.75` palm spans across the palm width.
3. Check that the thumb's `3 -> 4` distal segment travels back **towards the wrist** by at least `0.05` palm spans.
4. If **all three** are true, classify the thumb as **folded** (`0`) *before* reach/extension checks. A thumb pointing downward **outside** the palm stays raised (`1`), and overlapping/degenerate landmarks still resolve to `?`.
5. Leave all other fingers, cursor movement gates, synthetic output protections and UI layouts unchanged.

This remains a **2D landmark heuristic**. Perspective/occlusion can still cause mistakes; no real camera frames or private coordinates are stored to tune thresholds.

## Additional tests

`tests/test_c16_g122_thumb_palm_fold.py` introduces **10 pure synthetic tests**: fist with tucked thumb, four fingers raised with thumb tucked, fold across center palm, rotated/mirrored samples, outward/downward yet extended thumb counterexample, G12.1 diagonal raised/folded regression, ambiguous overlapping tip and invalid hand length. G9's allowlist grows **399 → 409** cases across **25 suites**.

New target is **409/409**, **not yet owner-tested on Windows**.

## Windows QA (first offline, then optional real webcam)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g12-2-thumb-folded-palm-detection

# OFFLINE: no camera/cursor/cloud
python -m unittest discover -s tests -p "test_c16_g122_thumb_palm_fold.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

After both pass, **if the owner chooses**, run the existing read-only camera preview:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_camera_g6_1 --finger-preview-g12
```

Type the exact one-session consent `AKTIFKAN KAMERA JARI G12` at the prompt. **No Windows cursor movement or real clicks.** Press ESC/Q to end early. Observe:

- All fingers folded, including thumb tucked **onto the palm** → `T I M R P: 0 0 0 0 0` / `FIST`.
- Four non-thumb fingers extended, thumb tucked **onto the palm** → `T I M R P: 0 1 1 1 1` / `OTHER`, `count=4`.
- Thumb genuinely extended sideways/outside the palm with other fingers open → `1 1 1 1 1` / `OPEN_PALM`.
- Thumb obscured/ambiguous → `?`; never falsely authorize OS input.

If the camera result still counts a palm-folded thumb as `1`, the next step should be a **local-only, ephemeral cue display** (categorical palm-depth and angle bins, no coordinate logging) to calibrate real hand poses rather than indiscriminately loosening thresholds. No screenshots or personal camera frames should be uploaded by the app. This change is preview-only and is not permission to enable click/drag/scroll.

Owner's untracked files and backups are intentionally untouched; avoid `git clean`, `git reset --hard`, `git add -A`, or force pushes.

**Rollback:** previous branch `feature/c16-g12-1-thumb-geometry-fallback` is retained for a nondestructive comparison.
