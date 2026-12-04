# C16-G15.1 — Capri Night City Chat / All Chat / Mic & Gesture Settings Recovery Audit

**Date:** 2026-11-27 (WIB)  
**Recovery branch:** `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`  
**Base (preserved):** `feature/c16-g15-capri-gesture-settings-controller`  
**Last Capri UI/mic milestone:** `feature/s15-c6-13-dock-seat-overlay-precedence`  
**Status:** changes committed, Windows build/smoke and real GUI/voice acceptance PENDING.

## Why this audit was necessary

After the user ran all G15 Python QA (**24/24 focused**, **5/5 cursor center**, **617/617 aggregate**), desktop smoke (**640 checks, 0 failed**) and .NET build (success, only pre-existing `CS0649` warning), they launched:

```powershell
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj
```

They observed:
- **Gesture Control** Settings page missing;
- Capri Chat and All Chat appearing to use an old visual design;
- Capri Mic button not working.

The issue must **NOT** be assumed to be lost source files without comparing historical branches.

## Recovery checkpoints — pinned on 27 November 2026

Two independent, exact Git refs were created so this history remains
recoverable even after newer feature branches advance:

- `checkpoint/s15-c613-capri-ui-voice-baseline-20261127`: frozen ref to
  the last S15-specific Capri Night City Chat/All Chat, Mic, voice confirmation
  and overlay baseline. **Not** intended for direct regression rollback of
  today's C16 code, because doing so would discard C16 Gesture/PC Control.
- `checkpoint/c16-g15-617py-640desktop-build-20261127`: frozen ref to
  the exact G15 branch that the owner verified with **617/617 Python QA**,
  **640 desktop smoke checks**, and successful .NET build (old CS0649 warning).
  The owner had not yet performed full GUI/mic hardware acceptance on this
  checkpoint.

Use branch comparisons or retrieve individual files from these checkpoints,
NOT destructive `git reset --hard` on the owner's local working directory.
This recovery branch is separate and does not modify either checkpoint.

## Evidence: historical Capri UI is still in the G15 Git ancestry

From GitHub branch compare `S15-C6.13 ... G15`: status **ahead by 530 commits, behind 0**. The cumulative change summary did **not** report removal or modification of `apps/satou-desktop/ChatPanel.cs`, `CapriHoverBar.cs`, `CapriMicControlPolicy.cs`, `CapriChatPanelModePolicy.cs`, `satou/desktop_bridge/voice_feed.py` or `satou/voice/engine.py`. Therefore the last Capri UI/mic source was **inherited unchanged**, rather than accidentally reverted in G14/G15.

Historical milestones and QA contracts, all available under `docs/`:
- **S15 C5.7**: accepted Capri answer bubble geometry, bottom spacing and text layout. Docs: `S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md` / `S15_C5_7_CONSISTENT_BUBBLE_BOTTOM_SPACING.md`.
- **S15 C6.2 / C6.2.1 / C6.2.2 / C6.3 / C6.4**: Night City Chat with input and answer; answer-only All Chat with `<` / `>` and optional Single/All toggle, stable repaint/history, user question pairs. Docs: `S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md`, `S15_C6_2_1_ALLCHAT_SINGLE_ALL_TOGGLE.md`, `S15_C6_4_CHAT_USER_MESSAGE_PAIRS.md`.
- **S15 C6.5–C6.7.5**: local GUI Mic control, timer, silence timeout, manual-safe defaults, duplicate `.env` save repair. Docs: `S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md`, `S15_C6_7_4_MANUAL_SAFE_EXPERIMENTAL_MIC.md`, `S15_C6_7_5_SETTINGS_DUPLICATE_ENV_RECOVERY.md`.
- **S15 C6.8–C6.13**: voice-confirmation UI/actions, spoken confirmations/cache, dock overlay z-order and seating behavior. Final Capri-specific branch: `feature/s15-c6-13-dock-seat-overlay-precedence`; docs `S15_C6_13_DOCK_SEAT_OVERLAY_PRECEDENCE.md`.
- **C16 G15**: gesture settings page + local Python subprocess integration, independent from voice UI. Docs `C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md`.

## Confirmed root cause

1. **Wrong startup mode for Mic.** A bare `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj` opens a WinForms *standalone visual preview*, not a voice-managed session. `Program.cs` says so, `AvatarForm` sets `managedPack = null` without `SATOU_VISUAL_EVENTS_STDIN=1`, and no Python `VoiceEngine` can send `voice.ready`. The GUI Mic sends `voice.control` via the private pipe to the voice owner and must refuse to record when not connected. It is **correct and safer** that bare preview does not open microphone devices.
2. **Preview visual identity mismatch.** Previously, `AvatarForm` assigned `characterName = "Satou"` whenever `SATOU_MANAGED_CHARACTER` was absent, even if the persisted/selected visual `packId` was `capri-desktop`. Meanwhile, `ChatPanel.IsCapriPanel` only returns true when `characterName == "Capri"`. This mismatch made the **old Satou chat layout appear with Capri sprites**. `SelectPack()` updated only sprites/pack ID, not ChatPanel identity.
3. **Gesture Settings visibility.** `SettingsForm` correctly restricts `BuildCapriGesture()` to `SettingsPackId == "capri-desktop"`; `SettingsPageRegistry` labels the tab **Gesture Control** under the **CAPRI AVATAR** navigation group. When the preview remained in default/Satou pack, the tab did not exist. If Appearance changed packs within an already-open SettingsForm, the old form still retained its original page list until manually reopened.

These causes explain the observed cluster without discarding S15 UI/mic changes. A separate genuine voice error after the correct managed launch is still possible and would require fresh logs; it is NOT claimed solved by this preview fix.

## Recovery implementation

New `CapriPreviewIdentityPolicy.cs` introduces a pure visual-only mapping: Capri Desktop pack → Capri visual Chat; other packs → Satou visual Chat, **with no model/voice/tool permission**.

- `Program.cs`: explicit `--preview-capri` argument. It chooses Capri Desktop *visual pack only* via `SATOU_PREVIEW_PACK`, rejected inside already voice-managed children. Unknown flags are rejected with a guide to correct startup commands. Bare dotnet-run remains a preview, not secretly promoted to a voice process.
- `AvatarForm.cs`: standalone preview now derives ChatPanel identity from restored Capri visual pack or explicit preview argument, preserving S15 Night City Chat/answer-only All Chat. On changing Appearance pack, `SelectPack()` now switches visual ChatPanel identity and theme, and defers a SettingsForm rebuild so the **Capri Gesture** page and Night City Settings palette appear immediately. Managed `voice.ready`/mic/character switch remains authoritative and unchanged. Preview Mic explains it requires Python voice engine rather than encouraging F9 on a preview that cannot record.
- `CapriPreviewIdentityPolicy.cs`, `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`, `Program.cs` desktop smoke: six added pure checks for Capri versus Satou layouts, Chat and All Chat visibility, proper preview command, and Capri-only Settings. These tests do not open camera/mic or send Windows input.
- `README.md` and `docs/PROJECT_STATUS.md`: permanently record the distinction between two entrypoints, the protected Capri S15 milestones and G15 ongoing gesture integration.

No old model, voice, ChatPanel, F7/F8/F9/ESC, Gemini/Groq provider, camera model, sprite pack, local `.env`, files or memory behavior is changed. No untracked files were touched. The separate G15 gesture runtime still requires manual typed consent and F12 stop.

## Run modes: do not confuse them

### Full Capri: voice, Mic and Night City Chat

Run from the repository root, using the Python interpreter with the **project's existing voice/STT/TTS dependencies**:

```powershell
python main.py --voice --avatar --character capri
```

This is the exact documented command in the earlier S15 C6.5 and C6.13 milestones. Python voice runtime is the owner; the GUI starts with `SATOU_VISUAL_EVENTS_STDIN=1`, `SATOU_MANAGED_CHARACTER=capri`. A real `voice.ready` must be received before Mic becomes actionable. The initial character is Capri, so Chat and All Chat must use Night City.

### Capri visual preview, no microphone/voice/AI

```powershell
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri
```

This explicitly shows Capri sprites + Night City Chat/All Chat + Capri Settings → CAPRI AVATAR → **Gesture Control**. The preview cannot receive `voice.ready` and will explain that Python voice mode is required when Mic is pressed. No model, microphone, or camera auto-start; gesture Start separately demands exact one-session permission.

The pre-existing bare `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj` is also only a visual preview. It initially uses saved visual pack or default Satou; there is no guarantee it starts Capri.

## Windows acceptance steps (required)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g15-1-capri-preview-identity-voice-launch-recovery

# No real webcam or mouse:
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# Then visual-only Capri preview:
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri
```

**Expected QA (not measured by assistant):** Python G15 same **617/617** curated suite; desktop smoke **646 checks PASS**, .NET build PASS. G15's previous **617/617**, smoke **640 PASS**, .NET build PASS are owner-verified; G15.1 adds six smoke checks, so new count is an expectation.

In preview, verify:
1. Capri Settings shows **CAPRI AVATAR → Gesture Control**; it retains speed, smoothing, scroll, thumb deadzone, hold toggles and manual Start/Stop.
2. Click **Chat**: Night City theme with compact answer plus input. Click **All Chat**: one answer at a time, previous/next navigation, no text input; optional "Semua" toggles to answer-only list. No old gray Satou toolbar for Capri.
3. Change Appearance pack from Capri to Satou/default, then back: Settings page set, Chat theme and character identity must update without waiting for app restart; after Satou change the Capri-only Gesture tab must disappear.
4. Mic in preview must display a clear message that voice runtime is absent; it must NOT attempt to open the microphone.
5. Close preview. Now run the **full Python voice** command above and test Capri Mic, timer, F9/F8/F7/ESC, transcription, answer bubble and Chat/All Chat in managed mode. If the mic fails here, capture the error or phase message (no audio or API keys) for a specific voice-path audit.
6. For gesture integration, initially keep left/right hold OFF and do not start camera until ready to test; F12 and Stop must remain available.

## Remaining risks and checkpoints

- There was no evidence that S15 C6.13 code was missing: compare G15 to S15 C6.13 was **530 commits ahead, 0 behind**, with the named Chat/voice source files inherited. **Do not revert the entire repo to the old S15 branch**, which would discard all C16 PC Control and Gesture milestones.
- The G14.4 real native `cursor_move_failed` and `manual_pointer_takeover` problems remain unresolved. The G15 GUI bridge does not make camera/OS input automatically safe or verified.
- Full managed Capri Mic after correct Python launch has not been re-tested on Windows since this fix. Separate permission, driver, audio engine and model issues may still exist; do not claim successful capture without new evidence.
- There are numerous user-local untracked files including `.env.backup`, `benchmarks/`, `tests/audio_manifest.local.json`; preserve all. Never `git clean`, `git reset --hard`, `git add -A` or force-push as a recovery technique.
- Always consult **this file + `docs/PROJECT_STATUS.md` + latest S15 C6.13 and G15 docs** before creating a new Capri branch. Explicitly distinguish runtime launch mode from source regression.

**Rollback:** `feature/c16-g15-capri-gesture-settings-controller` is still unchanged, and `feature/s15-c6-13-dock-seat-overlay-precedence` remains the historical Capri UI baseline. G15.1 changes only the standalone visual preview identity/startup and its documentation/smoke guard.
