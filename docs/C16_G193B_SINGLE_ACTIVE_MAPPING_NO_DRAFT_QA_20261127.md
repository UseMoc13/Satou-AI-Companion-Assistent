# C16-G19.3b — One active Gesture Mapping, no draft/duplicate toggles

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g19-3b-single-active-mapping-no-draft`  
**Parent:** `feature/c16-g19-3a-mapping-runtime-optin-mouse`  
**Status:** source changes committed; **owner Windows build/smoke and live gesture acceptance PENDING**.

## Owner evidence — G19.3a Windows (actual)

- `python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v`: **27/27 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **756/756 PASS**, camera OFF, cursor_moves=0, cloud OFF.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS** with historical `SettingsForm.receiveFacts` **CS0649** warning.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **753 checks/0 failures PASS**.
- `Start-Capri-Full.cmd`: Voice F9-ready, Whisper/Supertonic initialized.
- **Owner native feedback:** mapping **still not applied** during real gesture test. No native gesture status/recognized pose log supplied, so do **not** claim gesture recognition itself passed or determine a definitive owner-specific cause from the terminal output. Owner requested removing confusing `SIMPAN DRAFT` flow.

## Confirmed code/UI ambiguity

`SettingsForm.BuildCapriGestureMapping` previously displayed **two independent saving controls** on the same page: `SIMPAN MAPPING AKTIF G15` (hardcoded old pose flags) and `SIMPAN DRAFT G19` (new custom pose/action rules). A third `Aktifkan G19.3 pada sesi berikutnya` checkbox controlled whether runtime saw a saved profile. Saving a valid custom pose while that checkbox remained unchecked left `RuntimeEnabled=false`, so subsequent Start silently continued hardcoded G15 mapping. **This is a confirmed product design source of confusion, not proof that it was the only reason on the owner's device.**

## G19.3b implementation

1. **Single configuration in Capri Gesture Mapping:** duplicate G15 mapping toggles/button removed from Mapping page, draft section headings/labels removed, and the separate runtime opt-in checkbox removed. Exactly one action button remains **SIMPAN MAPPING**. `Trigger` and `Hold` remain independent; per-pose `Enabled`, cursor toggle and timing are unchanged. Protected `neutral_none` / `open_palm` release states still immutable.
2. **Save means configured for next authorized session:** Save always serializes `RuntimeEnabled=true` into the SAME `workspace/avatar/capri-gesture-mapping-v1.json`. No new file, migration or deletion of saved personal configurations. Old `RuntimeEnabled=false` / missing flag on saved profiles is **ignored as legacy metadata** for the purpose of runtime selection, without overwriting the user's existing action/pose/timing values. This implements the user's request to remove separate draft mode while remaining v1-compatible. **No camera/input activation on Save**.
3. **Start has one source of truth:** new `CapriGestureProcess.TryBuildMappingSnapshot` (no device/input side effects) makes an active bounded Base64 snapshot of **any valid existing** profile and passes it to Python as `--mapping-g193` on **fresh manually approved Start**. There is no separate opt-in check to forget. Only when profile file is **absent** does original G15 legacy fixed action gate apply. Corrupt file or unsupported enabled action returns explicit error **before camera**, no fallback to unexpected alternate mappings.
4. **Still require exact G15 typed consent** `IZINKAN KONTROL GESTUR DESKTOP G15`, old gesture manual Start and F12/STOP; no auto-restart or mid-session remap during mouse Hold. Existing main G15 tuning data (speed, deadzone, smoothing) persists unchanged. New mapped mode only supports cursor, pause, left/right click/hold and bounded scroll; middle click, keyboard, Mic, foreground navigation and `drag` action ID still blocked if enabled.
5. **Camera preview diagnostics:** G19.3b replaces the G14-only hold status line with `MAPPING <recognized_pose> => <configured_action>` when mapped session is active. Existing `State: mapped_requires_neutral`, pose dwell, F12 and counters remain visible. This is a privacy-safe fixed vocabulary only, not hand landmarks, coordinates, frames or user data. This allows owner to distinguish wrong detected pose, disabled action and pose-not-rearmed from config not loading.
6. **Regression:** +5 .NET smoke assertions covering old draft OFF flag upgraded in snapshot, no-file G15 fallback, unsupported enabled action blocks Start, recovery after valid config, corrupt existing file blocks Start. **C# smoke target 758 checks/0 failures** (753 prior +5). Python suite remains **756/756** (no new Python tests; G19.3a 27 tests retained). Native tests still needed.

## Windows QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3b-single-active-mapping-no-draft

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Targets NOT YET verified for G19.3b:** desktop .NET build SUCCESS (CS0649 historic warning may persist), smoke **758/0**, focused Python **27/27**, curated Python **756/756**, Voice F9-ready. Do not claim owner real camera/mouse acceptance.

## Manual acceptance procedure — disposable UI, never sensitive windows

1. Open **Settings → CAPRI AVATAR → Gesture Mapping**: verify there is only **SIMPAN MAPPING**, no **SIMPAN DRAFT G19**, no **SIMPAN MAPPING AKTIF G15**, and no runtime opt-in checkbox. Previous pose/action/Trigger/Hold/timing values must remain.
2. Choose **Shaka** or another distinguishable pose → **Klik kiri**, **Aktifkan pose ON**, **Trigger ON**, **Hold OFF**, **Move cursor OFF**. Ensure other enabled pose rows have supported mouse/scroll actions. Click **SIMPAN MAPPING**, verify clear success notice. If unsupported action error, disable its pose first.
3. Stop any old gesture session (F12/Stop). In **Gesture Control**, enter **exact G15 consent** and click START; confirm the UI status eventually reads **`ACTIVE · MAPPING G19.3 mouse/scroll`**. Do not start gesture accidentally by saving.
4. In camera preview, first show a clear open palm for >=150ms to arm. Then hold configured Shaka steady. Verify preview line **`MAPPING shaka => left_click`** and a suitable non-error `State:`/dwell. On a disposable window, at most one left click on Trigger-only. If preview says `MAPPING cursor_only`, `neutral_none`, or `mapped_requires_neutral`, the problem is recognition or re-arm, **not a hidden draft save**; capture the exact on-screen labels without sharing camera images/private scene.
5. Test Hold-only with a safe non-sensitive window (e.g. Right Hold on Peace), release via open palm, hand loss and F12/Stop. Confirm no stuck synthetic buttons; test scroll does not move pointer.
6. Edit a saved mapping during active session; it should not hot-swap mid-Hold. Stop/F12, then fresh G15 consent/Start applies changed settings. For first installation with **no existing mapping file**, no automatic camera/input; legacy G15 action gate remains available.
7. If no input even when preview displays correct pose/action and status `ACTIVE · MAPPING G19.3`, collect exact `State:`, status `OFF` reason/counters and `%LOCALAPPDATA%\Satou\desktop-errors.log` recent timestamps (if a desktop dialog appears). Do not send .env/API keys, private video frames, personal chat logs or user backup files.

Preserve every untracked local file/backups. No `git clean`, hard reset, or background camera. [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [G19.3a historical QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md).
