# C16-G24.5c — Hold-only prepress pose stability (Horns Right Hold)

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-5c-hold-prepress-stability`
**Base:** `feature/c16-g24-5b-gesture-state-cursor-feedback`
**Status:** implementation + synthetic regression committed; **new Windows automated + live camera QA PENDING**.

## Verified previous baseline (actual owner Windows log)

`Pasted text(20261128-080506).txt` confirms G24.5b:
- new feedback suite **35/35 PASS**;
- hover controls **29/29**, theme **49/49**, preview **43/43**, keyboard **36/36 PASS**;
- full offline G9 **1478/1478 PASS**;
- .NET desktop compile **SUCCESS** (one old CS0649 warning);
- desktop smoke **965/965 PASS**.
The log includes the Capri startup but **no live frame-by-frame Horns Right Hold denial trace**. These results do not prove the physical hold start/release behavior.

The owner confirmed current Horns mapping is already **Trigger OFF + Hold ON**. Do not claim it was incorrectly set or silently change mapping.

## Root-cause audit from actual code

`recognize_pose` returns `horns` only for
`(False, True, False, False, True)`. A momentarily extended thumb
becomes `ily` (`(True, True, False, False, True)`). `cursor_only`
can also appear on malformed but still present finger patterns.
Before G24.5c, `MappedGestureGate.tick` tolerates **only ONE**
short <=100ms nonaction blip *before* a mouse event; the second blip
switches pose, clears `pose_authorized`, and forces a full neutral
rearm. This can happen during the default 400ms HoldStartMs, *before
any RIGHT DOWN was sent*. It is a gate-level stability issue, not
necessarily rate limit or a bad Trigger/Hold preference.

Other legitimate reasons a right hold cannot start still exist:
missing initial Index/Open Palm rearm 150ms; valid intentional action
switch; camera hand loss; active F12/STOP; physical mouse takeover;
a completed MaxHoldMs safety cap; action quota exhaustion. None of
these should be bypassed.

## G24.5c precise bounded fix

**Only** `left_hold` and `right_hold` mappings configured
**Hold ON, Trigger OFF**, and **only before DOWN**, may tolerate:
- up to **3** *non-action* classifier blip frames (previously 1);
- each blip is at most **150ms** after the last confirmed intended
  pose frame;
- any accepted blip frame sends **NO mouse/keyboard movement or input**;
- after the original pose resumes, it must be **consistently recognized
  for another 90ms** before any Hold DOWN. HoldStartMs remains in force.
  A further blip resets this 90ms reconfirmation window.
- fourth blip, post-MaxHold lockout, longer mismatches, disabled pose, action switching,
  no-hand/Open Palm, failed input checks and all normal safety gates
  have their previous fail-closed effects.

**Important:** This is a *prepress* filter, NOT grace for an already
pressed button. Once RIGHT DOWN is sent, a single non-Horns frame
immediately attempts RIGHT UP as before. No-hand, Open Palm, F12,
STOP, session expiry, tracking gap and MaxHoldMs safety continue to
release immediately. The legacy one-blip rule is unchanged for
click/keyboard/drag/trigger/scroll mappings. No extra input permission,
repeat DOWN, external app access, camera data transfer, mic change or
rate-limit relaxation.

The existing visual state projector now maps
`mapped_pose_blip_guard` to **Hold...** rather than hiding the hint.
All five custom status texts, font/position/ON-OFF and saved mapping
JSON stay intact. This change requires **no migration or new Settings**.

## Files and automated QA

- `satou/control/gesture_mapping_gate_g193.py` — short, capped
  pre-DOWN Hold-only tolerance and post-blip confirmation.
- `satou/control/gesture_state_feedback_g245b.py` — visual state for
  protected classifier blip.
- `tests/test_c16_g245c_hold_prepress_stability.py` — **22 new tests**:
  Horns/ILY repeated small blips, first-frame reconfirm, long/fourth
  mismatch, index rearm, hand loss, Open Palm, another enabled action,
  real Hold release on shape switch, F12, physical buttons, MaxHoldMs,
  one RIGHT DOWN, max-hold lockout, trigger-only legacy rule, and left hold parity.
- `tests/test_c16_g245b_gesture_state_feedback.py` — **one new
  visual projection test**: now **36**, previously 35.
- Curated total: **1501** (1478 +22+1). Desktop smoke still **965**.

### Owner Windows commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-5c-hold-prepress-stability

# Isolated new safety QA without camera or mouse injection
python -m unittest discover -s tests -p "test_c16_g245c_hold_prepress_stability.py" -v
python -m unittest discover -s tests -p "test_c16_g245b_gesture_state_feedback.py" -v
python -m unittest discover -s tests -p "test_c16_g214_low_latency_pose_blip.py" -v

# Full safe offline QA, .NET compile and previous desktop smoke
powershell -ExecutionPolicy Bypass -File .\scripts\g24_5c_windows_acceptance.ps1
```

If local branch already exists, use `git switch feature/c16-g24-5c-hold-prepress-stability` followed by `git pull --ff-only`, not `--track`. Do NOT hard-reset/clean the user's untracked assets or backups.

**New targets (NOT yet PASS):** hold-stability **22/22**, state
feedback **36/36**, existing legacy blip **19/19**, complete curated
**1501/1501**, .NET compile SUCCESS, smoke **965/965**.
Run all before live input. The PowerShell script invokes only synthetic
unit tests and does **not** turn on the webcam or control any apps.

### Physical acceptance after automation

1. Use an empty Notepad/benign desktop app. Configure **Horns =
   Right Hold; Trigger OFF; Hold ON**, with previous
   HoldStartMs/MaxHoldMs. Don't change a known-good mapping merely
   to make the test pass. Save, STOP, then consent to a fresh START.
2. With **Index Only** selected as neutral-rearm, hold it continuously
   for >=150ms before transitioning to Horns. Hold Horns steady and
   confirm one RIGHT DOWN after HoldStartMs. Cursor feedback displays
   `Hold...` during dwell, not `Rate Limit`.
3. Move thumb slightly while forming Horns **before** Hold begins.
   Brief ILY/cursor_only noise should no longer force Rearm after
   the second short blip; it must still require a confirmed return to
   Horns before pressing. Longer/intentional shape change must rearm.
4. Once RIGHT DOWN is active, immediately switch to ILY or remove
   hand: RIGHT UP must occur without any grace. Repeat Open Palm,
   F12, STOP and maximum Hold duration safety release.
5. Confirm neither extra right-button presses nor unauthorized clicks,
   scrolls, keyboard shortcuts or gesture transitions. Verify physical
   pointer handoff remains guarded. Compare behavior with camera
   ON/HIDE/OFF and notice any new cursor jitter.
6. If unexpected Rearm persists, collect an exact **gate reason
   timeline** with Horns recognizer candidate, HoldStartMs, selected
   rearm pose and whether RIGHT DOWN was actually observed. Do not
   bypass safety without that evidence.

**G25 Final QA & Stable Checkpoint remains pending owner acceptance.**
Branch intentionally not merged automatically.
