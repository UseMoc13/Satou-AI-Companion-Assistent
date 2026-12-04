# S15-C6.7.2 — Audit: Real speech discarded at 8 seconds despite green tests

**Branch:** `feature/s15-c6-7-2-mic-timeout-evidence-audit`  
**Baseline:** `feature/s15-c6-7-1-mic-speech-recovery`  
**Owner report:** 26 November 2026, uploaded Windows log `Pasted text(20261126-031443).txt`.

## Evidence: the test suite was green but the user still lost speech

The owner's C6.7.1 Windows run reported:
- Python Mic tests **10/10 (C6.7.1) + 8/8 (C6.7) + 10/10 (C6.6) + 9/9 (C6.5) = 37/37** successful;
- .NET build succeeded with **one existing CS0649 SettingsForm.receiveFacts** warning;
- desktop `[AVATAR SMOKE] checks=609 | failures=0`;
- runtime recorded **`Mic timeout: tidak ada indikasi ucapan.` → `Rekaman dibatalkan.`** repeatedly, despite the user's reported speech;
- in the **same runtime**, other captures yielded `Hello?` and `Tidak apa.`, and Capri responded via the existing Whisper → AI → Supertonic path.

Therefore **STT and model response are not proven broken**. The failing layer is the **pre-STT auto-stop/discard gate**. C6.7.1 tests only proved that selected clean/synthetic voice patterns passed their own FFT criteria. They did not test an ongoing real utterance whose spectral classifier remains false at 8s.

## Root-cause audit

`MicSilencePolicy.deadline()` treated elapsed wall time >=8s and the absence of `heard_speech` and `possible_speech` as conclusive proof of **no human speech**. In reality, those are only results of strict and non-calibrated heuristics (FFT band share, flatness, adaptive RMS and modulation). A microphone with noise suppression, automatic gain control, environmental noise or very different vocal spectral shape may fail all criteria even though the full 16-bit PCM buffer is perfectly transcribable by Whisper. The automatic `_stop_recording(discard=True)` then **irreversibly destroys** that buffer without ever calling `_transcribe`.

A second failure mode existed: the PortAudio callback's `except Exception` path fed RMS=0 to the policy. Any unexpected FFT-processing failure would therefore also trigger the same false no-speech deadline.

## C6.7.2 correction

This is a **separation of concerns**, not merely another FFT threshold adjustment.

1. **Existing strong/possible VAD lanes remain unchanged.** Credible speech still triggers the usual auto-stop **3s after last activity**, and the original Whisper/Supertonic paths remain authoritative.
2. **New independent acoustic-activity lane** looks at raw PCM RMS envelope changes **without needing a speech-band match**. A changing audio envelope with at least **three distinct adjacent amplitude changes ≥14%** in a recent 6-frame window is *acoustic evidence, not speech confirmation*. A single impulsive noise (e.g. a door slam) is rejected. Only numerical counters/levels are stored; never raw audio/voice text.
3. After **8s with no strong/possible speech**, if this acoustic evidence is **still active within the last 3s**, **keep recording** rather than interrupt an ongoing question at exactly 8 seconds. When modulation then subsides for 3s, stop using a new **`verify`** result.
4. **`verify` is NOT an AI response trigger**. It hands existing captured PCM into the same Whisper transcription path, with `vad_filter=True`, and **forces human F8 confirmation for any returned text**. With no text, nothing is sent. If voice confirmation is disabled, uncertain fallback **does not run a chat/tool command**. No extra recorder, microphone, API service or model call is added beyond existing local Whisper.
5. **Pure silence and steady ambient fan/hiss/traffic** with no repeated modulation still stop/discard after 8s. The 20s absolute GUI-Mic cap is retained; if acoustic evidence was present but speech remained uncertain, the cap triggers `verify`, not silent destruction.
6. **FFT exceptions no longer fabricate silence.** A cheap PCM16 RMS sampler continues to feed acoustic evidence on the exception path, maintaining the same hard cap and main-thread-only stop.
7. Under the existing profile flag, console prints bounded **`[MicAudit] decision=... frames=... peak_rms_pcm=... modulated_windows=... fft_strong=... fft_possible=...`**. These are aggregate signal statistics only, not transcript, waveform, device identifier or audio file.

### Important limitation / engineering tradeoff

Without an offline neural speech VAD or a physical microphone sample, no amplitude heuristic can reliably distinguish **all** human speech from **all** dynamic noise. Some loud, fluctuating environmental noise may therefore receive a local Whisper verification instead of being discarded immediately. To prevent a hallucinated transcript triggering undesired replies/actions, this new uncertain path requires **F8** before continuing. Very soft or noise-suppressed speech with almost no amplitude modulation can still be missed; the audit counters will identify that case for a subsequent tuning/VAD milestone. The change reduces the current 8-second destructive failure, but **is not a guarantee of perfect speech detection**.

## Code and tests

- `satou/voice/mic_silence_policy.py`: independent envelope lane, 8-second active-speech extension, `verify` decision, 20-second cap, anonymous aggregate counters.
- `satou/voice/engine.py`: new verified path into existing `_stop_recording` / `_transcribe`, forced F8 review, no model/tool execution for unverified audio, raw PCM sampling if FFT fails and `[MicAudit]` summaries.
- `tests/test_s15_c6_7_2_mic_timeout_audit.py` (new): sustained speech-like modulation beyond 8s even with failing FFT, continued listening until quiet, sudden-noise impulse rejection, stationary ambient discard, hard deadline, same-VoiceEngine owner, FFT exception, forced F8 and empty/no-confirmation fail-closed behavior.
- `docs/PROJECT_STATUS.md`, `docs/S15_CAPRI_NIGHTCITY_CHAT_STAGE_PLAN.md` and this audit.

**Not changed:** Mic button/timer, display bubble, C6.2.2 resize, C6.3 history/scroll, C6.4 text pairs, UI theme, voice settings, TTS Supertonic, default Whisper STT, Ollama/Groq, tool approval or private settings.

## Validation performed / not performed

- A **temporary local mirror** of the policy logic (not the GitHub project) passed **13/13** synthetic regression checks: traffic, fan, hiss, weak/clean synthetic voice, continuous FFT-rejected audio beyond 8s, single noise burst, quiet stop and hard cutoff.
- The owner-provided **37 Python tests / 609 desktop smoke checks** were run against **C6.7.1**, *not* C6.7.2.
- The full new Python suite, native Windows .NET build, actual Mic/VAD behavior and graphical controls for **C6.7.2 are NOT YET TESTED on the owner's machine**.

## Windows validation

Safely preserve untracked owner files (`.env.backup`, experimental scripts, audio manifests, benchmarks). **Do not run `git clean` or `git reset --hard`.**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-2-mic-timeout-evidence-audit

python -m unittest discover -s tests -p "test_s15_c6_7_2_mic_timeout_audit.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_1_mic_speech_recovery.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_noise_resilient_mic.py" -v
python -m unittest discover -s tests -p "test_s15_c6_6_mic_silence.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

### Acceptance / observation

1. Start Capri Mic, **speak continuously for 10–12 seconds** (longer than the old 8s timeout), then stop. Mic should **not cut the ongoing question merely because FFT gates failed**. If the spectral classifier remains uncertain, expect `Mic: ada perubahan audio ... Whisper dan konfirmasi F8`; press F8 **only after verifying the transcript**.
2. Repeat with a 2–4 second spoken question, stop speaking, and verify automatic stop + bubble response (or F8 if fallback is used).
3. Switch Mic on with **no speech**, both in a quiet room and with a constant fan/outdoor traffic: expect **8s discard** for stationary noise, and no unsolicited AI action. Changing/noisy audio may instead trigger Whisper verification, but NEVER directly talk to Capri until F8.
4. Verify recording always stops by **20s** even when audio stays active/noisy.
5. Repeat an earlier failing scenario with `profile=True`. If it still discards, share **only the short `[MicAudit]` and adjacent Mic-status lines**, not audio, private chat, API keys, file paths or `.env`. These values will show whether the user microphone is nearly flat under AGC, has a high background level, or the FFT fallback is being exercised.
6. Ensure manual keyboard F9/ESC still work, terminal F7/F8 permission flows remain unchanged, C5.7 bubble / C6.2.2 border / Chat top-lock / All Chat Single/Semua still behave.

**Recovery:** switch back to `feature/s15-c6-7-1-mic-speech-recovery` (or earlier accepted milestone) without force-overwriting local files. Reference [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md) for visual settings backups.

## Follow-up

After the real Windows Mic evidence, consider opt-in offline Silero VAD / microphone calibration settings if arbitrary noise and heavily compressed user voices remain indistinguishable. No provider/model changes are authorized by this audit.
