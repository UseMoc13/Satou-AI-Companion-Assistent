> **Important current status (2026-11-26):** Two real G6.3B trials stopped after four missing-hand frames with zero cursor movement. This branch's older four-frame policy is superseded by the **experimental, owner-QA-pending G6.3B.1 tracking acquisition/reacquisition fix**. [Read G6.3B.1 guide](C16_GESTURE_G6_3B1_TRACKING_REACQUISITION.md). Do not count the older trials as live gesture-control acceptance.

# C16 Gesture G6.3B — Explicit finger-controlled Windows cursor (MOVE ONLY)

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-3b-finger-move-gated`
**Accepted parent:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`
**Status:** Owner Windows **74/74 mocked tests passed** (29 new gate, 19 new bridge, 26 G6.3A). However **two live G6.3B sessions FAILED the acceptance goal**: `stopped: tracking_lost; frames=4; cursor_moves=0`. Early startup four-frame missing-hand cutoff diagnosed; owner saw camera close in under a second. No physical finger-driven movement accepted. See audit below and recovery branch.

## C16-G6.3B — Owner Windows early-tracking shutdown audit (2026-11-26)

Owner executed G6.3B **29/29 pure gate tests**, **19/19 fake MediaPipe camera/Win32 tests**, G6.3A **26/26 regressions**, all **74/74 passed**. Environment probe printed `dependencies_ready=true; model_present=true` (Python 3.12 64-bit). Two separate, explicitly approved **real camera + cursor** sessions initialized MediaPipe CPU/XNNPACK and then immediately ended:

```text
[C16-G6.3B] stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0; cloud=OFF.
```

Owner observed webcam appearing and closing in under a second. **This is NOT live finger-controlled cursor acceptance.** The exact safety trigger is the G6.3B gate's `MAX_LOST_FRAMES=4`, counted for **all** missing hand detections, including the very first four camera frames before any hand has ever been acquired. At camera startup, this four-frame rule is too aggressive even when media capture and model initialization work. The G6.1 independent camera preview had previously processed 400 frames with one pinch preview, so a model-installation failure is not supported by the evidence. LiteRT warnings are not deterministically fatal; exact hand detection data was not collected and should not be assumed.

**Next fix:** distinguish initial hand acquisition grace from post-acquisition tracking loss, use monotonic-duration thresholds instead of four frames, keep cursor motion frozen while waiting/reacquiring, reset movement anchor on reentry, retain F12/physical-button/manual-takeover checks, hard 12-second session and bounded OS movement. Diagnostic snapshot checkpoint: `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126` (failure **preservation**, not accepted live QA). New experimental branch `feature/c16-gesture-g6-3b-1-tracking-reacquisition` gets fix + tests. **No automatic retries or real re-tests by assistant.**

---

## Owner evidence accepted before this stage

Owner G6.3A Windows reported **26/26 G6.3A**, **27/27 G6.2**, **26/26 G6** tests (79/79) and one separately consented real Win32 `--move-smoke` command returned `completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF`. Its F12/manual takeover checks were proven via mocks, not separately physically exercised. G6.1 had already successfully processed **400 real webcam frames / 1 click preview** through local MediaPipe, with no OS click. This evidence supports proceeding to a *limited* camera-to-cursor movement experiment, NOT arbitrary desktop control or clicking.

## Architecture and limitations

```text
One-time CLI consent (exact phrase)
      |
Local MediaPipe VIDEO camera (G6.1, index 0)
      |
GestureIntentPreview (G6) - 21 landmarks; one hand
      |
Only open-hand (kind=move_preview, reason=open)
      |       pinch/hold/half-pinch/lost hand -> NO MOVE
G6.2 map_pointer_preview (virtual desktop bounds)
      |
G6.3B FingerMoveGate (no OS dependencies)
      |    active GESTURE lease, F12, mouse-button guard
      |    manual takeover check, per-frame & total limits
      |
G6.3A WindowsCursor.SetCursorPos (MOVEMENT ONLY)
```

New code:

- `satou/control/gesture_finger_move_gate_g6_3b.py`: pure local motion gate. No camera, Win32 calls, click, mouse key injection, network or personal data. Requires GESTURE-only `ExclusiveControl` lease on every frame; OFF/PC/pending/revoked lease fails closed.
- `satou/control/gesture_finger_cursor_g6_3b.py`: optional local camera + native cursor bridge. **No activity upon module import/startup**, exact CLI flag `--finger-move`, and exact typed approval **`IZINKAN KAMERA DAN KURSOR G6.3B`** before camera or Win32 access. The camera model must already be present locally in ignored `workspace/models/hand_landmarker.task`; no download/installation by this module.
- **Bounds:** total **12 seconds** or **160 camera frames**, whichever occurs first; at most **45** real cursor movements; per-frame movement capped to **12 px per axis**, cumulative cursor movement restricted to **±120 px from its starting point**. The first observed open-hand frame *arms* motion but does not reposition the mouse, preventing a large cursor jump.
- **Physical stop:** F12 is polled each frame and again directly before a mouse operation. ESC/Q/window close stop the OpenCV preview. Manual pointer displacement beyond 6 pixels from the expected position triggers stop **without repositioning the cursor**. Holding any primary mouse button triggers stop before movement, protecting against unintended dragging. When tracking is lost for four frames, stop. Long frame gap (>700ms) cancels the anchor; user must re-present an open hand. These are best-effort, frame-loop checks, NOT a kernel-level real-time emergency stop.
- **Pinch does NOT click.** The G6 click preview / G6.2 `pinch_candidate`, partial pinch and hold events are all suppressed from the movement path. No `SendInput`, `mouse_event`, OS button down/up, keyboard injection, scroll, text or window automation calls exist in these modules.
- Local OpenCV window displays **REAL CURSOR MOVE - NO CLICKS**, stop instructions and a summary of whether the motion gate is armed/moved/paused. Frames remain in local RAM/preview; no captures stored, screenshots made, private window data read or external network/cloud request made. CLI returns **reason + frame/move counts only**, no pixel positions or landmarks.
- **Exclusivity limitation:** the controller is process-local. No machine-wide lock is shared with G5 Agent Desktop or other automation services; a concurrent external PC control program could still interfere. **You must manually close all other PC/gesture input controllers for the optional live trial.** True machine-wide engine ownership remains a G7 requirement.

## Mock testing first — no camera, mouse or dependency installation

Existing untracked files (`.env.backup`, `benchmarks/`, audio manifests, `workspace/`, downloaded model and gesture venv) MUST NOT be deleted or overwritten. Never `git clean`, `git reset --hard`, or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-finger-move-gated

# New 29 pure gate tests
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v

# New 19 fake webcam + fake OS cursor tests
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v

# Previous accepted regressions
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

**Mock targets, not already verified on owner's Windows:** 29 + 19 new tests, and 26 G6.3A, 27 G6.2, 26 G6 regressions. All new tests inject fake camera/model/Win32 cursor and never manipulate the actual OS pointer.

## Optional one-time finger-to-cursor LIVE trial — requires separate approval

**Only if all mock tests pass and you explicitly choose to test real cursor motion.**

1. Run from repository root with the already established *isolated* Python 3.12 gesture environment, **not** primary Satou's Python. No new `pip install` or model download is necessary.
2. Close any Agent Desktop/PC Control automation, other cursor controllers, and camera applications. Keep the pointer in an empty safe desktop area. Release all mouse buttons; don't operate a game or important drag-sensitive workflow during this brief trial.
3. The optional live command is:

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
python scripts/gesture_env_g6_1.py --verify
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move
```

4. Review the warnings. Only the exact input `IZINKAN KAMERA DAN KURSOR G6.3B` grants **one** camera + movement session. Extra spaces or any alternative text cancel before device access.
5. Present a single **open hand** to the camera, then gently move your index finger. The cursor should move only in a small bounded area. **Do not pinch during this test**; pinching is purposely inert. Press **F12**, ESC/Q (with preview focused), or move the mouse physically to stop. Auto stop after 12 seconds, 160 frames, 45 movement commands or four lost-hand frames.
6. The CLI returns e.g. `[C16-G6.3B] stopped: session_limit; frames=...; cursor_moves=...; clicks=0; cloud=OFF.`. A `manual_pointer_takeover`, `emergency_f12` or `tracking_lost` stop may also be expected. **No button click** may be performed.

Share **only** final sanitized status, whether the mouse actually followed a visible hand movement, and whether F12/manual takeover worked. Do not provide raw webcam frames, windows, coordinates, or private model/session logs. If a safety check fails, stop testing and report the failure, without disabling protections or re-running in a different privilege context.

**Relevant package context:** prior owner venv installed both `opencv-python` and `opencv-contrib-python` which share `cv2`; the G6.1 preview already ran. Future cleanup should be optional and confined to isolated gesture venv. Do not change primary Satou packages solely for this experiment.

## Acceptance gates

Only after Windows mock tests AND separate physical results may G6.3B be checkpointed as a real movement-only gesture capability. F12, manual takeover, camera-loss and exact user consent should be manually evaluated before production integration. If hardware behavior is awkward, adjust thresholds/interaction design without turning on clicking.

**No Capri runtime wiring yet.** Chat/All Chat, F9/F8/F7 mic, avatar, Supertonic, memory, the Agent Desktop checkpoint and S16 synthetic-only Groq privacy guard remain unchanged. G6.4 click control and G7 global PC/Gesture mode manager are **not implemented** in this stage.
