# C16-G24.6 — Opt-in same-pose Auto Rearm with bounded repeats

**Date:** 2026-11-28 (Asia/Jakarta)
**Working branch:** `feature/c16-g24-6-optin-same-pose-auto-rearm`
**Base:** `feature/c16-g24-5c-hold-prepress-stability`
**Status:** source + synthetic tests + docs committed; **owner Windows QA and live input acceptance PENDING**. Do not merge or treat synthetic targets as PASS.

## Why this is a separate opt-in

The owner already uses Horns (\uD83E\uDD18) as **Right Hold, Trigger OFF, Hold ON**. G24.5c reduced accidental PRE-DOWN rearm from finger misclassification, but an already completed click or an auto-released MaxHold segment still normally requires explicit Index Only/Open Palm neutral before another action. The owner now asks whether the SAME held handshape could execute again after a configurable number of milliseconds, and repeat at most an editable number of times.

**G24.6 does exactly that, but only AFTER a real successful action**. It never bypasses initial neutral authorization, recovers from lost hand without neutral, resumes action after takeover, or automatically retries an injection error. A failed/not-yet-authorized Horns does NOT become authorized just because a timer expires.

## Per-pose settings (Gesture Mapping)

Three new optional properties are appended in the existing **schema v1** per-pose rows:

| Field | Default | Bounds | Meaning |
|---|---|---|---|
| `AutoRearmEnabled` | `false` (OFF) | boolean | Explicitly opt into same-pose repetition |
| `AutoRearmDelayMs` | `800` | 300–5000 ms | Wait after successful click or after automatic release at MaxHold |
| `AutoRearmMaxRepeats` | `2` | 1–5 | Number of **additional** actions after the initial successful input |

Settings > Capri Avatar > Gesture Mapping > choose specific pose > Auto Rearm, delay (ms), repeat limit. Save, STOP existing session and explicitly consent to new START. The UI disables Auto Rearm for ineligible action/mode configurations and shows its values in the local preview.

**Only these single-mode mouse actions are supported:**
- `left_click` / `right_click`, **Trigger ON, Hold OFF, Move Cursor OFF**;
- `left_hold` / `right_hold`, **Trigger OFF, Hold ON, Move Cursor OFF**.

Never auto-repeat Drag, Scroll, middle click, Browser Forward/Backward, Keyboard Slot 1–5, Mic, Open Palm, cursor move, a Trigger+Hold combination, disabled mapping or any unrecognized action. Both Python `_parse_row` and C# `CapriGesturePoseMapping.Valid` enforce the same strict allowlist. Old JSON missing new fields remains OFF in memory without overwriting any user's existing saved mapping.

## Exact runtime semantics (\uD83E\uDD18 Right Hold example)

1. Initial **Index Only or Open Palm 150 ms** rearm is still mandatory.
2. Hold Horns until configured `HoldStartMs`; the gate performs one `RIGHT DOWN` after normal quota, cooldown, owner lease and physical takeover checks.
3. While right button is down, the new timer does **NOT** execute and no extra DOWN may be injected.
4. On reaching existing `MaxHoldMs` (max 15s hard safety cap), gate performs `RIGHT UP` immediately and enters Hold lockout.
5. With **exactly the same continuous Horns pose**, and only if Auto Rearm is opted in and additional repeats remain, wait `AutoRearmDelayMs`. The rate budget must still permit another action.
6. A new cycle starts with normal `HoldStartMs` (or normal `TriggerMs` for click); the normal input backend rechecks all safety guards before another DOWN/Click.
7. After N additional successful starts (N = configured repeat limit) it stays in Rearm until a fresh Index Only / Open Palm 150ms neutral, or STOP. Every successful hold is independently capped by `MaxHoldMs`.

The timer does **not** restart following an accidental Horns→ILY→Horns *if that change revoked authorization*, hand loss, Open Palm, disabled pose, session expiration, rate rejection, F12/Stop, loss of exclusive input lease, physical pointer takeover or native injection failure. No queue of pending actions survives those cases. A rate budget failure at the would-be repeat deadline fails closed and requires normal neutral; later quota refill cannot silently trigger another action.

**Example:** Auto Rearm ON, delay 800ms, max repeats 2, HoldStart 250ms, MaxHold 1000ms:
- Initial neutral → Horns 250ms → RIGHT DOWN;
- At MaxHold (1000ms later) → RIGHT UP;
- 800ms wait with Horns continuous → HoldStart 250ms → second RIGHT DOWN;
- Same process once more → third and final RIGHT DOWN;
- Final release → manual neutral required, no endless loop.

This is 1 initial + 2 extra, not 2 total. Delay runs after **UP**, and HoldStart is a separate dwell. The configured per-pose `CooldownMs` and existing button-action quotas apply unchanged.

## Cursor status and safety

`mapped_auto_rearm_wait` is projected as **Rearm** in G24.5b's cosmetic cursor status, not a false `Rate Limit`. The gate's fixed local action hint can report remaining milliseconds and `current/max` repetitions. Text is display-only and doesn't authorize input.

Existing G24.5c prepress limited blip protection remains; this new setting cannot keep a button pressed across a pose change. Once an OS button is held, **any real non-Horns pose, Open Palm, hand loss, F12/STOP, physical takeover or max duration still attempts immediate UP**. The first action still must be explicitly authorized by current consent + normal 150ms neutral. No AI, personal files, screen capture, cloud, or new OS privileges are involved.

## Source and QA

- `satou/control/gesture_mapping_profile_g193.py`: strict new row fields and default OFF, same allowlist.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: save, load, strict validations, legacy default OFF.
- `apps/satou-desktop/SettingsForm.cs`: ON/OFF, delay, max repeats per pose, disabled on unsupported mappings.
- `satou/control/gesture_mapping_gate_g193.py`: timers only after real successful click or safe MaxHold release, recheck quota and normal dwell, stop at N.
- `satou/control/gesture_state_feedback_g245b.py`: waiting state visibly Rearm.
- `tests/test_c16_g246_same_pose_auto_rearm.py`: **24 new synthetic** tests for hold/right/left-click, max counts, delay, safety and schema.
- `tests/test_c16_g245b_gesture_state_feedback.py`: **37/37** target, 1 new test for auto-rearm visual projection.
- `apps/satou-desktop-smoke/Program.cs`: **12 additional** local preference/JSON/migration assertions.

New curated Python **1526/1526** target (G24.5c 1501 + 24 + 1). Desktop smoke **977/977** target (prior 965 + 12). Build and tests are **NOT yet Windows-verified after G24.6**.

### Owner Windows commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-6-optin-same-pose-auto-rearm

# No camera and no native mouse injection:
python -m unittest discover -s tests -p "test_c16_g246_same_pose_auto_rearm.py" -v
python -m unittest discover -s tests -p "test_c16_g245b_gesture_state_feedback.py" -v

# Full offline Python + desktop build + smoke
powershell -ExecutionPolicy Bypass -File .\scripts\g24_6_windows_acceptance.ps1
```

If branch already exists, `git switch feature/c16-g24-6-optin-same-pose-auto-rearm` and `git pull --ff-only`. Preserve all user backups/untracked files; no git reset/clean.

### Physical acceptance after automated green

1. Start with Auto Rearm **OFF**: Horns Right Hold should still require the usual neutral after its max-hold release. No unsolicited automatic RIGHT DOWN.
2. In Gesture Mapping choose Horns / Right Hold / Trigger OFF / Hold ON / Move Cursor OFF. Enable Auto Rearm, delay **800 ms**, max repeats **2**, and choose a short safe MaxHold for testing (e.g. 1000 ms). Save, F12/STOP, consent again.
3. In a harmless empty Notepad window: hold selected Index Only 150ms then form Horns. Observe RIGHT DOWN, RIGHT UP at MaxHold; after delay + HoldStart, RIGHT DOWN again. Do not expect a re-press while the first hold remains active.
4. Confirm third cycle is final; still holding Horns must NOT cause fourth DOWN. Return to Index Only 150ms to start a fresh explicitly authorized sequence.
5. Test Open Palm, lost hand, deliberate ILY, physical mouse movement/press, F12/STOP during the countdown: no further mouse input; if a button is held it releases as before.
6. Exhaust rate quota in a harmless app: no pending repeat should fire silently once quota refills.
7. Test HIDE/OFF camera preview, Night City/Dock hover, cursor state text, Mic Hold/Release, keyboard presets and other gestures unchanged. Watch any increased cursor jitter or unexpected popup.

G25 Final QA & Stable Checkpoint remains pending **owner automated + physical acceptance**. Do not auto-merge or claim a stable release solely from synthetic tests.
