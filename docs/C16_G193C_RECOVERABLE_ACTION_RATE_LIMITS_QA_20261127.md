# C16-G19.3c — Recoverable gesture Trigger/Hold and Scroll rate limits

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-3c-recoverable-action-rate-limits`  
**Parent:** `feature/c16-g19-3b-single-active-mapping-no-draft`  
**Status:** source changes committed; Windows Python/.NET and live camera/mouse QA **PENDING**.

## User's actual Windows G19.3b baseline

- `dotnet build apps/satou-desktop/Satou.Desktop.csproj` **SUCCESS** with one historical `SettingsForm.receiveFacts` CS0649 warning.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` **758 checks / 0 failures PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline` **756/756 PASS** (camera OFF, cursor_moves 0, cloud OFF).
- `Start-Capri-Full.cmd`: Capri Voice F9-ready.
- **Observed native behavior:** mapping initially triggers, but **after some time no further Trigger/Hold works while cursor still moves**. The supplied console does NOT include the actual on-camera `State:` and rate counter at failure, so don't claim certainty about which cap owner hit. Code analysis confirms permanent session quotas as a clear plausible cause.

## Confirmed source cause and scope

**In G19.3b mapped `MappedGestureGate.tick`:**

- `MAX_ACTIONS = 12` from G14, applied as **cumulative** `self.left_clicks+self.right_clicks >= 12` with `mapped_action_cap` result. That check **never recovered** until process restart; cursor_move remained available, matching reported behavior. Both Trigger clicks and Hold DOWNs counted against this.
- `SCROLL_MAX_PER_SESSION = 100` similarly applied cumulatively to mapped scroll, through a direct scroll branch and inherited `ThreeGestureGate._scroll` for universal scroll, also never recovered until process restart.
- Intentional safeguards still require open palm or suitable cursor-only stable pose for new action re-arm; `_trigger_fired` stays true for the same pose until neutral. MaxHold 15s, 10min session expiry, min 1.4s cooldown, F12/STOP and physical mouse takeover remain. These may independently explain an action temporarily not firing, and must be separately checked via new preview text.

## G19.3c patch

**G19 mapped runtime ONLY** now has fixed, bounded **rolling rate limits** rather than permanent lifetime quotas:

| Control | Fixed rate | On reaching limit | Auto recovery |
| --- | --- | --- | --- |
| Trigger clicks + Hold DOWN actions combined | **12 successful actions / past 30 seconds** | Pause mouse button action with `mapped_action_rate_limit`; no input injected | Oldest successful action exits 30-second window; new eligible action may fire ONLY after a fresh neutral/open-palm re-arm and cooldown, same approved session |
| Directional scroll + universal scroll combined | **100 successful wheel commands / past 60 seconds** | Pause scroll with `mapped_scroll_rate_limit`; no input injected | Commands older than 60 seconds expire; eligible scroll after normal re-arm and continuous scroll cap |
| Mouse cursor move | Unchanged | Continues to follow configured pose unless F12/takeover/session stops | No need to restart just because button budget full |
| Hold duration | Old **15-second absolute fail-safe** (or lower configured MaxHold) | Send UP/release then require new neutral pose | Remains for safety |
| Whole G14/G19 session | Old **10-minute hard cap** | Stop/release and require new typed consent/Start | **Does NOT auto-extend** |

*This does not make input unlimited or uncontrollable.* Budget uses a private bounded deque of successful synthetic-action timestamps, NOT video, hand landmarks, cursor coordinates or personal content. Counters `left_clicks`, `right_clicks` and `scrolls` remain cumulative telemetry; **do not reset metrics to bypass caps**.

Implementation:
- New `satou/control/gesture_rate_budget_g193.py`: pure sliding budget, bounded memory (<=limit entries), typed monotonic ms validation, `available()`, `record()`, `retry_after_ms()`.
- `satou/control/gesture_three_modes_g14.py`: minimal default scroll-cap hooks; **legacy G14/G15 still use original 100-scroll cumulative safety cap**, unmapped behavior unchanged. G19 subclass overrides capacity and post-success record only.
- `satou/control/gesture_mapping_gate_g193.py`: button and scroll sliding budgets instantiated once per consented session, charged **after successful native click / press / wheel**, not on denied input; mapped rate reason clearly distinct from irreversible session stop or 15s continuous hold.
- `satou/control/gesture_runtime_g14.py`: mapped camera preview now displays `CLICK/SCROLL RATE OK`, or `CLICK RATE 12/30s wait Ns` / `SCROLL RATE 100/60s wait Ns`; `OPEN PALM then retry after limit` hint when disarmed, throttled or Hold/scroll continuous cap. Only bounded reason strings, no video or personal info sent to cloud/logs.
- New `tests/test_c16_g193c_recoverable_rate_limits.py`: **14 synthetic tests** for exact time expiry, invalid time/budget, bounded memory, 12 successful clicks then refused 13th then clicked again after window without restart, cursor still enabled, F12 stop when rate capped, 100 scroll then recovery, universal scroll path, unchanged G14 cumulative legacy scroll safety, 10min hard stop and denied wheel not charged.
- G9 allowlist  +14 → **770 offline tests target**, fixed metadata tests updated from 756 to 770. C# UI and smoke project untouched: smoke target remains **758 checks**.

## Windows test commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3c-recoverable-action-rate-limits

python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**G19.3c targets / NOT yet verified on owner's native Windows**: new Python **14/14**, curated **770/770**, desktop smoke **758/0**, .NET build SUCCESS (existing CS0649 warning may persist), Capri Voice F9-ready. No real-camera acceptance is implied by synthetic PASS.

## Manual real-camera acceptance

1. Stop old gesture via **F12/Stop**; launch latest Capri. Check **Gesture Mapping** still has one `SIMPAN MAPPING` and your existing pose/Trigger/Hold/scroll and timing values persist. No editor action starts camera by itself.
2. Choose an easy pose → left-click Trigger-only and save. Use **Gesture Control**, type exact session consent and Start. On an empty/disposable window, open palm for >=150ms to re-arm, hold the configured click pose until a single click fires, then return open palm. Repeat more than **12 times** in a short window. Expect `State: mapped_action_rate_limit` + `CLICK RATE 12/30s wait Ns`, with cursor pose still working. After the countdown, show open palm and test a further single click **without restarting the whole app or gesture session**.
3. For scroll: on a harmless scrollable document, test bounded Hold scroll and observe wheel counters/rate. Once `SCROLL RATE 100/60s wait Ns` appears, pause and re-arm after window; scroll should resume. `scroll_hold_cap` after continuous Hold still requires release/re-arm.
4. F12, Stop, physical manual mouse takeover and hand-loss must always release held mouse buttons. Turning the camera away/switching to multiple hands should NEVER rearm a click. The **10-minute session still stops** and needs fresh consent, intentionally.
5. If click stops **before 12 actions**, capture just on-camera `MAPPING pose=>action`, `State`, `Rate` text and total counters; distinguish `mapped_requires_neutral`, `mapped_cooldown`, `mapped_action_rate_limit`, `hold_safety_limit`, `tracking_gap` and `emergency_f12`. Do not share camera footage or private files/credentials.
6. If any unexpected runtime exception, provide test traceback and new timestamped error lines without sensitive user paths; preserve local untracked backup files.

[Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Project Status](PROJECT_STATUS.md) · [Prior G19.3b QA](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md).
