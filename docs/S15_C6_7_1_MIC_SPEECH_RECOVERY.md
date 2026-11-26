# S15-C6.7.1 — Fix real speech being discarded by GUI Mic after 8 seconds

**Branch:** `feature/s15-c6-7-1-mic-speech-recovery`  
**Parent:** `feature/s15-c6-7-noise-resilient-mic-silence`  
**Owner report:** 26 November 2026, `Pasted text(20261126-030133).txt` and follow-up: Capri Mic stops after 8 seconds and says *tidak ada ucapan* despite the user speaking; manually stopping the SAME microphone produces a real Whisper transcription and Capri answer.

## Reproduction evidence supplied by the owner

- C6.7 Python tests: **8 tests, 1 failure** in `test_hard_limit_even_for_persistent_voice_like_sound`: the test expected `heard_speech=True`, but the FFT gate did not recognize its synthetic spoken signal.
- C6.6 silence tests: **10/10 pass**; C6.5 Mic bridge tests: **9/9 pass**.
- Windows .NET desktop build succeeded with one existing `CS0649` warning unrelated to recording. Desktop smoke: **609 checks, 0 failures**.
- During actual GUI Mic runtime there were multiple pairs of `Mic timeout: tidak ada ucapan.` and `Rekaman dibatalkan.`. When the owner manually stopped a later recording, the same microphone yielded normal input (`[Mic] RMS=0.054, peak=0.341, gain=1.39x`) and Whisper recognized a full Indonesian sentence. The existing STT and answer pipeline therefore work; the auto-stop VAD was throwing away usable PCM **before Whisper could inspect it**.
- The separate runtime's displayed model/provider is **not changed** in this stage.

## Root cause / C6.7 design problem

The C6.7 FFT activity gate had several interacting false-negative risks:

1. It demanded **1.85× background RMS**, at least **60% energy** in a specified band, a flatness cutoff and temporal variation. Ordinary nearby voice with room noise, automatic gain control or high background RMS could be rejected even if Whisper was capable of decoding it.
2. The first measured frame was used to initialize the **noise floor**. Someone speaking immediately after clicking Mic, or a test whose first frame arrives after calibration time, could accidentally seed the background reference with their own loud speech.
3. `deadline(8 seconds)` discarded audio whenever the strict `heard_speech` flag was false. There was no safe path to Whisper for moderate but speech-like evidence.

This diagnosis is based on the source and the owner's log, not a remotely captured audio recording; the physical sound characteristics still require owner validation.

## C6.7.1 fix

- **Two-level speech recognition**, with no additional ASR model or background network call:
  - **Strong evidence** continues to drive automatic submit about **3 seconds after the user stops speaking**.
  - **Possible evidence** requires several temporally changing frames in the voice band and acceptable spectral flatness. It does not falsely claim speech is certain; however, it prevents throwing away potentially usable voice before the already-existing local **Whisper VAD/STT** can evaluate it.
- **Safer calibration:** cap the initial background noise floor to avoid treating the first spoken frame as room noise; learn sudden increases more conservatively during the first 0.48 seconds.
- **Rebalanced strong gate:** lower the excessive 1.85× relative level and strict spectral ratios so ordinary, softer user speech has a reasonable chance to be recognized.
- **Noise rejection:** the possible-voice path requires a stronger combination of voice-band fraction and low spectral flatness (to avoid marking broadband traffic/hiss as speech). Sliding-window modulation still rejects a constant in-band fan tone. A plausible but uncertain signal is never automatically treated as verified speech; Whisper remains the existing next stage.
- **Timeout behavior:** after 8 seconds, **no evidence → discard**; **possible voice → submit to the existing Whisper flow**; **strong voice and then quiet 3s → submit**. Continuous GUI Mic recording retains the C6.7 **20-second maximum**. Any transcript returned by Whisper still passes the existing confirmation and tool-safety rules. Keyboard F9 is unchanged.
- **Minimal diagnostics:** the existing Python console distinguishes genuine auto-stop from an **uncertain-voice Whisper check** and a genuine **no-speech timeout**. No PCM bytes, user transcription, API key, private path or new sensor data are logged.

The existing `VoiceEngine._stop_recording(discard=False)` path remains the only method that hands recorded audio to Whisper. Capri's voice bubble, small recording timer, Chat/All Chat, C5.7 tail/expand and C6.2.2 resize are unchanged.

## Files

- `satou/voice/mic_silence_policy.py` — two-tier speech evidence, calibration fix, deadline rescue and tuned noise rejection.
- `satou/voice/engine.py` — one bounded decision-reason line only; no new recording/STT logic.
- `tests/test_s15_c6_7_1_mic_speech_recovery.py` (new) — strong vs possible voice, synthetic soft user voice over loud traffic, calibrating while speaking, no initial callback, fan/road/hiss noise, owner-loop submit and manual F9 preservation.
- S15 status, stage plan and this recovery document.

## Validation and remaining risks

**In this environment:** a temporary local sanity reproduction of the policy's core math/decision logic passed **8/8 synthetic checks**, including the case corresponding to the owner's failing test, fan/traffic/hiss rejection, and a soft voice/noise case. This was **not** a run of the full GitHub repository or Windows hardware. New repository regression tests have been committed but have **not yet been run on the owner's PC**.

**Known limitations:** This is a heuristic, not speaker verification. TV/outdoor *actual human speech* and some nonstationary noise may still appear speech-like. If the user's mic filters/AGC alter the spectrum unusually, the possible evidence gate can still be too selective; capture only non-sensitive console diagnostics when testing. Keep the 20s hard cap and human confirmation for ambiguous tool commands.

## Windows QA

Do not overwrite untracked owner files (`.env.backup`, audio manifests, benchmarks, scripts, local settings). Review `git status`; **never** run `git clean -fd` or `git reset --hard`. Backups: [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-1-mic-speech-recovery

python -m unittest discover -s tests -p "test_s15_c6_7_1_mic_speech_recovery.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_noise_resilient_mic.py" -v
python -m unittest discover -s tests -p "test_s15_c6_6_mic_silence.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Acceptance cases:

1. Use Capri's hover Mic and **begin speaking immediately**, including an ordinary Indonesian sentence of 2–6 seconds. Then stop talking. No `Mic timeout: tidak ada indikasi ucapan` should appear for a genuinely speech-like recording. Expect stop after ~3 seconds of quiet, or at 8 seconds for lower-confidence audio; either way the audio should reach Whisper, not be immediately discarded.
2. Repeat with a lower voice level and outdoor traffic/fan in the background. Check that the same question gets transcribed and eventually answered through Capri's bubble, and appears as `KAMU / CAPRI` in Chat/All Chat. An uncertain detection should report `Mic: indikasi ucapan lemah; periksa dengan Whisper...` and may still yield an empty transcript if Whisper VAD finds no speech.
3. Do **not** speak during a noisy 8-second capture; it should stop and discard automatically without an unsolicited question.
4. Verify an active recording stops by the 20-second hard limit even when noise fluctuates. Keyboard F9 and ESC remain manual/unchanged, F8/F7 confirmation stays trusted.
5. Recheck C5.7 bubble, C6.2.2 no-striped-resize, C6.3 scroll, C6.4 question/answer pairs, Mic elapsed timer and character-switch safety.
6. If a mismatch recurs, share only the timestamped **Mic status and unit-test output** (no recordings/private logs/keys). Clarify whether speech was started immediately or after the half-second calibration.

**Acceptance status:** C6.7.1 is a committed proposed fix; it is NOT yet owner-verified. Preserve C6.7 as the previous branch for safe comparison.
