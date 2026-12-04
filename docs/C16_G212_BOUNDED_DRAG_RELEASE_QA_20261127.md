# C16-G21.2 — Bounded Drag & Release Reliability

**Date:** 2026-11-27, Asia/Jakarta  
**Implementation branch:** `feature/c16-g21-2-bounded-drag-release-reliability`  
**Parent:** `feature/c16-g21-1-2-single-dropdown-lifecycle-hotfix`  
**QA status:** Implementation committed; **Windows G21.2 offline and live camera acceptance PENDING**. Do not claim tests on the new branch have passed merely because parent passed.

## Owner evidence / accepted baseline (actual 20261127-095858 log)

- G21.1.2 checked out successfully.
- G211 focused fake-only **13/13 PASS**.
- Curated G9 offline **837/837 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`.
- .NET main desktop build **SUCCESS**, pre-existing `CS0649 SettingsForm.receiveFacts` warning only.
- Desktop smoke **797 checks / 0 failures PASS**.
- Capri Full Voice reached F9-ready. The owner explicitly reports **Settings dropdown is now safe** and requests to continue the project. The provided terminal log does not include a physical camera F12/STOP/drag/release test, so avoid claims those were demonstrated. The Night City dropdown single-popup fix MUST remain unchanged.
- The owner has many unrelated untracked local files and backups, including `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, local JSON scratch and `tests/audio_manifest.*`; never clean/reset/delete them.

## G21.2 behavior and implementation

The UI already offered the disabled draft action **Drag kiri**, but both C# `RuntimeActionIds` and Python `SUPPORTED_RUNTIME_ACTIONS` prohibited starting any session with an enabled Drag pose. The local G14/G19 gate already provided safe `press_left`, `move`, `release_left`, F12, stop/takeover protection and 3x UP-only cleanup. This milestone **enables just that constrained Drag action** without introducing any new Win32 method or authorizing keyboard/Mic/navigation actions.

### Permissions and profile validation

- `satou/control/gesture_mapping_profile_g193.py`: include `drag` in the strictly enumerated, separately approved runtime action list. Reject **enabled** Drag unless **HoldEnabled=true**, **TriggerEnabled=false**, **MoveCursor=true**. Existing protected `neutral_none/open_palm` and `cursor_only` cannot be drag; unknown/untrusted fields and schema still fail closed; unchanged v1 Base64(JSON) snapshot. **Disabled** old draft rows are still readable.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: include drag in runtime action list, but only authorize if that same Hold-only, MoveCursor condition holds; **do not make old saved draft rows invalid in `Valid`**. Old v1 enabled invalid drag drafts remain loadable in Settings, but `RuntimeSupported` blocks startup until corrected and re-saved. No schema bump; no default Drag pose enabled.
- `apps/satou-desktop/SettingsForm.cs`: selecting Drag kiri for an enabled nonprotected pose sets and locks Trigger OFF, Hold ON, Move cursor ON; shows a concise G21.2 preview, re-enables controls when another action or disabled draft is chosen. Updates outdated G20 typed-consent hints to the existing **G20.2 two-button Batal/Mulai popup**. The custom Gesture Mapping dropdown **lifecycle / stacking fix from G21.1.2 is untouched**.

### Dispatcher / release and rate limits

- `gesture_mouse_dispatch_g211.py`: fixed `drag` route maps ONLY to `press_left` and `release_left`, with **no click method**. Reject Trigger-only, Trigger+Hold or no-Hold Drag even if a mock bypasses profile parsing; no string-derived OS method, no permissions for Forward/Backward/Mic/keyboard.
- `gesture_mapping_gate_g193.py`: existing neutral Open Palm rearm, hand recognition, dwell, pointer smoothing/readback, 6px takeover, F12, lease, STOP, 700ms frame-gap reset, rolling 12 buttons/30s, and bounded 15s maximum hold all remain. Start Drag only after explicit Hold dwell and hover settle; one LEFT DOWN, then use the existing bounded `_move` while held, and one LEFT UP when pose changes, hand disappears, Open Palm, STOP or F12. If the configured `MaxHoldMs` expires, release **before any further movement** and disarm cursor until new neutral rearm. Any DOWN/UP/move failure fails closed; if UP fails, retain held marker for the runtime's existing **at most 3 UP-only cleanup attempts**; never retry DOWN.
- A distinct **4 Drag starts / rolling 30s** budget uses the same bounded `SlidingActionBudget`, with automatic time-based refill but requiring neutral rearm to start again. Count only successful Drag DOWN events. Existing `MAX_DRAGS=4` is reused as the rate limit rather than a permanent session lockout; `gate.drags` counts starts. `mapped_drag_hold`, `mapped_drag_moving`, `drag_safety_limit`, `mapped_drag_rate_limit` fixed status reasons may display locally; no cursor coordinates, hand landmarks or frame data are sent to the cloud.
- Mouse left/right click, right Hold, wheel-button middle click, scroll, G19.6 one-slot frame capture, G20.2 popup, F12/STOP, mic and avatar are unchanged.

## Synthetic tests and Windows QA targets

- New `tests/test_c16_g212_bounded_drag_release.py`: **23 fake-only** tests for profile rules, protected poses, allowlisted route, neutral prearm, single DOWN, bounded mouse travel, pose switch/hand-loss/Open Palm, F12/STOP, manual mouse takeover, physical button, revoked lease, tracking gap, MaxHold before move and no movement until rearm, partial failed UP with retry-only UP, denied press, and 4-per-30s sliding quota with fresh neutral rearm.
- Updated `tests/test_c16_g211_mouse_dispatcher.py` to permit only the new explicit Hold-only drag route; **13/13 remains the target**, does not import a unittest class by value (avoids previous 26-vs-13 discovery issue).
- G9 curated allowlist: **860/860 target** (837 owner-verified on parent + 23 new), unchanged fake-only / no camera.
- C# Desktop Smoke Program.cs: **8 new assertions** for drag opt-in, C# runtime restrictions, legacy draft compatibility and actual schema-v1 Save/TryLoad roundtrip. **805 checks / 0 failures target** (797 parent PASS + 8 new), test uses smoke's temporary directory only.
- Main desktop .NET build SUCCESS expected; old CS0649 warning may remain. **These are targets, not results on the new branch**.

### Commands — offline FIRST, no camera or desktop actions

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-2-bounded-drag-release-reliability

python -m py_compile satou/control/gesture_mapping_profile_g193.py satou/control/gesture_mouse_dispatch_g211.py satou/control/gesture_mapping_gate_g193.py
python -m unittest discover -s tests -p "test_c16_g212_bounded_drag_release.py" -v
python -m unittest discover -s tests -p "test_c16_g211_mouse_dispatcher.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets (Windows unverified G21.2):** G212 **23/23**, G211 **13/13**, G193 **27/27**, G9 **860/860**, .NET build successful, C# smoke **805/0**. If a test fails, do not proceed to native camera/mouse actions. Fix narrowly forward, never alter safety tests to hide real errors.

### Native manual acceptance, ONLY after automated QA passes

1. Launch `.\Start-Capri-Full.cmd`. Camera must remain OFF. Confirm Gesture Mapping `Pilih pose` / `Aksi untuk pose`, outside-click, ESC, selecting, changing pages and Teleport FX no longer stack/linger. Verify Chat/Voice/F9 and G20.2 compact Night City popup unaffected.
2. On a **disposable, empty test surface** (e.g. Notepad text selection, NOT file movement/deletion or sensitive apps), choose e.g. Shaka → **Drag kiri**, enable it, save. Observe **Trigger OFF / Hold ON / Move cursor ON**; Default other 12 pose actions unchanged, Open Palm cannot be remapped. `Max hold` start with **900ms–1500ms** for cautious test. Saving must not start camera; next click START still requires explicit popup Mulai.
3. Use Open Palm neutral dwell → hold Shaka stable until Drag begins → move hand slowly; only LEFT button held while cursor travels. Show Open Palm to release; ensure mouse is **not stuck**. Repeat with hand disappearing, change to a different pose, intentional mouse takeover. No auto re-press on the same pose after timeout or quota; requires Open Palm rearm.
4. Test **F12** and Capri **STOP / RELEASE** while Drag is actively held. Both must stop input and send LEFTUP without clicking again. Temporarily allow a tracking gap; it must release, and 4 Drag starts/30s budget must deny new starts until rolling quota refills and user re-arms. Do not test in file operations or other destructive UI.
5. If cursor movement still feels choppy under drag, collect numeric FPS, Infer ms, Camera read ms, Frame drop counters only, and a safe note about preview shown/minimized; G19.6 camera pipeline has not been physically benchmarked in the supplied log.
6. If any native stuck button occurs, immediately press F12 then Capri STOP, end the gesture subprocess, use physical mouse/keyboard to regain control, and do not continue live sessions until the release path is diagnosed. Native safety behavior is NOT accepted merely because headless tests pass.

## After G21.2

When owner reports **both automated green and native Drag + F12/STOP release green**, proceed to **G22 — mouse Forward/Backward** as a separate allowlisted, explicitly consented UI/dispatcher phase. G23 Mic Hold and G24 keyboard shortcuts require their own permissions/concurrency reviews; G25 integrates all gated milestones. Never silently activate unsupported actions.

**Privacy and continuity:** local-only processing for gesture input; Capri cloud companion receives no camera frames, cursor positions, screen content or private files. Preserve all untracked owner files (`.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, local JSON manifests, scratch and assets). No `git clean`, `git reset --hard`, broad staging, or force push. G21.1.2 is the verified baseline for popup/automated tests if G21.2 needs a narrow follow-up.
