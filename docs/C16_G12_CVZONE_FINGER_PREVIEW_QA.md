# C16 G12 — CVZone MIT finger-state adapter (safe preview-first)

**Date:** 2026-11-26
**Branch:** `feature/c16-g12-cvzone-finger-preview-only`
**Parent:** `feature/c16-g11-extended-f12-movement-trial`

**Status:** G12 implementation and offline mock tests committed. **New Windows 389/389 regression and native G12 previews NOT YET VERIFIED.** Prior G11 owner observation: 1737 frames / 661 real cursor moves / stop by manual mouse takeover; G11 359-case offline suite previously reported one failing test, whose guard-order fix was committed but still awaits Windows validation.

## Reusing a real upstream project instead of reinventing finger recognition

**Selected upstream:** [CVZone](https://github.com/cvzone/cvzone), maintained in the open by Computer Vision Zone / Vizdx LLC. Specifically, `cvzone/HandTrackingModule.py` `HandDetector.fingersUp()`, which uses five MediaPipe fingertip IDs (4,8,12,16,20), four long-finger tip-vs-joint comparisons and a separate thumb rule. Original source: https://github.com/cvzone/cvzone/blob/master/cvzone/HandTrackingModule.py. **MIT License**: https://github.com/cvzone/cvzone/blob/master/LICENSE.txt; original copyright (c) 2021 Vizdx LLC, Computer Vision Zone. We have retained a copy in `third_party_licenses/CVZONE_LICENSE.txt` and attribution in the adapter.

### Why a small adapted CVZone component, not the full pip package?

The working Satou/Capri camera already uses Python 3.12 + **MediaPipe Tasks HandLandmarker** with `workspace/models/hand_landmarker.task` and returns 21 validated normalized points through `_hand_points()`. Current CVZone `HandDetector` initializes a separate legacy `mp.solutions.hands` processing pipeline. Replacing it would duplicate/reopen the webcam and may be incompatible with the installed MediaPipe Tasks-only environment. CVZone `fingersUp()` also assumes a camera-upright gesture and uses handedness-sensitive thumb x checks, which could misclassify a flipped frame. To speed up work and avoid new dependency installs, `satou/control/gesture_finger_states_g12.py` **adapts that existing CVZone fingertip/PIP approach** directly to Satou's already available 21 Tasks points, generalizing the vertical finger test along the palm direction and the thumb test along the thumb-side axis. The result is not a byte-for-byte copy of CVZone's full tracker.

**No new pip dependencies, new downloadable ML models, cloud calls, or extra camera detector.** Fingers are computed from the same local MediaPipe 21 points already produced by Satou.

### What G12 can label

- `FIST` — no extended fingers.
- `OPEN_PALM` — all five fingers extended.
- `INDEX_ONLY` — raised index only.
- `PEACE` — index + middle.
- `THUMB_ONLY` — thumb only.
- `OTHER` — another fully determined five-finger pattern.
- `UNSURE` — a hand is missing, malformed, ambiguous, too small, or one finger cannot be determined reliably.

The overlay shows **T I M R P: 0/1/?** for thumb, index, middle, ring and pinky, with a finger count only when every individual state is determined. `?` means uncertainty, not a button command. These are simple landmark heuristics, NOT independently calibrated production gesture-recognition accuracy. Rotated/mirrored hand synthetic cases are covered; side-on hands, occlusions, motion blur and very unusual rotations can be uncertain or mistaken.

## Two user-selectable test modes

### Option A — camera-only finger preview (recommended first)

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_camera_g6_1 --finger-preview-g12
```

Requires **typed camera-only consent** `AKTIFKAN KAMERA JARI G12` at the CLI prompt. This is a **REAL webcam operation**, but **NEVER** moves the Windows cursor, clicks, scrolls, types or drags. The camera shows the hand and the five-finger label; ESC/Q or closing the local preview stops. Cap: 120 seconds or 7200 frames, with existing camera failure protections. This mode participates in G7 cooperative desktop-input locking to avoid racing another Satou gesture controller. Camera frames are only in RAM, not recorded or uploaded. Normal existing `--camera-preview` behavior (45 seconds / 400 frames, original approval) is unchanged.

Recommended visible acceptance sequence: fist (0), index-only (1), peace (2), five fingers (5), thumb-only (1), and angled left/right hand. Inspect the overlay, not just status output. Note any misclassifications and lighting/occlusion; no new click or scroll authority is granted.

### Option B — G11 real cursor + G12 read-only finger overlay (optional AFTER QA)

```powershell
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth-status-f12-fingers
```

This command **DOES OPEN THE WEBCAM AND MOVE THE PHYSICAL WINDOWS CURSOR** using the already established G11 10-minute fail-safe, smoothing, lease, typed authorization, G7 lock, F12 / physical mouse takeover checks. It requires the original **long-session G11 approval** `IZINKAN KAMERA DAN KURSOR PANJANG G11` at runtime. The added G12 code is **only a visual overlay**, and the movement policy remains exactly G11's prior **thumb-to-index release/open** gate; recognizing `INDEX_ONLY` does NOT currently alter cursor motion or enable clicks/drag/scroll. F12 stops immediately; ESC/Q, preview close, mouse takeover, button held or any guard failure also stop.

### Not implemented deliberately

No five-finger gesture maps to a real click, drag, scroll, hotkey, task, or automatic OS action yet. CVZone finger recognition is read-only until user acceptance of the overlay and separately designed permission/security gates. No use by Groq/Companion cloud; no screen capture or private-memory sharing.

## Windows acceptance procedure (keep all untracked user data)

Check `git status --short --branch` and preserve .env backups, files, models, venv, benchmarks, voice manifests, etc. No `git clean`, `git reset --hard`, `git add -A`, force push, auto-consent, or auto-webcam startup.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g12-cvzone-finger-preview-only

# Completely OFFLINE: no camera or Windows cursor movement.
python -m unittest discover -s tests -p "test_c16_g12_cvzone_finger_preview.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

The new allowlist contains **23 test suites totaling 389 cases**, which includes 30 G12 tests plus all prior G6–G11 tests. This is a **target, not a claim of a PASS**. If Python fails, capture the method name and relevant traceback. Tests verify five-finger patterns, tilt/mirror, malformed data, consent/lock, preview shutdown, zero cursor access in camera-only mode, and that the G11 movement path is identical with and without finger-overlay enabled. Existing .NET desktop tests remain at **634 smoke cases** and 8 synthetic process-bridge status events from G10.3; G12 has no .NET code changes.

Only after offline tests pass, run Option A. Option B is optional and independently typed-consented.

**Recovery:** Return to G10.3 checkpoint `checkpoint/c16-g103-334-python-634-desktop-8status-pass-20261126` if a regression is identified, without deleting any user files.
