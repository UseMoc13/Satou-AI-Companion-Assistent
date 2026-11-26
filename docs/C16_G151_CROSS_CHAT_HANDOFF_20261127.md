# C16 G15.1 — Cross-chat continuity and recovery handoff (2026-11-27 WIB)

## Authority and state

- **Continue on:** `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`. This is the Capri preview identity / Gesture Settings / voice-launch recovery branch; **do not roll back C16 to S15**.
- **Parent:** `feature/c16-g15-capri-gesture-settings-controller` (G15). Historic Capri baseline: `feature/s15-c6-13-dock-seat-overlay-precedence`.
- **Pinned safety/recovery refs:** `checkpoint/s15-c613-capri-ui-voice-baseline-20261127` and `checkpoint/c16-g15-617py-640desktop-build-20261127`.
- **GitHub branch comparison checked in continuation chat, before this handoff commit:** S15 C6.13 → G15.1: ahead 541 / behind 0; G15 → G15.1: ahead 11 / behind 0. These are *historical snapshot counts*, not timeless current totals.
- **Current code audit:** `Program.cs` has explicit `--preview-capri`; unmanaged `AvatarForm` selects Capri visual identity from the Capri Desktop pack and keeps managed voice identity authoritative; `SelectPack` switches `ChatPanel` character/theme and rebuilds pack-specific Settings; `SettingsForm` adds Gesture only for Capri; `ToggleCapriMicrophone` denies preview Mic without Python voice. The existing S15 `ChatPanel.cs` and mic pipeline were not replaced.
- **Uploaded archive exclusion:** the provided `satou ai assistant and companion.zip` contains only an older `ai-assistant/` layout; it is **not** a source-of-truth checkout for the current C16 repository (no `apps/satou-desktop`, `satou/control`, or `docs/PROJECT_STATUS.md`). Never overwrite GitHub C16 files from that archive or copy its DB/credentials into commits.

## Verified versus pending

| Evidence | Status |
| --- | --- |
| Owner G15 Python focused 24/24; startup center 5/5; curated offline 617/617 | PASS on G15 before recovery |
| Owner G15 desktop smoke 640/640 and .NET build (legacy CS0649 warning) | PASS on G15 before recovery |
| New G15.1 Python aggregate (expect 617/617), WinForms smoke (expect 646 checks), .NET build | **PENDING native Windows execution** |
| G15.1 visual-preview Capri Night City Chat and answer-only All Chat | **PENDING visual acceptance** |
| G15.1 Settings → CAPRI AVATAR → Gesture Control and pack-switch refresh | **PENDING visual acceptance** |
| G15.1 managed Capri Mic `voice.ready`, timer, F9/F8/F7, confirmation, speech answer bubble | **PENDING real voice acceptance** |
| G14.4 real gesture runtime `cursor_move_failed` and `manual_pointer_takeover` | **OPEN**; not cured by UI integration |

Historical 617/617 and 640/640 results must not be presented as new G15.1 tests. A missing `voice.ready` in `dotnet run` preview is expected, **not** proof that the installed microphone is broken.

## Safe Windows continuation

Start at the root of the user's existing repository. Review uncommitted changes before checkout; do not destroy local files:

```powershell
git status --short --branch
git fetch origin
git branch --list "feature/c16-g15-1-capri-preview-identity-voice-launch-recovery"
# If local branch does NOT exist:
git switch --track origin/feature/c16-g15-1-capri-preview-identity-voice-launch-recovery
# If it already exists, use instead:
# git switch feature/c16-g15-1-capri-preview-identity-voice-launch-recovery
# git pull --ff-only
```

If local tracked edits could be overwritten, preserve them before switching; **never** use `git clean`, `git reset --hard`, blanket `git add -A` or force-push.

Run tests **without accessing webcam or moving the physical cursor**:

```powershell
python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v
python -m unittest discover -s tests -p "test_c16_g144_startup_center_scroll_stationary.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Then **separately** validate the correct two GUI launch modes:

```powershell
# Visual preview: Capri sprites + Night City Chat/All Chat + Gesture page; Mic cannot record.
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri

# Fully managed voice session: Capri Mic, Chat, All Chat, bubble and voice pipeline.
# Close visual preview before starting this session.
python main.py --voice --avatar --character capri
```

Acceptance: Capri **Chat** is Night City answer+input; **All Chat** is answer-only history/navigation; Gesture Control is under **Settings → CAPRI AVATAR** and does not auto-start camera; Mic works only after managed `voice.ready`. Verify visual pack switch away/back updates theme/navigation. For Mic failures in managed mode, capture **sanitized startup/voice-phase/error logs**, never raw audio, API keys, .env, screenshots or private memories. For gesture, leave left/right holds OFF initially and require exact typed consent for each camera+OS-control session; F12 remains stop. Do not infer physical safety from mocks.

## Next gate and documentation order

1. Gather actual owner Windows QA output and preview observations; separate pass/fail for five acceptance targets rather than blanket "fixed."
2. If any fails, isolate the affected component and patch forward from **G15.1** on a small follow-up branch. Preserve S15 Capri UI/voice and the entire C16 Gesture line.
3. Update this handoff and `docs/PROJECT_STATUS.md` with exact evidence, commands, commit ref and remaining defects. Keep the historic `docs/C16_G151_CAPRI_UI_MIC_LAUNCH_RECOVERY.md` as the detailed root-cause document.

Read alongside `docs/C16_G151_CAPRI_UI_MIC_LAUNCH_RECOVERY.md`, `docs/C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md`, `docs/CAPRI_FEATURE_REGRESSION_BASELINE.md`, and `docs/PROJECT_STATUS.md`.
