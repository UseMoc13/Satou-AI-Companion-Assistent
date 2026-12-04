# C16-G19.2 — Gesture Mapping separate from Gesture Control (Capri Night City)

**Date:** 2026-11-27, Asia/Jakarta  
**Branch:** `feature/c16-g19-2-gesture-mapping-separated-ui`  
**Parent:** `feature/c16-g18-1-extended-pose-classifier-offline`  
**Status:** implementation committed; Windows build, desktop smoke, physical UI acceptance PENDING.

## Verified parent evidence (owner Windows log)

- Owner checked out G18.1 and ran `test_c16_g181_extended_pose_catalog.py` **16/16 PASS**, G19.1 horizontal **10/10 PASS**, G19.1.2 vertical **11/11 PASS**, G9 self-test **4/4 PASS**.
- **Full curated G9 offline 729/729 PASS**; camera OFF, cursor_moves 0, cloud OFF. This closes prior stale 702/713 issue.
- **.NET 10 desktop smoke 708 checks, 0 failures PASS**, `dotnet build ...` SUCCESS with only legacy `SettingsForm.receiveFacts` **CS0649** warning.
- `Start-Capri-Full.cmd` launched existing Capri Voice / Whisper / Supertonic, reached F9-ready; G18.1 live camera recognition and actual new mapping/scroll/click safety NOT proven. Console still shows `model=gemma3:4b`; separate S16 provider issue (intended companion Groq cloud / assistant local Qwen).
- Existing local untracked backups and miscellaneous files must be preserved. **Never clean/reset or stage them.**

## Product split implemented in this branch

**Capri Settings → CAPRI AVATAR** now has **two distinct sidebar items**:

| Gesture Control | Gesture Mapping |
| --- | --- |
| Cursor speed, sensitivity, smoothing | Legacy G15 left-hold / right-hold / universal-scroll enable toggles |
| Scroll sensitivity and scroll units | Separate buttons for saving active G15 toggles vs future mapping draft |
| Thumb deadzone horizontal/vertical **10–200%** with camera-OFF cyan hand preview | Fixed 13-pose picker and 20 action ID choices for **future** mapping |
| Diagnosis G17 startup and G15 lock/stop | Per-pose draft enabled, cursor allowed, trigger dwell, hold start, max hold, cooldown, repeat |
| Per-session literal G15 consent + START/STOP/F12 | Explicit draft-only status: **not yet connected to mouse, camera, keyboard or Mic** |
| Save tuning only, never overwrites mapping toggles | Two separately saved stores; no camera startup or OS actions from editing |

**Migration of working legacy settings:** G15 runtime still reads **`workspace/avatar/capri-gesture-preferences.json`** and receives the identical launch arguments. Only the three legacy action toggles move visually to Gesture Mapping. They can be saved there with `SIMPAN MAPPING AKTIF G15` and still take effect at the next separately consented session. In Gesture Control, `Snapshot()` now merges CURRENT saved flags before saving/starting so an old page cannot inadvertently reset mapping toggles to stale values. No implicit permission is granted by editing.

**Separate future mapping draft:** local file `workspace/avatar/capri-gesture-mapping-v1.json`; **schema version 1**, exactly **13 fixed pose IDs** and **20 fixed action IDs** (no arbitrary shell/text/keystrokes), bounded numeric timing, safe defaults, protected `open_palm` and `neutral_none` forced to `pause_release` and enabled, no cursor. File has JSON duplicate-key rejection, max size, symlink/path checks, atomic write and fail-closed default. The C# constant `RuntimeDispatcherEnabled=false` documents non-execution. Saving a draft NEVER changes the Python G14/G15 runner. There is no preview of live gesture or permission shortcut in this branch.

**Deliberate exclusions:** do not wire future `left_click`, `right_click`, `drag`, `capri_mic_hold`, `forward`, `backward`, `keyboard_slot_1..5` to Windows/voice until separate G20 permission + G21–G24 dispatcher acceptance. G18.2 read-only camera preview is separately pending.

## Owner G19.2 actual QA correction (2026-11-27 WIB)

**G19.2 actual:** Python curated **729/729 PASS** and main app .NET build **SUCCESS** (old CS0649 warning); desktop smoke **FAILED TO COMPILE** with CS0103/CS0246 mapping profile type not found in `Program.cs`. **720/0 smoke was NOT achieved**. The separate G19.2.1 hotfix adds missing `Compile Include` in smoke csproj. Use [G19.2.1 exact QA](C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md) and latest branch instead of attempting to validate this known-failing parent again.

## Owner exact Windows QA commands (safe / camera OFF)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-gesture-mapping-separated-ui

python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Expected, NOT yet owner observed for G19.2:** curated **729/729**, desktop smoke **720 checks/0 failures** (+12 pure .NET C# checks), desktop build success (old CS0649 warning may persist).

**Manual UI acceptance:**
1. Close other Capri instances; run `.\Start-Capri-Full.cmd` and open Settings in Capri.
2. In **CAPRI AVATAR**, confirm separate **Gesture Control** and **Gesture Mapping** sidebar entries, both Night City themed and individually scrollable.
3. Open Gesture Control; verify horizontal and vertical deadzone each accept **10, 100, 200%**, original live visual remains, and Start/Stop + G15 typed consent appear ONLY on Gesture Control. Camera should still be OFF.
4. In Gesture Mapping, verify old Hold Kiri, Hold Kanan and Scroll 4 arah toggles are shown only there. Change one harmless G15 toggle (e.g. scroll OFF), choose **SIMPAN MAPPING AKTIF G15**, switch back to Gesture Control, change/save sensitivity; return to Mapping and verify toggle remained saved. Restore the previous scroll setting if desired; **do not start real gesture** solely for this test.
5. In draft section pick **Shaka**, choose `Klik tengah`, set dwell `500`, enable the *draft-only* flag, save. Switch to OK and back; close/reopen Settings and verify persisted. Check `workspace/avatar/capri-gesture-mapping-v1.json` exists and **G15 legacy JSON** remains separately intact. **No mouse click or Mic should occur while editing**.
6. Select `Telapak terbuka` and `Tidak terdeteksi`; action must remain locked to release. Cancel/close without any new session; no input started.
7. Confirm Satou persona does **not** show either Capri-exclusive mapping menu; Capri Voice Chat/Mic remain as before; F12/Stop mechanism unchanged. Existing warning `CS0649` is unrelated.

## Future roadmap

- **G18.2:** read-only live camera pose label/ambiguity preview under existing G15 explicit consent; separate media/window from action permission (no auto-start).
- **G19.3:** versioned mapping editor improvements, per-pose visual feedback, future keyboard-slot configuration, schema migration/UI acceptance, no new OS actions until permitted.
- **G20:** local Night City modal, slash/`/` entry, manual `Mulai Gesture` consent protocol migration in both GUI/Python and preview ON/OFF.
- **G21–G25:** mouse/scroll dispatcher, navigation, existing Capri Mic gesture ownership, restricted keyboard slots, native safety acceptance and release checkpoint. Before G21, verify actual physical F12/Stop, button release and cursor/scroll no-takeover.

[Project status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
