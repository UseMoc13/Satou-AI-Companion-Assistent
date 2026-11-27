# C16-G19.3a — Opt-in runtime Gesture Mapping (mouse/scroll only)

> **Historical G19.3a only:** owner Windows Python 27/27 & 756/756, smoke 753/0, build PASS, but real gesture still did not follow new mapping. **G19.3b** removes the default-OFF runtime opt-in and dual G15/draft save controls; a valid saved profile is now automatically selected at the **next explicitly approved gesture Start**, with a pose=>action camera preview. Refer to [G19.3b current QA](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md). Do not use this historical page's checkbox instructions as current.

**Date:** 2026-11-27 (Asia/Jakarta)
**Branch:** `feature/c16-g19-3a-mapping-runtime-optin-mouse`
**Parent:** `feature/c16-g19-2-5-trigger-hold-mode-checkboxes`
**Status:** implementation committed; Python/.NET Windows tests and real camera/mouse acceptance **PENDING**.

## Actual owner baseline (G19.2.5, not G19.3a)

Owner verified in Windows on `feature/c16-g19-2-5-trigger-hold-mode-checkboxes`:

- .NET desktop build **SUCCESS** (one historical `SettingsForm.receiveFacts` CS0649).
- .NET smoke **743 checks/0 failures PASS**.
- Python G9 curated offline **729/729 PASS** (camera OFF, cursor_moves 0, cloud OFF).
- `Start-Capri-Full.cmd` Voice F9-ready; owner tested G19.2.5 mapping and reported **gesture actions did NOT change**. This was the known intentional draft-only limitation (`RuntimeDispatcherEnabled=false`); restarting Capri could not fix it. G19.2.5 GUI was a versioned JSON editor, not the G14 input executor.

## G19.3a changes and behavior

**Now there are two explicit session modes:**

1. **Legacy G15** (default): Settings → Gesture Control; existing mouse/scroll tuning, Left/Right Hold and fist scroll flags operate exactly as before. If G19.3 runtime checkbox is OFF, no mapping suffix is appended and `ThreeGestureGate` remains authoritative.
2. **Mapped G19.3a** (opt-in): Settings → Gesture Mapping → check **Aktifkan G19.3 pada sesi berikutnya**, then **SIMPAN**. Stop any existing gesture session using Stop/F12; go to **Gesture Control**, type existing exact G15 session consent and Start. `CapriGestureProcess` loads the profile once and passes a bounded Base64(JSON) snapshot after exact legacy tuning args using **`--mapping-g193`**. Python validates the full snapshot BEFORE asking for consent or opening camera/desktop input. After existing manual typed consent and prearm, the actual `run_g14` selects `MappedGestureGate` instead of the fixed legacy gate.

**Important: saving/mapping opt-in does not itself start camera, Mic, OS input or any tool**. Even an active checkbox only takes effect on a **future separately consented G15 session**. Editing draft while a live session runs does not change the frozen process-argument snapshot. G19.3 is OFF by default, including old local schema-v1 JSON. UI/active session statuses distinguish `ACTIVE · MAPPING G19.3` from `ACTIVE · Gesture G15`.

**Actions supported in the first runtime cut** (all through existing local G14 cursor backend only):
- `cursor_move` when `MoveCursor` checked; `pause_release` and `none`.
- `left_click`, `right_click`, `left_hold`, `right_hold`. For these mouse-button actions **Trigger** sends a single bounded click after `Trigger dwell`; **Hold** presses and keeps button down after `Hold start` until pose loss/release, `Max hold` (<=15s), F12/Stop or input takeover. **Both** sends Trigger once then can Hold only after safety cooldown (at least original G14 1400ms), *never* double-press in the same callback. No automatic re-trigger without a fresh release pose.
- `scroll_universal`, `scroll_up`, `scroll_down`; Trigger one bounded tick at eligible dwell/direction, Hold can repeat at `RepeatMs` with inherited G14 max 100 wheel commands, 15s continuous cap, rate bound and **no cursor movement**. Universal scroll uses palm displacement; directional scroll uses fixed up/down selection. A default fist set to Trigger-only may scroll once; select **Hold** if continued scroll is wanted.
- `neutral_none` and `open_palm` always force release/freeze and cannot be remapped; a stable open palm or enabled move-only pose (>=150ms) re-arms before an action pose. A direct action-to-action pose transition does NOT re-arm. Unknown / multiple hands / missing landmarks fail closed to no-hand.

**Not yet supported:** `drag` action ID (use Left Hold + MoveCursor for bounded drag trial), `middle_click`, `forward`, `backward`, `capri_mic_hold`, `keyboard_slot_1..5`; no shell, network, arbitrary key injection or second mic recorder. They remain valid draft labels **only while their pose's Enabled is OFF** for runtime activation. Trying to opt in with any unsupported enabled row is refused by UI / C# startup / Python fail-closed parser. Save draft with runtime checkbox OFF to retain future labels without executing.

**Safety and privacy preservation**:
- Same exact G15 typed consent, G7 exclusive input lock, G17 preloading/prearm, F12, Stop stdin, ESC/Q, desktop 10-minute/120k-frame cap, physical mouse takeover check, position readback and bounded UP-only release attempts.
- Mapping snapshot type-strict v1 schema, exactly 13 unique pose IDs, 20 fixed all-label allowlist but only 10 supported executable IDs, timing bounds and protected release. Duplicate JSON keys, bad UTF-8/Base64, length >16384 bytes, invalid/missing keys, future schemas, unsupported enabled action fail before consent; no camera. Existing but corrupt mapping file blocks C# Start instead of silently falling back to potentially unexpected G15 behavior. No mutable path is supplied to the child process.
- Version `1` retained, `RuntimeEnabled` default false for old JSON; `TriggerEnabled` default true and `HoldEnabled` default false for old files. Previous G15 preferences unchanged; local untracked backups never touched.

## Code locations

- New `satou/control/gesture_mapping_profile_g193.py`: strict bounded immutable snapshot parser.
- New `satou/control/gesture_mapping_gate_g193.py`: mapped mouse/scroll gate with G14 safety methods.
- `satou/control/gesture_runtime_g14.py`: opt-in suffix, preconsent parser, mapped gate selection and correct overlay.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: opt-in flag, supported action allowlist, strict `TryLoad` for startup, no old-data loss.
- `apps/satou-desktop/CapriGestureProcess.cs`: next-session snapshot serialization and active-mode label, no auto-start/restart.
- `apps/satou-desktop/SettingsForm.cs`: Capri-only toggle and save-time compatibility feedback.
- New `tests/test_c16_g193_mapping_runtime_optin.py`: **27** synthetic checks, including fake G14 runner choosing mapped gate. Added to G9 curated allowlist with updated meta count **756**.
- `apps/satou-desktop-smoke/Program.cs`: **10** extra headless checks for default-OFF, supported vs unsupported actions, Base64 snapshot size, roundtrip, corruption-resistant `TryLoad` and G15 isolation. New smoke target **753**.

## Windows QA commands (not yet owner observed)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3a-mapping-runtime-optin-mouse

python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

.\Start-Capri-Full.cmd
```

**Targets / PENDING:** G19.3a focused Python **27/27**, curated **756/756**, .NET main build SUCCESS (legacy CS0649 warning may remain), smoke **753 checks/0 failures**, Capri Voice F9-ready. Automated success does not establish safe real gesture accuracy.

## Real Windows manual acceptance — controlled environment only

1. Launch Capri. In Gesture Mapping, confirm runtime opt-in **OFF by default**. Save a mapping and start session under existing G15 manual consent: UI must indicate **legacy G15** behavior unchanged.
2. Change only a simple test pose like **Shaka → left_click**, set Enabled ON, Trigger ON, Hold OFF, MoveCursor OFF, and save with Runtime mapping opt-in ON. If an earlier enabled draft `middle_click`/Mic/keyboard/forward action exists, the UI must **refuse activation**, not ignore it. Disable or change that unsupported row first.
3. STOP any existing session, then Start from Gesture Control after exact typed G15 consent. Verify UI status says `MAPPING G19.3`, no auto-start. Test on empty desktop / disposable window, NEVER file deletion, purchases, or sensitive apps. Use open palm first to rearm, then stable Shaka: at most one left click; hold pose should NOT auto-repeat. Return open palm to rearm.
4. Try Hold-only Right on **Peace**, with bounded MaxHoldMs; verify release on open palm, lost hand, Stop, F12 and physical pointer takeover. Test that scrolling (fist, Hold checked) **does not move cursor**; use low scroll sensitivity and safe window.
5. Change mapping while G19.3 session is running: it should **NOT apply** until Stop/F12 then fresh G15 consent/Start; editing Settings alone never injects OS events.
6. Turn runtime opt-in OFF and save; STOP mapped session and restart G15 under consent; verify original fixed mapping returns.
7. Reopen Gesture Mapping / gesture controls, test both dropdowns, Trigger/Hold flags, Save, Scroll and close/reopen; no `ToolStripDropDown ObjectDisposedException`. Keep Settings open at least 5–10 min (previous UI lifecycle bug).
8. If desktop disappears or the mapped session fails, capture fixed OFF reason, latest `%LOCALAPPDATA%\Satou\desktop-errors.log` entries and exact build/QA outputs. Review paths and personal content before sending.

**Not yet proven:** real-camera accuracy of OK/Shaka/Horns/ILY, physical click/hold timing and release, 4-direction scroll tuning, simultaneous voice/gesture, full G18.2 live pose preview, G20 new typed `Mulai Gesture` popup, G21–G25 full dispatcher and keyboard/Mic integrations. Do not mark complete until owner native acceptance.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
