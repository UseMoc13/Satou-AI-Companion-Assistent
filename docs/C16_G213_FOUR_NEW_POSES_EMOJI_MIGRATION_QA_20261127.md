# C16-G21.3 — 17 Finger Poses, Emoji-Labeled Dropdown, Legacy Mapping Migration

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g21-3-17-pose-catalog-emoji-migration`  
**Parent:** `feature/c16-g21-2-bounded-drag-release-reliability`  
**Windows QA:** G21.3 implementation committed, new tests/build/native recognition **PENDING**. Do not represent targets as passed on this branch.

## Actual owner baseline (Pasted text 20261127-101649)

- Owner checked out G21.2, `py_compile` PASS.
- G21.2 focused drag **23/23 PASS**; G21.1 dispatcher **13/13 PASS**; G19.3 mapped runtime **27/27 PASS**.
- G9 offline curated **860/860 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`).
- .NET main desktop build **SUCCESS** (old `CS0649 SettingsForm.receiveFacts` warning), smoke **805 checks / 0 failures PASS**.
- Capri Full launched through `.\Start-Capri-Full.cmd`, Supertonic+Whisper ready for F9. Owner says G21.2 good; log does NOT contain real camera Drag/F12/STOP/UP or new-pose recognition evidence. User requests four added poses and visible emoji on each pose dropdown label.
- Other untracked local files/backups exist. Never reset/clean/delete them.

## Four requested new poses

| Exact ID | Finger pattern (Thumb, Index, Middle, Ring, Pinky) | UI label |
|---|---|---|
| `middle_only` | 0, 0, 1, 0, 0 | 🖕 Jari tengah |
| `pinky_only` | 0, 0, 0, 0, 1 | 5️⃣🖐️ Jari kelingking |
| `thumb_index_middle` | 1, 1, 1, 0, 0 | 👍3️⃣ Jempol + telunjuk + tengah |
| `index_middle_ring` | 0, 1, 1, 1, 0 | ✌️3️⃣ Telunjuk + tengah + manis |

Only these exact five-bit patterns are newly recognized; other unknown combinations remain safe `cursor_only`/ambiguous. Existing Open Palm/neutral release, thumb-index OK contact ambiguity checks, G14 physical safety, F12 and consent unchanged. One-finger pinky/ring have no visually exact standalone emoji, so labels use a visible finger-count/index marker and the exact written finger names; emojis are **pure UI labels** and never sent as action IDs or saved in mapping JSON.

**Implementation files:**
- `satou/control/gesture_pose_catalog_g18.py`: 4 explicit new patterns in `_STATES`, 4 display labels in `POSE_LABELS`. Existing recognition method remains unchanged (same geometry and fail-closed invalid input).
- `satou/control/gesture_mapping_profile_g193.py`: add four IDs to fixed `POSE_IDS`, preserve immutable `LEGACY_POSE_IDS` 13-set, allow exactly either 13 complete legacy rows or 17 complete current rows in strict Base64 v1 snapshot. For legacy, append 4 new `PoseRule` objects with **Action=none, Enabled=false, MoveCursor=false, Hold=false**; no permission is silently added. Reject 12, 14–16, duplicate, unknown or wrong 13-row subsets; existing syntax/timing/unsupported action checks still apply.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs`: old 13 `LegacyPoseIds` kept in exact original array order; `AddedPoseIds` appended; `PoseIds`/matching `PoseNames` now 17. Every name starts with emoji. Default new four rows are disabled. `UpgradeLegacy` reads only a strict complete prior 13-row v1 profile, validates every old row and pose ID, adds four disabled rows **in memory**, preserves old mapped action/modes/timings/RuntimeEnabled; it does **not** write the file on Load/Start. Only a deliberate Save serializes 17 rows, still v1.
- `apps/satou-desktop/SettingsForm.cs`: dropdown hint says 17 poses; existing `MakeMappingChoice`, shared single-popup lifecycle, click-outside/ESC, selection and G20.2 confirmation unaffected.

## QA and safety

- `tests/test_c16_g213_pose_expansion_migration.py` adds **18 fake-only tests** including four patterns, actual local finger classifier signatures, 150ms stability and instant lost-hand neutral release, exact legacy 13-set migration and unchanged old data, malformed subset/unknown rejection, new poses default disabled, each newly mapped pose invoking one fake click only after neutral rearm. Import old fixture as **module alias** (does not rediscover its TestCase).
- Existing `test_c16_g181_extended_pose_catalog.py` fixed registry expectation updated to 17 while keeping **16** original tests; existing `test_c16_g193_mapping_runtime_optin.py` immutable snapshot expectation updated to 17 while keeping **27** original tests.
- G9 curated adds 18, total target **878/878** (owner G21.2 baseline 860/860). Other runtime tests unchanged.
- Desktop smoke adds **8 assertions** to verify original-13-order/new-17-label parity with emoji, new poses safe OFF, old v1 13-row profile migration preserving custom Shaka action/timing, no rewrites when loading/starting, exact safe 17-row approved snapshot, Save roundtrip, invalid subsets refused. Target **813 checks / 0 failures** (owner parent 805/0).
- Does not modify native Win32 cursor, camera, mic, cloud, startup consents or dropdown lifecycle. Python 13/17 validators are aligned. No auto-enable of new gestures.

## Windows commands: offline tests FIRST

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-3-17-pose-catalog-emoji-migration

python -m py_compile satou/control/gesture_pose_catalog_g18.py satou/control/gesture_mapping_profile_g193.py
python -m unittest discover -s tests -p "test_c16_g213_pose_expansion_migration.py" -v
python -m unittest discover -s tests -p "test_c16_g181_extended_pose_catalog.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Expected, NOT current evidence:** G213 18/18, G181 16/16, G193 27/27, G9 **878/878**, .NET desktop build success, C# smoke **813/0**. If QA fails, do not advance to physical input and issue a narrow forward fix. Do not reduce expected tests simply to hide regressions.

## Native acceptance after automated green

1. Open Capri via `.\Start-Capri-Full.cmd`; camera remains OFF on launch. Open **Settings → Capri Avatar → Gesture Mapping → Pilih pose** and verify 17 visible entries each with emoji. Four new poses appended at bottom. Verify names and exact visual ordering. Reopen the list repeatedly, use ESC and click outside, then switch to Teleport FX; the G21.1.2 single-popup fix must still prevent stacking.
2. Before saving anything, confirm old saved Shaka/other 13 pose actions/timings/flags still appear exactly as previously configured. New four rows should be disabled (`Aksi: Tidak ada aksi`); loading them must not move cursor or enable camera.
3. For live recognition, after deliberate G20.2 **Mulai** only, test one new pose at a time in the camera on an empty safe desktop. Pose should appear under its stable ID, without false classification as old pose. Note that current G18.1 recognizer uses finger geometry heuristics—visual hand overlap, occlusion or bent thumb may need real-camera calibration before treating the new pose as reliable.
4. If operator wants to map a harmless action to a new pose, enable a single new pose explicitly, Save, and use a new approved session; check neutral rearm and Open Palm/F12/STOP releases. Do not use drag in destructive UI.
5. Existing G21.2 drag and G21.1.2 dropdown behavior, Capri voice F9 and Chat `/` Start, G19.6 camera FPS/Read/Drop telemetry should remain unaffected. These real-device conditions are PENDING until user verifies them.

## Next milestone

After both automated and manual acceptance, resume **G22 — Forward / Backward** as a separately permission-gated action. Do not silently enable it or Mic Hold/keyboard slots in this pose catalogue milestone.

**Privacy, continuity, and Git safety:** no camera/mic data or cursor coordinates in cloud companion, no automatic loading of private data, no changes to owner untracked `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, scratch files, local JSON, voice manifests. No `git clean`, `git reset --hard`, force push or broad-stage operations.
