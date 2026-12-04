# S15 C6.7.4 — Manual-safe Mic with opt-in experimental auto-stop

**Date:** 2026-11-26  
**Branch:** `feature/s15-c6-7-4-mic-manual-safe-experimental`  
**Base:** accepted-code lineage C6.7.3, with latest owner QA failures  
**Status:** implementation committed; Windows validation and manual user acceptance **pending**.

## Evidence from Windows owner log (C6.7.3)

The owner ran new focused Python suites: C6.7.3 7/7, C6.7.2 11/11, C6.7.1 10/10; .NET build passed with existing CS0649 warning, desktop smoke 609/0. These checks **did not** validate real-world speech segmentation. Mic audio was cut during speech and after a brief pause; no-speech capture reportedly lasted ~12 seconds, and a resumed utterance was truncated at ~14 seconds.

Representative log: `decision=submit frames=96 fft_strong=False fft_possible=True` with Whisper returning **no speech**; `decision=verify frames=52 fft_strong=False fft_possible=False` with low-confidence language misdetection; `decision=verify frames=154 fft_strong=False fft_possible=False` showing fallback at ~19.7s (154 × 0.128s). Other `submit` decisions at 59 and 113 frames were partially recognized. The broad audio modulation heuristic is susceptible to fan/outside noise; its "last signal" is not a reliable end-of-human-speech marker. Strong/possible FFT candidate timestamps can expire during a genuine phrase while only acoustic activity continues. English/Portuguese automatic language selection with confidence near 0.2–0.4 additionally explains some STT errors, **not** the fundamental auto-stop bug.

## Safety-first fix / opt-in control

**Default: OFF (manual GUI Mic).** When `SATOU_MIC_AUTO_STOP_EXPERIMENTAL=false`, the GUI Mic button starts and stops the **same existing F9 VoiceEngine recorder**. The Python recorder does not create `MicSilencePolicy`, so neither the 8s discard nor 3s quiet submit/verify decision can interrupt the recording. Click Mic once to start, click again to submit; ESC cancels, keyboard F9 still works. The existing global voice recording maximum (distinct from the experimental 20s GUI auto-policy) remains unchanged; this is **not** unlimited recording.

**Experimental: ON.** `SATOU_MIC_AUTO_STOP_EXPERIMENTAL=true` arms the original C6.7.3 adaptive Mic policy, including noise/FFT/acoustic activity, 3s relative silence, 8s idle, 20s hard GUI cap, and F8 review for uncertain audio. This is only for deliberate experimentation; **speech clipping and noise-induced delays remain known defects**. Do not call it reliable or use it as default.

The safe non-secret bool is exposed under **Settings → Voice → Experimental · Mic auto-stop**, persisted through the existing allowlisted `SafeEnvSettings` to .env, with **restart required**. It is OFF even if the key is absent. The settings UI does not expose API keys or tool permissions. No mode/provider/voice engine changes; user explicitly wants to defer Groq/Qwen switching until Mic stabilized.

Files:
- `satou/settings.py`: default-false `mic_auto_stop_experimental` flag
- `satou/voice/engine.py`: gate `MicSilencePolicy` creation to explicit GUI opt-in
- `apps/satou-desktop/SafeEnvSettings.cs`: bool allowlist/default for setting
- `apps/satou-desktop/SettingsForm.cs`: Voice-page OFF/ON setting
- `tests/test_s15_c6_6_mic_silence.py`: inherited auto test now explicitly opts in
- `tests/test_s15_c6_7_4_manual_safe_mode.py`: new manual/experimental integration cases

## Validation to run on owner Windows

Keep untracked `.env.backup`, benchmarks, scripts, data, audio manifests, personal settings, avatar packs and other files. Do not use `git clean -fd` or `git reset --hard`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-4-mic-manual-safe-experimental

python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_3_acoustic_speech_end.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_2_mic_timeout_audit.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_1_mic_speech_recovery.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_noise_resilient_mic.py" -v
python -m unittest discover -s tests -p "test_s15_c6_6_mic_silence.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Check **default manual** first: Settings → Voice option OFF, restart Python, click Mic once, speak 2s / pause 4s / resume speaking 10s; it must remain recording until second Mic click. Check GUI timer keeps counting, F9/ESC and Capri bubble still work. Try zero speech for 12s: manual recording must remain active until clicked again, not auto-discard. This is intentional when OFF.

For experimental validation, set option ON, save/restart, and repeat noise/quiet/short/long tests. It may still fail; please report only `[MicAudit]` lines and behavior, without sending private audio, .env or secrets.

Verify Voice setting survives restart, Satou mode retains same recorder rules (keyboard F9 manual), and no changes to Chat/All Chat, avatar, model, TTS, privacy or tool consent.

**Rollback:** switch to C6.7.3 branch after verifying local state; remember the experimental flag may remain in .env but the older branch ignores it. Do not overwrite local .env.
