# C16-G24.6c — Move cursor only after Hold DOWN

**Date:** 2026-11-28, Asia/Jakarta
**Branch:** `feature/c16-g24-6c-hold-first-cursor-motion`
**Base:** `feature/c16-g24-6b-optin-left-auto-drag`
**Status:** Code and QA committed. **Windows owner QA + real-device acceptance PENDING**.

## Why the owner found Hold hard to trigger

The user observed that **Left Hold with Move Cursor ON** often failed to enter Hold when they moved their hand. Source audit confirmed the current order in `MappedGestureGate.tick` for a moving mouse pose:

1. call `_move(index_tip, timestamp)` before trying the Hold action;
2. if a move was just accepted and `timestamp-last_motion_ts < HOVER_SETTLE_MS`, return `mapped_hover_settle` (waiting);
3. only after the pose has settled can the ordinary HoldStartMs and guarded `LEFT DOWN` run.

Thus **moving is not required to initiate Hold**. In the old movement mode, continuous movement can keep extending the prepress settle window so LEFT DOWN never starts. This also explains why a fast HoldStartMs (such as 30ms) does not guarantee immediate pressing.

## New user choice (per mapped pose)

Settings → Capri Avatar → Gesture Mapping → selected pose → Move cursor:

- Keep **Move cursor ON** and **Hold ON, Trigger OFF** on a left/right hold or existing Drag.
- New checkbox **“Kursor bergerak hanya SETELAH Hold aktif”**.
- **OFF (legacy/default):** move cursor can start before Hold; prepress `hover_settle` remains.
- **ON (new):** keep cursor position fixed during HoldStart and before actual success of the native LEFT/RIGHT DOWN; *then* allow bounded pointer movement while mouse button really is held. The first post-DOWN frame initializes the motion anchor without jumping.
- If **Auto Rearm ON** for Left Hold, keep cursor fixed across MaxHold release, delay and the next HoldStart. Movement resumes only after the next successful DOWN. If OFF, old single Hold remains unchanged except for this chosen movement timing.

The checkbox is enabled only if the pose is Enabled, Move cursor ON, Hold ON, Trigger OFF, and action is `left_hold`, `right_hold` or `drag`. Other actions and invalid modes cannot set the flag in Python or C#. The flag is independent of Auto Rearm; it works without automatic repeated input. Legacy JSON missing the flag defaults false and is not rewritten just by loading.

No new gesture or permission, no new background camera use, and no change to the local per-pose Auto Rearm delay/repeat quotas. Saving applies after **STOP and fresh consented START**.

## Runtime implementation

Add `CursorMoveWhileHoldingOnly` (bool, default false) to C# `CapriGesturePoseMapping`, strict Python `ROW_KEYS` and immutable `PoseRule`. The allowlist for the true value is intentionally narrow and identical.

When enabled:
- Skip `_move` while `hold_button is None`; keep validating the candidate input landmark.
- Skip `HOVER_SETTLE_MS` only for this new Hold-first setting, so a moving index finger cannot endlessly postpone HoldStart.
- Press through existing guarded `button_route`, authorization, physical pointer takeover check, action/click/drag quotas and per-pose cooldown.
- Reset the motion integrator **only on successful DOWN** so prior hand movements cannot become a sudden cursor jump.
- While button actually held, permit the usual bounded/smoothed `_move` on subsequent frames. Before release at MaxHold, do not inject one more cursor move; release first, and do not permit movement after LEFT/RIGHT UP.
- Existing Auto Rearm G24.6b works unchanged: only the explicit Left Hold+MoveCursor opt-in may repeat drag, with successful UP, delay, next HoldStart and both rolling quotas.
- No-hand, Open Palm, deliberate other pose, F12, STOP, native release failure, physical pointer takeover and >700ms tracking gap still release/cancel immediately.

No changes to Mic Hold/Release, keyboard slots, cloud/local assistant tool privacy, camera preview or Night City theme.

## Files

- `satou/control/gesture_mapping_profile_g193.py`: strict new bool and default-OFF migration.
- `satou/control/gesture_mapping_gate_g193.py`: Hold-before-Move logic and release-before-move cap behavior.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: saved setting, shared eligibility check and validation.
- `apps/satou-desktop/SettingsForm.cs`: visible checkbox and per-pose field capture/load, contextual preview.
- `tests/test_c16_g246c_hold_first_cursor_motion.py`: **30** deterministic synthetic tests including old/new behavior, prepress jitter, landmark anchor reset, no motion during dwell/Auto Rearm, quota, stop/release and migration.
- `apps/satou-desktop-smoke/Program.cs`: **7** additional local settings/JSON validation checks.
- Curated Python target: **1587/1587** (prior 1557+30), smoke target: **989/989** (prior 982+7).
- `scripts/g24_6c_windows_acceptance.ps1`: safe full acceptance runner.

## Windows owner verification (NOT yet actual PASS)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-6c-hold-first-cursor-motion

# No live input, webcam or cloud:
python -m unittest discover -s tests -p "test_c16_g246c_hold_first_cursor_motion.py" -v

# Full synthetic, .NET build, desktop smoke:
powershell -ExecutionPolicy Bypass -File .\scripts\g24_6c_windows_acceptance.ps1
```

For an existing local branch switch normally and `git pull --ff-only`. Do not run `git clean` or `git reset --hard` on local owner content.

**Expected, not observed PASS:** new hold-first suite **30/30**, Auto Drag previous **28/28**, prior Auto Rearm **27/27**, curated G9 **1587/1587**, desktop build SUCCESS, avatar smoke **989/989**.

### Real pointer acceptance (must be owner-tested)

1. Configure a harmless pose with `Tahan klik kiri`, Enabled ON, Trigger OFF, Hold ON, Move cursor ON; **new box ON**. For first test set **Hold Start 250ms**, Max Hold **1000ms**. Save, STOP, and approve a new START.
2. Index Only/Open Palm 150ms rearm. Form the Hold pose, move the index finger lightly **before LEFT DOWN**: pointer must stay still, while the gate should still start the Hold after HoldStart (unless some other real safety guard blocks it). Then move finger **after LEFT DOWN**: pointer must move while click remains held.
3. Verify the first frame after DOWN does not suddenly jump the cursor to accumulated prepress motion. At Max Hold, LEFT UP occurs before any extra movement frame. Holding an unchanged pose without Auto Rearm does not retrigger.
4. Enable Auto Rearm explicitly, delay 800ms, max repeats 2. Validate LEFT DOWN + movement → LEFT UP → stationary cursor during countdown and fresh HoldStart → new LEFT DOWN + movement, subject to dual click/drag rolling quotas. Stop at max repeats.
5. Check missing hand, Open Palm, new pose, F12 and STOP while held: immediate LEFT UP. Check >700ms camera gap and physical mouse takeover. No stuck button permitted.
6. Compare old checkbox OFF: cursor can move before Hold and may show `mapped_hover_settle` when moving quickly. Test other poses and Mic/keyboard unchanged.
7. If Hold still fails, record gate reason including `mapped_pose_dwell`, `mapped_auto_rearm_wait`, `mapped_requires_neutral`, `mapped_action_rate_limit`, `manual_pointer_takeover`, and whether the button DOWN ever occurred. Do not weaken input authorization without evidence.

G25 Final QA & Stable Checkpoint only after owner Windows PASS and physical acceptance. No auto-merge.
