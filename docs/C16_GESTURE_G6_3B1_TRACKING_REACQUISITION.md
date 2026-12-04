> **Newer follow-up (2026-11-26):** Owner Windows G6.3B.1 **89/89 mock tests** passed, two live camera sessions delivered **45 + 44 bounded cursor moves**, zero clicks, but the second ended as `tracking_lost` with **136/136 detected_hand_frames**. G6.3B.2 fixes a likely invalid classification (`hand_too_small` was reported as loss) under **owner-QA pending** branch `feature/c16-gesture-g6-3b-2-tracking-state-audit`. [Audit and tests](C16_GESTURE_G6_3B2_TRACKING_STATE_AUDIT.md). Earlier motion QA is only a *partial* acceptance; never claim fully stable mouse control.

# C16-G6.3B.1 — Camera startup grace and tracking reacquisition fix

**Date:** 2026-11-26  
**Branch:** `feature/c16-gesture-g6-3b-1-tracking-reacquisition`  
**Diagnostic rollback:** `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126`  
**Status:** **OWNER WINDOWS 89/89 mocks PASS and TWO real camera-to-Win32 cursor runs completed**: 45 move commands / 91 frames / move_limit; 44 move commands / 136 frames / tracking_lost. Zero clicks reported. **PARTIAL live acceptance only**: tracking_lost was reported even though every captured frame was counted as detecting a hand; finger tracking quality/F12/manual stop not manually confirmed. See acceptance evidence below.

## C16-G6.3B.1 — Owner Windows live motion **partial acceptance** (2026-11-26)

Owner Windows on G6.3B.1: **37/37 pure movement tests**, **26/26 camera-cursor bridge tests**, **26/26 G6.3A regression tests** = **89/89 passed**, no failures. Two separately authorized real local webcam sessions:

- Trial A: `stopped: move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0; cloud=OFF.`
- Trial B: `stopped: tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0; cloud=OFF.`

**Interpretation:** G6.3B.1 fixed the earlier near-instant four-frame shutdown. Real MediaPipe camera input reached the native Windows movement backend and delivered 45 and 44 bounded cursor move commands, with 0 physical clicks reported. Native visual smoothness, mouse-pointer tracking quality, manual F12/takeover and global cross-process exclusivity were **not independently confirmed by owner**; do not mark those accepted. Trial B's `tracking_lost` after **136/136 recognized single-hand landmark frames** reveals a likely **classification defect** rather than literal missing hands: the runner maps `preview.kind in ("paused","blocked")` to `PixelPreview("paused", "tracking_lost")` even when G6 reports `paused: hand_too_small` for a detected but geometrically unreliable hand. This can trigger a false 1.2-second tracking-loss timeout. Exact per-frame causes were not logged, so this is code-supported diagnosis, not proof of what the model saw in that trial. **No replay or private camera imagery required**.

**Checkpoint:** `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` preserves this partially successful, still safety-limited state; separate from the earlier failed-startup checkpoint and G6.3A fully accepted move smoke. Next G6.3B.2 distinguishes true missing/ambiguous/invalid hands from valid-but-unreliable hand geometry. During any uncertain posture, movement remains frozen, F12/button/takeover remain enforced, and 12s/400-frame/45-move/120px caps stay. Real physical click remains **DISABLED**. No production Capri integration or cloud path.

---

## Evidence and root cause

Owner's Windows G6.3B original tests all passed: gate **29/29**, fake camera bridge **19/19**, G6.3A regression **26/26** (total **74/74**). However, **two** real, separately consented G6.3B `--finger-move` sessions ended identically:

```text
[C16-G6.3B] stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0; cloud=OFF.
```

Owner reported the webcam closed in under one second. The original `FingerMoveGate` counted **four consecutive missing-hand frames** and stopped even at camera startup, *before any hand had ever been detected*. This causes near-instant closure at ordinary webcam frame rates and is exactly consistent with the log. MediaPipe model startup succeeded; LiteRT/XNNPACK warnings are nonfatal in this log. This was a **tracking-policy problem**, not evidence of failing camera permissions, model installation, or real OS cursor movement.

The checkpoint above preserves the *failing* state and evidence for reproducibility; it is **not an accepted live finger-movement checkpoint**.

## Narrow behavioral fix

The same strict mouse movement policy stays in place. Only the hand-acquisition timeout is changed:

| Condition | G6.3B original | G6.3B.1 |
|---|---|---|
| Camera starts, no hand yet | Stop after 4 frames (can be under 1 second) | **Pause 3500ms** for initial hand acquisition; stop with `hand_not_found` if still absent |
| Hand detected then temporarily lost | Stop after 4 frames | **Pause and re-acquire for up to 1200ms**; stop with `tracking_lost` if it remains absent |
| First open hand after startup/loss | Previously may never occur | **Arm from current coordinate**, no cursor teleportation, then permit bounded movement on a later open-hand frame |
| Pinch / hold / partial hand | Never click | Remain stationary, counted as detected hand where applicable; does not trigger startup timeout simply because hand isn't open |
| Bad camera frame | Stop after 3 consecutive `cap.read` failures | **Unchanged** (real camera I/O failure) |
| F12 / mouse button held / takeover | Stop | **Unchanged, active during waiting and movement** |
| Session bounds | 12 seconds / 160 frames / 45 moves | 12 seconds / **400 frames** / 45 moves; max 12px/frame and 120px from start unchanged |
| Click / drag / scroll / keyboard / cloud | OFF | **Still OFF** |

The runner continues to use monotonic VIDEO timestamps. It now shows its local preview state, such as `waiting_for_hand`, `reacquiring_hand`, `first_open_frame`, or `bounded_motion`. The final terminal output adds only **aggregate integer counts** `detected_hand_frames` and `open_hand_frames` (no images, landmarks, coordinates, device names or private content).

**Important:** tracking grace prevents an early shutdown, but it does not guarantee MediaPipe actually detects the hand. If it returns `hand_not_found`, the new counts can help distinguish an absent/invalid hand from an open-pose issue without logging private camera data. Do not weaken F12, button, takeover or cursor limits in response.

## Windows owner QA — simulate first

From the repository root; preserve existing untracked files and the isolated gesture venv. Do not run `git clean`, `git reset --hard`, `git add -A` or repeat the old failing branch's physical command.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-1-tracking-reacquisition

# 37 pure offline gesture movement policy tests
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v

# 26 offline mocked camera/cursor bridge tests
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v

# Prior accepted regression suites
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v

# This does not open webcam or touch OS input:
python scripts/gesture_env_g6_1.py --verify
```

**Targets, not measured results on the new code:** G6.3B gate **37**, bridge **26**, G6.3A **26**, G6.2 **27**, G6 **26**. If any new test fails, do NOT proceed to real camera/physical pointer, report the failing test.

## Optional one-time real camera-to-cursor movement check

Only AFTER mocks pass and the owner expressly chooses to exercise the new movement-only behavior. Quit concurrent PC/Agent Desktop automation and any other cursor tool; do not test while a game or delicate input task is running. Position the Windows cursor over a harmless blank desktop area; release all mouse buttons. Keep physical F12 in reach.

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move
```

Exact new-session approval is still `IZINKAN KAMERA DAN KURSOR G6.3B`; do not type it if you do not want the real webcam and pointer activated. Present **one open hand** inside the preview within 3.5 seconds. On screen, the state should change from `waiting_for_hand` to `first_open_frame` and then possibly `bounded_motion` as the index finger moves. If lost after acquisition, `reacquiring_hand` should briefly appear; the pointer stays still and a new open-hand frame re-anchors it.

A bounded **12-second** session can stop with `session_limit`, `move_limit`, `hand_not_found`, `tracking_lost`, `user_stop`, `emergency_f12`, `manual_pointer_takeover` or other known safety status. F12 is a best-effort per-frame Win32 poll, NOT an OS-global hard-stop. Mouse movement is capped 12px/frame and ±120px from start, 45 commands max. **No clicks or keyboard inputs** are allowed.

Example output format (illustrative, not a claim of success):

```text
[C16-G6.3B] stopped: user_stop; frames=68; cursor_moves=8; detected_hand_frames=48; open_hand_frames=42; clicks=0; cloud=OFF.
```

Please share only the sanitized final line, whether the pointer followed an open hand, and whether you were able to stop using F12 / physical takeover if you tried those. No camera image, video or personal desktop capture is required.

## Scope and safety

- G6.3B.1 is a *fix on the isolated G6.3B experiment*, not a production Capri feature. **PC Control and Gesture are still only process-locally exclusive**; independent processes could conflict. Close any other PC controller before a live attempt.
- No `SendInput`, mouse button, click, drag, scroll, clipboard, file read, network, memory or model text routing was added. Camera video remains exclusively local in memory/preview.
- Capri Chat/All Chat, F9/F8/F7, avatar/radial settings, Supertonic, local Qwen and S16 synthetic-only cloud privacy remain unchanged.
- Do not mark G6.3B live acceptance until the owner's Windows logs demonstrate actual controlled cursor movements and the relevant stop behaviors.

