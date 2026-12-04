# C16-G24.6b — Explicit Left Hold + Move Cursor auto-drag

**Date:** 2026-11-28 (Asia/Jakarta)
**Working branch:** `feature/c16-g24-6b-optin-left-auto-drag`
**Base:** `feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix`
**Status:** code, 28 synthetic tests, UI, acceptance script and documentation committed; **owner Windows QA + physical acceptance still PENDING**.

## Owner requirement

The owner clarified the desired single gesture is **Left Hold (Trigger OFF, Hold ON, Move cursor ON)**: hold the Windows LEFT mouse button, move the pointer to drag while maintaining the SAME hand pose, **release it at the existing Max Hold cap**, then after an editable Auto Rearm delay and another Hold Start, start a *new* left-button drag. Limit the number of additional drag starts in the same uninterrupted handshape.

G24.6a correctly disabled Auto Rearm for moving mouse holds; this owner-requested G24.6b introduces a narrow, explicit opt-in for **left_hold + MoveCursor true**, without enabling unlimited auto-drag for other actions or relying on time alone without successful original authorization.

## Settings (Capri Avatar → Gesture Mapping)

Configure the selected pose:

- **Action:** `left_hold` / Tahan klik kiri
- **Enabled:** ON
- **Trigger:** OFF
- **Hold:** ON
- **Move cursor:** ON
- **Auto Rearm:** ON, explicitly checked
- **Auto Rearm delay:** 300–5000ms (default 800ms)
- **Max repeats:** 1–5 *additional* starts (default 2)
- **Hold Start:** 20–1500ms and **Max Hold:** 500–15000ms remain separately configurable
- **Cooldown:** existing 20–2000ms and action quotas unchanged

This combination now unlocks Auto Rearm in Settings. UI prominently says **AUTO-DRAG AKTIF** and describes LEFT DOWN → movement → LEFT UP on MaxHold → quiet auto-rearm delay → HoldStart → next LEFT DOWN. One action first + two extras means **three total drag starts**, subject to stricter quota limits.

**Unsupported Auto Rearm remains blocked** for right_hold+MoveCursor, explicit action `drag`, Trigger+Hold, trigger click with MoveCursor, keyboard slots, Mic, navigation, scroll, disabled pose, unrecognized action, and any other mapping not explicitly allowlisted. The ordinary `drag` action continues to be a safe single bounded drag requiring normal rearm and is not silently changed.

C# `CapriGesturePoseMapping.CanAutoRearm` and Python immutable `_parse_row` enforce the matching allowlist; legacy JSON absent `AutoRearmEnabled` stays OFF. Changes apply only after Save → F12/STOP old gesture → fresh consented START. UI Save does not grant input permission.

## Runtime safety and exact sequence

1. Without the initial configured **neutral/rearm pose for 150ms**, the first Left Hold cannot start. Existing consent/lease/physical mouse takeover and focus protections remain.
2. Hold the mapped handshape; after existing HoldStart and settle conditions the gate issues **one LEFT DOWN**, consumes a click quota **and a drag quota**, and permits bounded index-finger pointer movement while the button is held.
3. On reaching **Max Hold**, the gate performs LEFT UP **before another cursor movement** on that frame. If release fails, the session fails closed. While waiting, the same pose cannot move the cursor or inject any button.
4. After AutoRearmDelay and only for the same continuously recognized handshape, the gate checks **both** the button-action and drag-action rolling budgets; failure cancels the repeat and demands an ordinary neutral rearm, even if quotas refill later.
5. The gate clears hold lockout for one new cycle, requiring original HoldStart and cooldown again. No cursor movement from that auto-drag pose between cycles (including the new prepress dwell). A second **LEFT DOWN** is permitted only after the real native checks pass; movement resumes on subsequent frames.
6. Stops at configured additional repeat ceiling. Continuing to hold the same shape produces no further LEFT DOWN until the user deliberately re-arms normally.

The existing **G24.5c prepress classifier noise tolerance** remains bounded. This mode **does not extend any tolerance AFTER LEFT DOWN**: hand loss, Open Palm, change to another pose/action, F12/STOP, physical takeover, invalid cursor readback and >700ms frame tracking gap immediately request release/abort as in previous safety milestones. Max Hold caps each independent drag. It never queues actions to resume after a focus change.

**Two budgets:** the initial drag and each additional auto-drag press use the normal click budget **and** the separate rolling drag budget. The drag budget may be stricter than configured max repeats (for example 4 drags per window). A full quota is never bypassed. `mapped_drag_rate_limit` and `mapped_action_rate_limit` still generate the real Rate Limit status; `mapped_auto_rearm_wait` continues showing the aesthetic `Rearm` label.

## Changed files

- `satou/control/gesture_mapping_profile_g193.py`: only explicit left_hold with MoveCursor ON and Hold-only qualifies.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: same bounded eligibility for Save/Load, default OFF.
- `apps/satou-desktop/SettingsForm.cs`: contextual opt-in UI, exact left auto-drag lifecycle warning.
- `satou/control/gesture_mapping_gate_g193.py`: movement guarded by true held state during repeats, MaxHold before motion, dual drag+click budget, strict stop/release.
- `tests/test_c16_g246_same_pose_auto_rearm.py`: update prior G24.6a test which incorrectly expected this newly authorized action to be rejected; keep explicit opt-in and right-hold exclusion checks.
- `tests/test_c16_g246b_left_auto_drag.py`: **28 synthetic-only** tests for movement, cap, release, countdown freeze, new DOWN, max count, quota, hand loss, pose switch, physical button, F12, STOP and tracking gaps.
- `apps/satou-desktop-smoke/Program.cs`: **4 new local checks** (new eligibility, saved snapshot, unsupported action/mode cases, turning Auto Rearm OFF).
- Curated G9 target: **1557/1557** (G24.6a 1529 +28). Desktop smoke target: **982/982** (G24.6a 978 +4).

## Windows operator QA — NOT YET PASSED

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-6b-optin-left-auto-drag

# Synthetic Python tests; no camera or actual mouse injection:
python -m unittest discover -s tests -p "test_c16_g246b_left_auto_drag.py" -v

# Full offline + build + desktop smoke:
powershell -ExecutionPolicy Bypass -File .\scripts\g24_6b_windows_acceptance.ps1
```

If local branch already exists, `git switch feature/c16-g24-6b-optin-left-auto-drag` and `git pull --ff-only`. Do not run `git reset --hard`, `git clean`, or remove untracked backups/assets.

**Targets (not actual Windows PASS):** auto-drag **28/28**, same-pose Auto Rearm **27/27**, state feedback **37/37**, prepress hold **22/22**, G9 curated **1557/1557**, desktop build SUCCESS, avatar smoke **982/982**.

### Manual acceptance after automated green

1. Use a harmless blank Notepad/editor with nothing selected or movable on the desktop. In Gesture Mapping select Left Hold, Trigger OFF, Hold ON, Move cursor ON: Auto Rearm should become available. Leave it OFF by default. When ON, text should say AUTO-DRAG AKTIF.
2. For visual testing set **Hold Start 250ms**, **Max Hold 1000ms** (rather than 15000ms), **Auto Rearm delay 800ms**, **Max repeats 2**. Save, STOP old session, consent to a fresh START. Keep finger movement gentle while testing; initial pointer settle may delay first press.
3. Perform 150ms configured neutral, then Left Hold pose. Verify exactly one LEFT DOWN, pointer movement while held, and LEFT UP at Max Hold before any additional movement. During 800ms waiting period pointer must not move due to this same pose. After another Hold Start, a fresh LEFT DOWN followed by movement is permitted, at most twice.
4. Test release immediately upon hand loss, Open Palm, deliberate other gesture, F12, STOP, physical mouse takeover, focus changes, failed release and camera tracking gap >700ms. Never allow a stuck mouse button.
5. Set repeat limit larger than drag quota; verify real `Rate Limit` rejection stops the sequence. Verify a later quota refill does not silently resume drag.
6. Turn Auto Rearm OFF again: ordinary single Left Hold+MoveCursor continues working; old mappings remain unchanged. Confirm Mic Hold/Release, keyboard slots, preview HIDE/OFF and the Night City/Dock UI remain unaffected.

If a Windows test fails, share the exact traceback and do not mark this milestone complete. **G25 Final QA & Stable Checkpoint remains blocked** until automated AND real-device acceptance.
