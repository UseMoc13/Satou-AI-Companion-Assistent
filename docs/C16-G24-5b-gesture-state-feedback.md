# C16-G24.5b — Gesture State Cursor Feedback (cosmetic only)

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-5b-gesture-state-cursor-feedback`
**Base:** `feature/c16-g24-5a1-hover-hitbox-init-fix`
**Status:** Code/test/docs committed; **owner Windows QA + physical acceptance PENDING**.

## Actual previous owner evidence

Owner log `Pasted text(20261128-074408).txt` verified:
- Focused G24.5a hover **29/29 PASS**; Night City/Dock camera themes **49/49 PASS**, preview G24.3 **43/43 PASS**, G24.2 keyboard **36/36 PASS**.
- Full offline gesture G9 **1443/1443 PASS**, camera OFF/cursor moves 0/cloud OFF.
- Desktop build **SUCCESS**, one pre-existing `CS0649` warning.
- Avatar smoke **953/953 PASS**.
- Actual camera/mic/hover/cursor overlay are **manual-only** and were not proven by synthetic output.

In owner's real `20261128-0741-27.1229265.mp4` (~58.5s), Horns was mapped to Click while index_only moved the pointer. Multiple observations show **Gate=rearm** and **Gate=dwell** despite Horns being visible. `Rate C30/5s D6/30s S100/60s` was a configured budget, **not** evidence of attempted rate denial. A `HANDOFF physical_displacement` status near the end is also a separate input-safety state. Thus the earlier `TRUE_RATE_DENIAL`-only Cooldown bubble could not explain most noninput pauses.

The owner's goal is **aesthetic feedback beside the pointer whenever the selected gesture is waiting/not currently injecting**, not a change in rate limits or injected cursor motion.

## Implementation

### Precise, bounded status tokens (Python owner loop)

New pure module `satou/control/gesture_state_feedback_g245b.py` projects *existing* `MappedGestureGate.tick` reasons into fixed cosmetic state IDs; it does not authorize any input:

| State ID | Reason example | Default display |
|---|---|---|
| `rearm` | `mapped_requires_neutral`, `mapped_requires_new_neutral`, navigation rearm, hold safety limit | `Rearm` |
| `hold` | `mapped_pose_dwell`, `mapped_action_dwell`, `mapped_keyboard_dwell`, settle/scroll dwell | `Hold...` |
| `cooldown` | `mapped_cooldown` specifically | `Cooldown` |
| `rate` | `mapped_action_rate_limit`, `mapped_drag_rate_limit`, `mapped_scroll_rate_limit` after **real denied attempt** | `Rate Limit` |
| `handoff` | verified pointer handoff/suppression, cursor output blocked/constrained | `Handoff` |
| `clear` | active cursor move, successful input, Open Palm idle, no hand, disabled/other | hide indicator |

**Horns after click is normally `rearm`, not `rate`.** A brief pose-dwell can produce `hold` only if it lasts long enough, which prevents constant flicker.

Only exact `[C16-G245B] state=<one of six IDs>` markers leave Python; no pose data, user text, screen coordinates, raw native error, app name, files, camera frame, mic data, or window title. A state becomes visible after 180ms of consistent noninput (real rate denial immediate). One repeated reminder is emitted at most every 900ms. `clear` is immediate and avoids stuck labels. Works whether camera preview mode is ON/HIDE/OFF; requires existing explicit approved session and mapping. No new CLI token or permission introduced.

### Capri WinForms overlay and Settings

Existing `CapriGestureCursorFeedback` remains click-through/no-activate, layered, pointer-following read-only, adaptive around monitor edges, and stops on F12/STOP. Instead of RATE only, it now displays five **independently editable** labels using the existing font theme, direction and ON/OFF:

- `CursorFeedbackRearmText` = **Rearm**
- `CursorFeedbackHoldText` = **Hold...**
- `CursorFeedbackText` = **Cooldown** (existing G24.5 custom value preserved)
- `CursorFeedbackRateText` = **Rate Limit**
- `CursorFeedbackHandoffText` = **Handoff**

Each text validates the pre-existing 1–24 printable character policy; invalid state labels cannot be saved. Missing fields migrate **in memory only** with safe defaults, leaving existing user JSON, Night City/Dock theme, rate settings, mappings, voice and mic preferences untouched.

Displayed status is held for approximately 1.1s after the last valid repeated cue, is replaced on a new cue, and clears as soon as actual action/move resumes. Real quota-denial label takes priority for ~1.8s to remain readable even if the gate changes to rearm on the next frame. This is purely appearance, never a timer that blocks input.

Settings > Capri Avatar > Gesture Control now shows **CURSOR FEEDBACK // GESTURE STATE**, custom text boxes for all five states, and a visual-only test selector (Cooldown, Rearm, Hold, Rate Limit, Handoff). `TEST TEXT DI KURSOR · VISUAL SAJA` displays selected text without opening camera, modifying gate, consuming rate quotas, moving the cursor, or sending any OS keys. User can continue using AUTO/top/bottom/left/right, font theme and ON/OFF.

The old `[C16-G224] TRUE_RATE_DENIAL` remains the only source for the existing detailed numeric `BLOCKED CLICK/NAV` diagnostic; no false quota claims arise from rearm/dwell/handoff. Both new and old status parsers accept **fixed constant tokens only**, and only when the currently managed Python process corresponds to the approved mapped session.

## Safety invariants

**No changes** to mapped gate authorization, native mouse/keyboard injection, rate quotas, click routing, scroll, movement smoothing, physical mouse takeover rules, Open Palm/selected neutral 150ms rearm, mic Hold/Release, F12 or voice/LLM privacy boundaries. No new camera access or background monitoring. Camera-preview hover controls from G24.5a1 remain unchanged.

## Owner Windows test instructions (NEW / not yet validated)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-5b-gesture-state-cursor-feedback

# Offline, no camera/mouse movement/keys:
python -m unittest discover -s tests -p "test_c16_g245b_gesture_state_feedback.py" -v

# Full Windows acceptance:
powershell -ExecutionPolicy Bypass -File .\scripts\g24_5b_windows_acceptance.ps1
```

If the local branch already exists, use `git switch feature/c16-g24-5b-gesture-state-cursor-feedback` then `git pull --ff-only`. Never run `git reset --hard` or `git clean` on owner content.

**New targets only, not yet observed PASS:** State feedback suite **35/35**, previous hover **29/29**, themes **49/49**, G24.3 **43/43**, G24.2 **36/36**, G19.3 **27/27**, G9 **1478/1478**, desktop build **SUCCESS**, avatar smoke **965/965**.

## Physical visual acceptance

1. Launch Capri normally; visit Gesture Control > Cursor Feedback. Set ON, leave default texts, font Night City, position Auto. Change preview selector through five choices; each click of **TEST TEXT DI KURSOR · VISUAL SAJA** should display its own label near real cursor, then hide without stealing keyboard/mouse focus.
2. Change each text (e.g. `Siap Lagi`, `Tahan...`, `Jeda`, `Batas!`, `Kembali`), save, restart Capri. Settings should retain values. Select terminal font and test left/right/auto near monitor edges. Turn OFF and confirm no text displayed (even in visual test).
3. Start an explicitly consented gesture session with Horns=Click and index_only=Cursor Move. Click once by Horns then hold Horns: **Rearm** should display while repeat click is disallowed. Return to the configured neutral/rearm pose for ~150ms, then use Horns again to verify click and that prior waiting text disappears when action becomes active.
4. Brief held pose requiring stability may show **Hold...**, and only an actual `mapped_cooldown` condition shows **Cooldown**. Never mislabel `rearm` as a quota denial. When user moves mouse physically, **Handoff** may appear while the gesture gate intentionally suppresses input.
5. For true quota denial, use a harmless mapped action with operator-selected limited budget and normal neutral rearm between attempts, while checking **BLOCKED CLICK/NAV** in Settings. **Rate Limit** should display only on real gate rejection; changing labels never bypasses the quota.
6. Test camera preview ON/HIDE/OFF, borderless hover Minimize/Maximize/Close, F12, microphone Hold/Release, and Notepad click/scroll/keyboard. Watch whether repeated state updates or the overlay cause cursor jitter. If any owner-dependent visual test fails, keep G25 pending.

G25 Final QA & Stable Checkpoint is the only release milestone after this G24.5b acceptance. Do not merge automatically.
