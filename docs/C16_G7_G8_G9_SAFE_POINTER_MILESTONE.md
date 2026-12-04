# C16 G7 + G8 + G9 — Safe Pointer Foundation (large milestone)

**Date:** 2026-11-26  
**Branch:** `feature/c16-g7-g8-safe-pointer-foundation`  
**Rollback:** `checkpoint/c16-g6-3b46-217-mock-90-moves-20261126`  
**State (owner Windows QA 2026-11-26): 277/277 offline PASS; benchmark observed.** Physical input safety for the new G7/G8 CLI and human-perceived smoothing quality remain **PENDING**.

## Ground truth / why this work

The owner has already demonstrated 217/217 baseline G6 tests across prior Windows reports, with two real `--finger-move-prearm` sessions delivering 45/45 bounded cursor moves each (90 in total), a 0-move `hand_not_found` stop, and a declined-consent session that did not activate camera/mouse. Startup false takeover did not recur in the three approved recent sessions, but older trials had intermittent frame-1 false-positive `manual_pointer_takeover`. The **new pre-arm path still needs a physical F12 test and deliberate physical mouse takeover after arming**; previous F12 on the legacy path does not substitute for this.

### G7 — Cooperative cross-process desktop-input lock

New pure-stdlib `satou/control/desktop_input_lock_g7.py` uses an OS one-byte lock at a fixed, content-free filename in the current user's temp directory. Windows uses `msvcrt.locking` nonblocking; POSIX mock/CI uses `flock`. No PID, private path, OS username, coordinates, camera frames, credentials or user content are written to that file; the sole payload is one zero byte.

- Three approved CLI input entrypoints now all acquire **the same lock BEFORE any OS cursor or application action**, and release it in a `finally`/context manager: `gesture_finger_cursor_g6_3b` (all three flags), `gesture_cursor_smoke_g6_3a`, and `notepad_once_g5` (read-only check and one-time synthetic write).
- A busy or failed lock returns **`desktop_input_busy_or_unavailable`** with action attempts blocked and no automatic retries.
- Failed/missing approval never acquires the lock. The existing process-local `ExclusiveControl` lease remains required in addition; the OS lock **does not replace explicit consent** or process-specific mode checks.
- A normally exiting or crashing process releases the OS lock automatically. The path is **never deleted** to avoid split-inode lock races. A stale one-byte lock file on disk is harmless. On Windows each cooperating program must use the same per-user TEMP directory.
- Cross-process guarantees apply **only among cooperating entrypoints**; they do **not** block arbitrary mouse applications, another Satou binary which does not adopt the lock, external agent-desktop commands, different user sessions or unintegrated desktop UI callers. Full Capri-wide arbitration remains a separate acceptance gate.
- 14 G7 lease tests + 9 entrypoint safety tests added, including actual Python subprocess lock contention without native cursor/camera input.

### G8 — Optional adaptive One Euro-style motion smoothing

New `satou/control/gesture_motion_smoother_g8.py` filters only *inert* pixel previews. It is an original Python implementation of standard adaptive low-pass principles (One Euro style), inspired by the publicly described approach in [AirCursor](https://github.com/FarzamFattahi/aircursor). **No third-party source files, assets, binaries or model files were copied**. The filter stores only volatile raw/filtered pointer preview values; it never calls Win32, reads frames or sends OS input.

The filtering stage runs **before the existing unchanged `FingerMoveGate`**, which still controls: explicit lease, F12, held-button stop, >6px external takeover, 12px per-frame/axis movement cap, +/-120px from the stabilized origin, 45 moves, 400 frames and 12 second session time cap.

Only `--finger-move-prearm-smooth` enables smoothing. The prior `--finger-move` and `--finger-move-prearm` remain smoothing-OFF, except both now have the new cooperative G7 lock at the CLI. Smoothed mode **requires pre-arm** and the same separately typed single-session consent `IZINKAN KAMERA DAN KURSOR G6.3B`. It resets filter history on pinch, invalid geometry, missing hand, non-open hand, and >700ms frame gap. A fresh OPEN-hand anchor is still needed after pre-arm.

- 17 pure smoothing tests and 11 fully faked camera-bridge integration tests added. They cover responsiveness, jitter attenuation, monotonic movement, re-anchor, timestamps, invalid input, screen clipping and unchanged post-gate stop caps.
- `gesture_motion_benchmark_g8.py` is a deterministic **synthetic-only** benchmark reporting stationary RMS jitter and fast-motion endpoint lag. Five tests cover reproducibility and output sanitization. It never opens the webcam or calls Win32.
- **Do not claim live smoothness improvement yet**; video hardware, real fingertip latency, precision, comfort and physical F12/mouse override must still be observed by the owner.

### G9 — One-command offline QA

`satou/control/gesture_qa_bundle_g9.py` runs an explicit allowlist of 17 C16 synthetic unittest files and fails closed if a file is missing, the suite fails or its test count changes unexpectedly. Four self-tests guard the runner. It never intentionally starts a real camera or injects input, but some tests create temporary synthetic model/lock fixtures in a temp folder.

Historical 11 suites previously witnessed: **217** tests.
New G7 + G8 + G9 test count: **14 + 9 + 17 + 11 + 5 + 4 = 60** tests.
**Combined result: 277/277 PASS**, verified by the owner on this branch, all 17 curated suites.

## Owner Windows checkout and offline QA — FIRST

Run in existing repository root on Windows PowerShell. Do not use destructive Git cleanup; local model, virtual environment, .env backups and untracked private files must remain untouched.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g7-g8-safe-pointer-foundation

# 17 curated suites, camera/cursor OFF (one command).
python -m satou.control.gesture_qa_bundle_g9 --offline

# Fully synthetic filter benchmark, no camera or cursor control.
python -m satou.control.gesture_motion_benchmark_g8 --synthetic

# Optional source compile checks, no external devices.
python -m py_compile satou/control/desktop_input_lock_g7.py
python -m py_compile satou/control/gesture_motion_smoother_g8.py
python -m py_compile satou/control/gesture_finger_cursor_g6_3b.py
```

If the one-command runner reports a failed suite, run that EXACT named suite alone to see the traceback:
`python -m unittest discover -s tests -p "test_FILENAME.py" -v`.

**Observed on Windows**: `[C16-G9] PASS: total=277/277; camera=OFF; cursor_moves=0; cloud=OFF.`

## Physical acceptance hold

**DO NOT automatically try the G8 smoothed cursor yet.** First obtain 277/277 offline passing and complete the two still-pending physical checks on the already verified `--finger-move-prearm` (real F12 and intentional takeover **after** stable hand movement). Only then, in a distinct, manually consented short native session, use:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth
```

**WARNING: this command WILL activate the webcam and can MOVE THE REAL WINDOWS CURSOR** after explicitly typing its one-session approval phrase. It cannot click or drag in this gesture path. Do NOT run concurrently with PC Control or other pointer automation. Keep F12 physically accessible and use a harmless blank desktop. All external cursor movement after arming still stops the session. If any unexpected behavior or missed F12, STOP and do not repeat live test automatically.

The G7 lock is cooperative, not a system input firewall, so the operator must still close noncooperating applications. G8 smoothing does not improve the fundamental quality of hand detection, and no screen/camera image data may be uploaded for QA without separate consent.

## Bigger project roadmap beyond this milestone

1. **G7 physical ownership acceptance:** two cooperating processes cannot both own the same OS-input lock on Windows; verify PC G5 and Gesture never overlap, plus crash/restart recovery; finish desktop UI/other input path adoption.
2. **G8 motion-quality acceptance:** compare default pre-arm vs opt-in smoothed mode under identical lighting on synthetic metrics and operator observation (accuracy, lag, jitter, fatigue). Tune only after evidence; do not silently raise movement budgets or disable takeover.
3. **G10 Capri integration:** introduce a local-only GESTURE status/permission UI and explicit OFF/PREARM/ARMED state, with fail-closed state on exit; do not pass webcam frames, landmarks, coordinates or desktop contents to Groq/Companion cloud.
4. **G11 gesture commands:** keep click/drag/scroll OFF until a separate human-in-the-loop permission model, OS button-release recovery and native QA exist.

**Rollback:** `checkpoint/c16-g6-3b46-217-mock-90-moves-20261126`. No force push or merge to production has been performed.

## Owner Windows QA evidence (2026-11-26)

Owner fetched and checked out `feature/c16-g7-g8-safe-pointer-foundation` and ran the documented two offline commands successfully. The curated QA runner printed **PASS for all 17 suites, total 277/277**, with camera OFF, 0 real cursor movement, and cloud OFF. This also validates the Python subprocess contention test inside the G7 suite on the owner's Windows runtime; it does **not** demonstrate locking against uncooperative third-party software or physical PC/Gesture concurrency.

The deterministic G8 benchmark printed:

| Synthetic metric | Observed |
| --- | ---: |
| Samples | 180 |
| Stationary cursor RMS jitter before smoothing | 2.58 px |
| Stationary cursor RMS jitter after smoothing | 0.34 px |
| RMS reduction | ~86.8% |
| Final lag on benchmark synthetic motion | 37 px |

The RMS gain and the 37px motion lag are **synthetic-only**. No measurements exist yet for actual webcam motion, user-perceived lag, directionality, pointing accuracy or F12 under the new smoothed executable. Prior physical evidence of 90 cursor movement actions and successful pre-arm trials pertains to the earlier `--finger-move-prearm` mode. G7+G8 native acceptance is still pending.

**Disposition:** G7 cooperative input lock and G8 adaptive filtering have passed the Windows *offline* QA gate; release to Capri UI and enabling real pointer motion remain gated by physical override acceptance. Do not silently enable smoothing or launch any camera sessions on startup.

## Owner native safety evidence — G7 CLI / unsmoothed pre-arm, 2026-11-26

Following the 277/277 offline PASS, owner ran three separately typed-consent Windows `--finger-move-prearm` sessions on the **G7-lock-enabled** branch:

| Trial | Terminal stop reason | Frames | Cursor moves | Detected hand frames | Open-hand frames | No-hand frames | Clicks | Cloud |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | `emergency_f12` | 63 | 9 | 60 | 60 | 0 | 0 | OFF |
| 2 | `manual_pointer_takeover` | 37 | 17 | 34 | 26 | 0 | 0 | OFF |
| 3 | `move_limit` | 141 | 45 | 97 | 85 | 40 | 0 | OFF |

**Interpretation:** Native F12 stop with nine preceding moves **PASS**. Observed takeover stop after 17 moves **PASS for code path**, but whether this was deliberate physical mouse intervention rather than another false positive must be confirmed by the owner; the status string does not prove input provenance. The third run reached the configured 45-move limit, confirming stop-at-limit behavior. No reported clicks, no reported cloud contact, and no frame-1 takeover in these three runs. No claims are made about continuous physical motion quality, a guaranteed absence of false positives, or simultaneous independent PC/gesture process contention.

**Acceptance:** G7 CLI real gesture session / unsmoothed prearm F12 smoke accepted. G7 interprocess contention has Windows unit-subprocess evidence only (no two independently initiated real input controllers). G8 **smoothed** CLI has not yet been physically tested. Before deploying Capri-wide integration, require observable permission and transition state, a release-safe lock contract for all desktop input endpoints, and a single operator-controlled G8 comparison trial.
