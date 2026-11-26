# S15 C6.8 — Capri Avatar Voice Confirmation Popup (Night City)

**Branch:** `feature/s15-c6-8-avatar-voice-confirmation-popup`  
**Base:** `feature/s15-c6-7-5-env-duplicate-safe-save`  
**Status:** implementation committed. Python native regression, Windows .NET build/smoke, live GUI/voice acceptance **not yet verified**.

## Owner request (2026-11-26)

Move uncertain or missing STT transcript confirmation away from terminal-only interaction and show a compact Night City/dock-styled popup to the left/right of the Capri avatar. If overlapping the existing speech bubble, place it below the bubble when the monitor has room. Use **three vertically stacked buttons with exact Indonesian labels:** `Bicara Lagi`, `Ketik Ulang`, `Benar`. Keep F7/F8/F9/ESC as fallback.

## Implemented behavior

- Python VoiceEngine remains the single owner of microphone, confirmed transcript, tools/permissions and response. No second recorder, AI/provider migration or new tool permissions.
- On `confirm_required` and `correction_required`, Python emits bounded `voice.confirm.prompt` with a new random `confirm-<32 hex>` token. The existing `voice.phase=confirming` remains authoritative. If local Whisper returns empty text and the GUI/voice confirmation is enabled, the owner now offers an *empty review* rather than silently returning to idle.
- Capri-only WinForms popup uses the existing `DockVisualStyle` palette and vertically stacked buttons:
  - **Bicara Lagi:** sends `retry`; owner dispatches its original F9 recording path. No automatic retry without a click.
  - **Ketik Ulang:** opens the inline edit field. Press a second time to submit the full replacement transcript to Python for validation; user must then press **Benar**. The Benar control stays disabled until Python echoes the accepted `voice.preview` text. If transcript is empty, Benar starts disabled.
  - **Benar:** sends `accept`; owner invokes existing F8 transcript confirmation. **F8 is never tool permission.** Stale tokens, wrong phase, wrong character and foreign feeds are ignored.
- Position policy follows current visual sprite bounds, prefers left/right side inside monitor work area, and falls below bubble if its chosen side overlaps. Does not resize or move the accepted C5.7 speech bubble.
- Popup dismisses when leaving voice confirming phase, and is disposed with AvatarForm. Terminal shortcuts still work. Terminal F7 edits are mirrored into the popup via the established `voice.preview` channel.
- Visual feed reader only enqueues strictly validated `voice.confirm.action` requests; Python owner-loop verifies matching random pending token, phase, character and feed identity. The pending prompt is protected against eviction by noisy visual-stream queue traffic. No arbitrary GUI command execution, voice/tool approval bypass or context sharing.

## Safety and scope

No changes to UI styling/geometry of bubble, Chat/All Chat, current manual Mic default and experimental Mic auto-stop toggle, audio detection thresholds, Whisper/STT models, Supertonic, model/provider selection, avatar physics or owner-local settings/.env. Provider migration to Groq/Qwen remains explicitly deferred.

### Limitations requiring manual acceptance

- Voice popup is available only in managed Capri avatar sessions; terminal fallback remains for other environments.
- Physical-monitor/window focus, avatar/bubble overlap and no-activation/TopMost behavior cannot be confirmed without owner Windows acceptance.
- Inline typing needs **Ketik Ulang twice** (first to enter edit mode, second to submit changed text), then **Benar** separately.
- A command may not complete if the existing GUI process/pipes are unavailable; F7/F8/F9/ESC remain the recovery path.
- Transcript fallback on empty speech is conditional on `voice_confirmation=true`; non-confirming/fail-closed modes are unchanged. Terminal F7 can now type a replacement even when the captured transcript is empty.
- Very long pending transcripts (over 500 characters) intentionally stay in the original terminal review rather than showing a truncated visual transcript with a misleading Benar button.

## Owner QA commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-8-avatar-voice-confirmation-popup

python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_3_acoustic_speech_end.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_2_mic_timeout_audit.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_1_mic_speech_recovery.py" -v

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Do not delete owner-local `.env`, `.env.backup`, custom JSON, audio manifests, scripts, dataset files or avatar packs. No destructive `git clean` or force reset.

## Visual & functional acceptance checklist

1. Mic starts and stops manually (experimental auto-stop OFF by default). STT returns ambiguous text: popup shows near Capri with transcript and exactly **Bicara Lagi / Ketik Ulang / Benar** vertically.
2. Click **Benar**: transcript is submitted through the existing F8 code; popup closes on processing phase. Tool approval remains a separate boundary.
3. Click **Bicara Lagi**: old pending transcript is not submitted; same existing recorder starts again; popup closes on recording phase.
4. Click **Ketik Ulang** and modify text. Click **Ketik Ulang** again to save; **Benar** becomes enabled only after validated echo. Click **Benar** and check the exact corrected sentence goes to Capri.
5. Whisper returns empty transcript: popup offers retry/edit, but **Benar** disabled. Enter text through Ketik Ulang, save, then confirm explicitly.
6. Move avatar near each monitor edge, left/right and while the answer bubble is visible. Popup must remain in the work area; if bubble overlaps the preferred side, popup should appear below it if room exists.
7. Verify F7/F8/F9/ESC fallback still works, stale clicks cannot submit after phase change, and popup never opens tool approvals. Check Chat/All Chat, C5.7 bubble, avatar motion, theme consistency and Settings duplicate-key fix.

**Rollback:** switch to the intact C6.7.5 branch after checking local `git status`; do not overwrite local owner files.

