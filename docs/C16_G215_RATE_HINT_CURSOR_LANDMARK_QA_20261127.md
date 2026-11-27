# C16-G21.5 — Accurate rearm/rate hints + selectable fixed cursor landmark

**Date:** 2026-11-27 Asia/Jakarta  
**Working branch:** `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency`  
**Parent verified baseline:** `feature/c16-g21-4-trigger-hold-20ms-pose-reliability`  
**BACKUP WAS COMMITTED BEFORE CODE CHANGES:** [C16_G215_PREUPDATE_BACKUP_20261127.md](C16_G215_PREUPDATE_BACKUP_20261127.md), commit `d50d3f14bc808f55e1539ac698382a88932ec06c`.

> **Windows QA PENDING; all new figures below are TARGETS.** User's prior G21.4 log (Pasted text 20261127-110709) proves focused **19/19 PASS**, curated G9 **897/897 PASS**, .NET desktop build SUCCESS (historical CS0649), desktop smoke **818/0 PASS**, Capri Full F9 Voice ready. None of these counts was run yet on G21.5.

## New real-world user findings
1. Shaka, thumb-index-middle and index-middle-ring visually recognized but the screen shows **"OPEN PALM then retry after limit"**. The old UI used this line for both `mapped_requires_neutral` (not a quota!) and real rate exhaustion, so it was misleading. It did **not** prove actual rate exhaustion. Retain real rate limits.
2. Cursor sometimes shifts when opening/closing other fingers. Old mapped cursor-only route sampled **landmark 9 (palm/MCP)** whereas mapped moving-action route sampled **8 (index tip)**, an inconsistent reference. G14 fallback also used palm for free movement, index tip for action.
3. Follow-up explicit request: **make cursor landmark selectable in Capri Settings for safety**, with index tip default and no automatic swaps when the finger pose changes.

## Implemented changes

| File | Change |
|---|---|
| `satou/control/gesture_mapping_gate_g193.py` | Fixed-vocabulary `action_hint(reason, now_ms)` now says rearm **without** mislabeling it as rate limit; actual quota statuses show remaining seconds + need for Open Palm. `rate_status(now_ms, pose)` respects current enabled action kind. Both mapped cursor move and mapped action with `MoveCursor` sample the **same selected landmark**. Existing smooth deadzone retained |
| `satou/control/gesture_runtime_g14.py` | Preview calls the accurate rate/hint methods and removes misleading generic `OPEN PALM then retry after limit`. Accepts new 14-field session tuning + optional immutable mapping suffix (16 arguments); older grammars remain recognized |
| `satou/control/gesture_three_modes_g14.py` | Cursor anchor selected once from tuning (or default 8 for legacy). G14 free move/action use it consistently; scrolling still takes palm landmark 9 and NEVER moves cursor. Existing G14.4 smoothing and fine-motion deadzone retained |
| `satou/control/gesture_tuning_g15.py` | Strict allowlist of landmark IDs **8, 6, 5, 9** with default **8**. Legacy 10–13 positional field CLI still defaults 8; explicit current 14th field validated separately. Reject unknown IDs, bool, malformed strings |
| `apps/satou-desktop/CapriGesturePreferences.cs` | Add `CursorLandmark = 8` (safe default), allow only 8/6/5/9, persist using existing local `capri-gesture-preferences.json`. Legacy saved JSON without field migrates **in memory** to 8, retaining every other setting; no background write |
| `apps/satou-desktop/CapriGestureProcess.cs` | Add explicit selected landmark to local trusted Python argv for the next operator-approved session only. Does not change consent or start camera |
| `apps/satou-desktop/SettingsForm.cs` | Capri Gesture Control → **Landmark penggerak cursor** choice: `☝ Ujung telunjuk · 8 (default)`, `Ruas tengah telunjuk · 6`, `Pangkal telunjuk · 5`, `Tengah telapak · 9`. Saving persists only tuning, not live session. Uses existing dropdown lifecycle |
| `tests/test_c16_g215_cursor_anchor_rate_hints.py` | **18 fake-only tests** for allowlisted options, legacy/new CLI, malformed values, stationary tip despite changing palm/finger pose, alternative anchor motion, mapped vs G14 parity, no motion on Open Palm/lost hand/scroll, accurate rate/rearm hints |
| `apps/satou-desktop-smoke/Program.cs` | **6 new smoke assertions**: safe 8 default/4 choices, rejects unknown, selected PIP roundtrip, legacy missing field migration, no write on Load, bad saved landmark fail-closed |
| `satou/control/gesture_qa_bundle_g9.py`, `tests/test_c16_g9_offline_qa_bundle.py` | Explicit offline suite + expected total **915** (897 + 18), never live camera |

## Crucial safety and UX boundaries

- **Only cursor motion** uses user-selected landmark. Pose classification, hand skeleton, palm deadzone and scroll remain unchanged, so no unintended action remapping.
- **8 stays default.** The anchor is fixed for one launched session and cannot switch based on an incidental finger opening.
- Four allowlisted, deliberately named indices—no arbitrary free-form landmark number or indirect OS method call.
- Switching anchor requires **Save** + new manually consented Gesture START. No camera, Mic, window control, private data or cloud on Save/Load.
- A fixed physical landmark can still move naturally when the finger flexes or rotates. This prevents coordinate-source switching, **not all physical motion/jitter**.
- `mapped_requires_neutral` vs `mapped_action_rate_limit` vs `mapped_drag_rate_limit` vs `mapped_scroll_rate_limit` are separate. Rate refill never auto-clicks. Keep actual quotas: **12 button events/30s**, **4 drag starts/30s**, **100 scroll wheel events/60s**, protected Open Palm/no-hand immediate release, F12/STOP/physical takeover, session limits, UP-only failed release recovery and 20ms Trigger/Hold/Cooldown minimum from G21.4.
- `NEUTRAL_DWELL_MS=150` and `HOVER_SETTLE_MS=250` remain deliberately unchanged. No G22 navigation, keyboard, Mic or new OS capability granted.

## Owner Windows verification (to run on this branch)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-5-rate-hint-index-tip-cursor-consistency

python -m py_compile satou/control/gesture_tuning_g15.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_three_modes_g14.py satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g215_cursor_anchor_rate_hints.py" -v
python -m unittest discover -s tests -p "test_c16_g214_low_latency_pose_blip.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Targets, not achieved evidence:** G215 focused **18/18**, G214 **19/19**, curated G9 **915/915**, .NET build SUCCESS, desktop smoke **824/0**.

### Native camera acceptance after automated tests PASS

1. Settings → Capri Avatar → Gesture Control: confirm 4 anchor choices, default 8 (tip). Save 6, restart Capri and confirm selected 6 persists; change back to 8. Confirm prior mapped action/timing/emoji untouched; dropdown ESC, outside click and page switch still close cleanly.
2. With cursor on safe empty desktop and user-confirmed Mulai, hold index tip still while moving middle/ring/pinky or switching index-only to other cursor-enabled poses. Watch whether cursor remains stable. Compare alternative MCP/PIP/palm anchors one at a time; never test on a destructive UI.
3. For Shaka and two 3-finger gestures, note visible `State: mapped_requires_neutral` (rearm required) vs `mapped_action_rate_limit` (true quota), `mapped_pose_dwell`, `mapped_cooldown`. A detected pose alone is not authorization. Test one deliberate Open Palm ≥150ms between triggers.
4. Real quotas still prevent repeated input; after refill remain disarmed until Open Palm. During active Hold/Drag verify immediate UP on Open Palm, lost hand, manual STOP, F12, physical takeover; scroll never moves cursor even when selected anchor 9.
5. Check minimized / preview OFF / sustained FPS, Voice F9, Chat, Settings single-popup behavior; report regressions before advancing.

**Do not `git reset --hard`, `git clean`, `git stash -u`, force push, bulk stage owner untracked files or rewrite private saved mapping JSON. G22 remains blocked until Windows acceptance.**
