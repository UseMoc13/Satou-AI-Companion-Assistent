# C16-G22.4 — False-rate diagnostics, configurable Drag/Scroll periods, native Capri status

**Date:** 2026-11-27 WIB  
**Implementation:** `feature/c16-g22-4-live-rate-reason-and-window-controls`  
**Pre-edit backup:** [C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md](C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md), commit `5ee959dbc09d089805494b64393bbc0f3297ffb5`.

> **G22.4 WINDOWS QA PENDING.** These code paths were committed through GitHub but NOT yet executed on the owner's Windows PC. Do not claim focused tests, smoke, native browser/Explorer action, or real camera rate behavior PASS. The parent G22.3 owner evidence is focused **25/25 PASS**, curated G9 **1000/1000 PASS** (camera OFF, cursor_moves=0, cloud OFF), .NET main desktop build **SUCCESS** with historical CS0649, smoke **850/0 PASS**, Capri Full F9 Voice ready, from `Pasted text(20261127-124443).txt`. Parent's native gesture denial reason was NOT included in that log.

## Problem report and source-based diagnosis

Owner: "walau sudah di ubah ke telunjuk masih terkena rate limit ... walau saya mengubah gesture dengan lambat ... sekalian ditambahkan settingan mengatur rate limitnya".

Several independent causes can produce a similar experience:

1. Selecting `NeutralRearmPose=index_only` only allows **enabled index_only Cursor Move** pose to rearm after 150ms. `CursorLandmark=8` only tracks the index fingertip position. Neither resets rolling rate quotas.
2. Current G22.2 rate count/period settings already exist (Click/Nav 6/12/20/30 per 5/10/15/30s, Drag 2/4/6 per **fixed 30s**, Scroll 50/100/150 per **fixed 60s**); even a slow change cannot prevent a previously consumed Drag or Scroll budget from remaining full for a longer window.
3. **Code defect found and corrected:** old `MappedGestureGate._scroll_once()` tested scroll quota **BEFORE** the scroll cadence and before seeing if 4-way `_scroll` actually had enough hand displacement to send a wheel event. Consequently a user could repeatedly see `mapped_scroll_rate_limit` when holding a *stationary* scroll pose after the budget had previously filled. Fix defers rate check to an actually due fixed-direction wheel or the existing G14 `_scroll` displacement gate. This does NOT create extra scroll events or bypass exhausted quota when scrolling actually resumes.
4. **Ambiguous live UX corrected:** `rate_status(ts, pose)` could say `CLICK RATE ...` whenever a budget was full even when no action was being requested. G22.4 live preview now calls `live_rate_status(ts, pose, decision.reason)` so it only prints `BLOCKED ...` when a **real** dispatched action was denied for quota. Otherwise it distinguishes `QUOTA FULL ... refill Ns` (no action requested), `REARM NEEDED (NOT RATE)`, `COOLDOWN wait Nms (NOT RATE)`, `WAIT: POSE/STABILITY (NOT RATE)` or safe `READY/DONE` labels.
5. Child Python stdout was previously **consumed without forwarding raw logs** by `CapriGestureProcess`. G22.4 adds exact regex, bounded, allowlisted numeric-only parser for two new local diagnostic messages. Capri status shows actual approved `Rate C30/5s D6/10s S150/15s (index_only)` and the last true `BLOCKED CLICK/NAV|DRAG|SCROLL current/limit` for only four seconds. Unrecognized data, paths, coordinates, raw stdout, images and unrelated text remain ignored. The camera preview also shows actual three live counters.

**Important qualification:** the owner log gives no physical gesture runtime trace, so **cannot confirm which of these caused the exact on-screen message**. The new live counters and sanitized status make the cause identifiable on the next test.

## Capri Gesture Control — rate settings

All values are validated by both C# and Python and frozen for the NEXT explicit `Mulai Gesture` session:

| Setting | Choices | Default |
|---|---|---|
| Periode batas klik/navigasi | **5, 10, 15, 30s** | 10s |
| Maks. klik/navigasi | **6, 12, 20, 30** actions | 12 |
| Maksimum Drag | **2, 4, 6** starts | 4 |
| **NEW: Periode batas Drag** | **10, 20, 30s** | 30s |
| Maksimum Scroll | **50, 100, 150** wheel commands | 100 |
| **NEW: Periode batas Scroll** | **15, 30, 60s** | 60s |
| Gesture Neutral/Rearm | All enabled Cursor Move, Open Palm only, or exact selected finger pose | All Cursor Move |

Suggested **initial natural testing**: Click/Nav 20 per 5s; Drag 4 per 20s; Scroll 100 per 30s; neutral index_only ONLY if mapped as Enabled Cursor Move. These are not permissions to auto-click. If preview shows that 30/5 has not actually applied, press `Simpan preferensi`, STOP and start fresh session through `Mulai`.

**No OFF/unlimited.** Strong safety invariants remain: F12/STOP, physical input takeover, no-hand/Open Palm immediate release, button UP-only on partial input failure, 15s hold cap, 150ms neutral rearm, cooldown >=20ms, one-shot click and navigation, signed/exclusive session lease, no tools/Mic/keyboard/cloud, G22.1 foreground XBUTTON check. The new controls affect only rolling budget windows.

## Files / implementation

- `satou/control/gesture_tuning_g15.py`: extend strict frozen `GestureTuning` with `drag_rate_window_seconds` (10/20/30) and `scroll_rate_window_seconds` (15/30/60); legacy 10..19-field positional CLI still keeps 30/60; new **21-field** tuning and mapped **23-field** suffix accepted, malformed/intermediate forms fail-closed.
- `apps/satou-desktop/CapriGesturePreferences.cs`: new fields and strict choices; pre-G22.4 JSON lacks them, migrating **in memory only** to 30/60 (never rewrite on Load).
- `apps/satou-desktop/SettingsForm.cs`: two new Night City dropdown rows for Drag period and Scroll period beside existing rate maxima; explanatory preview and Save/STOP/new-Mulai reminder. No setting grants camera/input by itself.
- `apps/satou-desktop/CapriGestureProcess.cs`: frozen period values sent only to trusted local Python session after explicit consent. Parse exact and bounded `[C16-G224] ACTIVE_RATE ...` / `TRUE_RATE_DENIAL ...` numeric formats. Display active profile/status in Capri without unsanitized stdout. Last denial UI TTL **4 seconds**.
- `satou/control/gesture_mapping_gate_g193.py`: per-session actual Drag/Scroll windows; move quota check after scroll interval, and 4-way scroll after real movement check; `live_rate_summary`, `live_rate_status`, `active_rate_profile` expose *safe numeric state only*. Existing pure `rate_status` still supports prior test calls and default strings.
- `satou/control/gesture_runtime_g14.py`: preview shows action-level reason + current (Click, Drag, Scroll) quota use; numeric-limited denial event only on true denial and at most once per second; session profile line only after actual approved/input-armed mapping. Correct obsolete startup message that previously claimed G22 Forward/Backward were blocked, though scoped navigation is available.
- `tests/test_c16_g224_live_rate_diagnostics.py`: **25** fake/synthetic tests, strict window allowlist, legacy/new positional CLI, expired/consumed quotas, false idle/slow scroll warning, exact true rate denial, cooldown/rearm classification, no side effects.
- `satou/control/gesture_qa_bundle_g9.py` and `tests/test_c16_g9_offline_qa_bundle.py`: curated QA expected **1025** (parent 1000 + 25). **TARGET ONLY**.
- `apps/satou-desktop-smoke/Program.cs`: **17** new offline .NET smoke assertions (8 rate period preferences, 9 secure subprocess diagnostic parser), expected **867/0** (parent 850 +17). **TARGET ONLY**.

## Owner Windows checks

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g22-4-live-rate-reason-and-window-controls

python -m py_compile satou/control/gesture_tuning_g15.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v
python -m unittest discover -s tests -p "test_c16_g223_selectable_neutral_rearm.py" -v
python -m unittest discover -s tests -p "test_c16_g222_rate_controls.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Targets, not verified:** focused G22.4 **25/25**, G22.3 **25/25**, G22.2 **19/19**, G9 curated **1025/1025**, .NET desktop build SUCCESS, smoke **867 checks/0 failures**, Capri F9 ready. The earlier `CS0649 SettingsForm.receiveFacts` warning is historical.

## Native test designed to isolate the user's symptom

1. Open Capri → Gesture Control; choose neutral **Telunjuk**, Click/Nav **20 per 5 seconds**, Drag **4 per 20 seconds**, Scroll **100 per 30 seconds**. Click **Simpan preferensi**. Ensure Gesture Mapping → **Telunjuk** remains **Enabled ON + Cursor saja**. STOP previous Gesture; START and deliberately confirm **Mulai**.
2. During live session, inspect preview line `ACTIVE QUOTA C used/max@sec D used/max@sec S used/max@sec`; if preview hidden/minimized, inspect **Capri Settings Gesture status** that includes validated `Rate C../.. D../.. S../..`. If status still shows old values, Save + STOP + Start.
3. Hold index-only for >=150ms; observe `REARM READY`, then Shaka -> one click; move to index-only again; repeat slowly. No repeated click if one action pose held. While not attempting input, preview may show `QUOTA FULL ... refill Ns` but should **NOT** falsely show `BLOCKED ...`.
4. If `BLOCKED CLICK/NAV`, `BLOCKED DRAG`, or `BLOCKED SCROLL` appears, note which one and the 3 counters. **This is true quota denial**, not rearm; wait for the selected window to refill then rearm again. If `REARM NEEDED (NOT RATE)`, return to enabled Cursor Move index for 150ms or Open Palm; if `COOLDOWN ... (NOT RATE)`, increase natural pause or edit per-pose Cooldown in Gesture Mapping.
5. Scroll 4 arah: when full, a stationary fist should **not** produce a new rate-denial event until it actually tries a wheel movement. Fixed-direction scroll should not rate-deny while still inside configured RepeatMs cadence. No unintended cursor motion during scroll. F12/STOP and no-hand must release any held buttons. Verify mapping dropdown, Capri Voice F9, Chat and avatar remain unaffected.
6. Do not use live gestures on sensitive browser tabs, payment/confirmation forms, private files or unsaved Explorer workflows.

## Scope and release gate

This branch is NOT an owner-verified replacement for G22.3 until the above Windows QA and actual gesture checks. If the real symptom persists, return the preview `State:` reason and **ACTIVE QUOTA** counts, or new Capri status `BLOCKED ...`; those are non-sensitive numbers and can be audited without camera images. Do not proceed to G23 Mic hold yet.

Never use `git clean`, `git reset --hard`, force push, `git add .`, `git stash -u` or delete local untracked/user preference files.
