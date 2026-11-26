# S15 C6.7.3 — End uncertain speech after silence, not after the 8-second no-speech timer

**Branch:** `feature/s15-c6-7-3-acoustic-speech-end`  
**Based on:** `feature/s15-c6-7-2-mic-timeout-evidence-audit` (includes documentation checkpoint)  
**Status:** implemented, owner Windows QA and real-microphone acceptance pending, 2026-11-26.

## Reason and owner evidence

The owner tested C6.7.2 on Windows. 11/11 focused C6.7.2 tests passed, 8/8 C6.7, 10/10 C6.6, 9/9 C6.5, and 9/10 C6.7.1 tests (one outdated deadline expectation). .NET build succeeded with a pre-existing CS0649 warning, and desktop smoke reported 609 checks and 0 failures. Several real short and long utterances were transcribed by Whisper and answered by Capri; speech commonly produced `[MicAudit] decision=verify ... fft_strong=False fft_possible=False`. A short utterance took approximately 8s and longer speech approximately 18–20s. The current program still used its 8s *no detected speech* timer before ending **already-observed but spectrally uncertain** activity.

These results are **owner evidence for C6.7.2, not acceptance of C6.7.3**.

## Narrow policy correction

For a GUI Mic recording with established **acoustic_evidence**, no `heard_speech` or `possible_speech`, and at least **3 seconds since last_acoustic_at**, `MicSilencePolicy.deadline` now returns `verify` **even before elapsed recording time reaches 8 seconds**. This remains a Whisper-local VAD / mandatory F8 human-review path, never an automatic model request/tool action on uncertain audio.

Unchanged:
- **8s** idle discard when nothing speech-like or modulated was heard.
- **3s** silence then `submit` for existing strong/possible speech.
- **20s** hard GUI Mic capture cap, returning `verify` for spectrally uncertain acoustic evidence.
- One recording stream and VoiceEngine owner event-loop; GUI Mic timer, existing callback processing and FFT/audio thresholds.
- Whisper, F9/F8/F7/ESC controls, Supertonic, Chat/All Chat, Capri bubble, desktop UI/voice settings and tools/privacy.
- Existing local model configuration remains **unchanged**. The owner explicitly defers any Groq/Qwen routing migration until Mic QA is done.

**Limitation:** Acoustic modulation can be caused by dynamic background noise. False-positive audio may be sent to local Whisper, but any uncertain text remains behind mandatory F8 review. Conversely, highly compressed or low-amplitude voices may still have no acoustic evidence, and the 8s discard can still occur. This patch is a targeted speech-end lifecycle correction, **not** a neural voice activity detection implementation or proven real-world accuracy improvement.

## Changes and regression

- `satou/voice/mic_silence_policy.py`: allow early `verify` after 3s quiet for acoustic-only evidence; existing guards and hard cap stay.
- `tests/test_s15_c6_7_3_acoustic_speech_end.py`: 7 offline tests for short/long uncertain speech, idle/noise, existing submit precedence, hard cap and synthetic FFT-rejected short phrase.
- `tests/test_s15_c6_7_1_mic_speech_recovery.py`: update **one** outdated assertion expecting a `submit` at 8.01s even though `last_possible_at=7.95`. New expectation: no stop while speech remains recent; submit after 3s silent.

## Owner Windows validation

Do not discard local untracked files: `.env.backup`, `data/`, audio manifests, benchmarks, personal settings, experimental scripts. No force reset or clean.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-3-acoustic-speech-end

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

Manual hardware QA:
1. Speak a 2s short utterance then stop. If FFT does not recognize speech but rhythmic acoustic evidence exists, expect auto-stop roughly 3s after last activity, **not necessarily** precisely at 5s due to capture/calibration and background noise. Expect `decision=verify` and human F8 review before Capri answers.
2. Speak 10–12s continuously; check it **does not cut at 8s** and stops around 3s after activity ends. If activity never settles, the 20s cap remains.
3. Never speak; steady quiet / fan / hiss should still discard at ~8s without sending chat.
4. Test natural pauses inside a question, manual F9/ESC, transcript F7/F8, bubble placement, Chat move/scroll, and All Chat Single/Semua. Avoid accepting if words are cut or noisy empty recordings cause unsolicited Capri replies.
5. With opt-in profile output, report `[MicAudit]` and nearby status (without secrets, raw audio or private transcript) to identify residual classifier problems.

## Acceptance boundary and rollback

**Not yet executed here:** native Windows Python suite, .NET build, desktop smoke, physical microphone or UI. No test pass claims for C6.7.3 until owner evidence.

If regression occurs, safely switch to `feature/s15-c6-7-2-mic-timeout-evidence-audit` after confirming local tracked/untracked status; preserve custom settings and private files. The source checkpoint on C6.7.2 is unchanged.
