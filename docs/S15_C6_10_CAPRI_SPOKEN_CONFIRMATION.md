# S15 C6.10 — Natural spoken Capri voice confirmation

**Branch:** `feature/s15-c6-10-capri-spoken-review-bubble` (from accepted-test S16 A1)
**Date:** 2026-11-26
**Status:** implemented; Windows/local Supertonic and bubble/audio acceptance pending.

## Owner checkpoint and evidence

Before changing voice code, the project status was committed on S16 A1 with the owner's **7/7 passed** `test_s16_a1_dual_mode_readiness.py` results and successful Capri voice/avatar and Satou terminal startups. `/s16-readiness` reported **BELUM SIAP**, correctly identifying six blockers. **Both characters still used legacy `gemma3:4b`**, unchanged intentionally. Native Windows C6.9 foreground and broader smoke acceptance remain pending.

The owner's local `git status --short --branch` showed untracked `.env.backup`, `.env.backup-before-settings-fix`, scratch command-named files, `benchmarks/`, personal S12 JSON, user workspace files, an experimental script and audio manifests. **Do not delete, overwrite, stage or commit any of these files.** Do not run destructive git reset/clean.

## Regression cause

C6.8.1 intentionally disabled `VoiceEngine._start_confirmation_audio()` for managed Capri to stop the old terminal text being read aloud (e.g. F7/F8/F9/ESC instructions). This correctly removed the undesirable narration, but it also removed all TTS from natural voice-confirmation bubble questions. The popup and Night City four-button workflow worked visually without audible Capri acknowledgement.

## Scoped correction

- `satou/voice/confirmation_style.py`: `review_spoken_text()` derives a short local spoken line from the **same personality-aware message** used in Capri's existing bubble. For short transcripts (at most 90 printable chars), it additionally says the captured words; for longer text it directs the user to the bubble instead of voicing an incomplete/truncated guess. No remote model, memory, screen or tools are called.
- `satou/voice/engine.py`: the existing separate review-TTS worker now accepts `capri_review_text` explicitly for managed Capri. In `confirm_required` and `correction_required`, it uses the locally generated natural sentence. Legacy terminal-only spoken confirmation is untouched. The existing `voice_spoken_confirmation=false` still suppresses review audio. Review audio **does not advance VoicePhase to SPEAKING** or send unconfirmed text to the model.
- New nonce-bound `voice.confirm.action = pause` stops only review TTS while the user opens **Ketik Ulang** through the already accepted `CapriQuickComposer`. It does not approve, clear, upload, execute or modify the pending transcript; F8 still confirms. Existing ESC, F9 and F8 stop review audio as before. The GUI packet is validated and checked again against the authoritative pending nonce, phase, character and feed.
- No edits to model/provider routing, current `gemma3:4b`, Mic experimental/manual policy, avatar motion, topmost, dock, bubble placement, four-button dimensions, Chat/All Chat or user settings.
- Added synthetic offline tests for uncertain/empty speech, disabled spoken confirmation, local no-shortcut wording, cancel and pause.

## Owner Windows QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-10-capri-spoken-review-bubble

python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Use a deliberately unclear/unknown phrase. Capri should display a natural confirmation in **the existing bubble** and speak a short matching line through local Supertonic. No F-key list should be read aloud; the four compact Night City buttons remain unchanged.
2. Test an empty Whisper transcript. Capri should invite retry/typing through **voice + bubble**; Benar stays disabled until corrected.
3. Try **Ketik Ulang** while audio plays: it should stop speaking and open the existing right-click Quick Input; the pending transcript remains unapproved. After validation/Benar, the **actual AI answer** still appears in Capri's original bubble.
4. Test **Bicara Lagi**, **Batal** and **Benar** during playback. Review TTS stops; no stale audio overlaps the next recording/answer. F7/F8/F9/ESC remain available.
5. Turn off the existing `SATOU_VOICE_SPOKEN_CONFIRMATION` setting and restart; confirmation should be visually available but silent. Turning it back on restores local spoken review.
6. Test Capri's dock/Settings always-on-top state separately: C6.9 still requires owner acceptance and this stage did not change it.

**Test claim boundary:** The tests are committed but not yet run in this GitHub-only editing session. Do not infer actual Supertonic/device playback, .NET build, desktop smoke, UI positioning or C6.9 acceptance.

**Rollback:** go back to `feature/s16-a1-dual-mode-readiness-audit` after inspecting local Git state. Do not destroy local untracked or private files.
