# S8.1 — Local Piper Custom Voice Profiles & Audition

**Goal:** swap Satou's speaking voice while retaining the existing offline,
CPU-only Piper streaming and interruption behavior. This stage does NOT
clone a person's voice, train a model, change Whisper or add a cloud TTS API.

## Configure

Use a Piper ONNX voice model you own or are licensed/permitted to use.
Place the matching JSON alongside it as `<voice>.onnx.json`. Do not commit
voice binaries, recordings, personal voice samples or private .env.

In local `.env`, for example:

```dotenv
SATOU_TTS_BACKEND=piper
SATOU_PIPER_MODEL=C:/path/to/old-voice.onnx
SATOU_VOICE_PROFILE=default
SATOU_PIPER_CUSTOM_MODEL=C:/path/to/licensed-custom-voice.onnx
```

Change `SATOU_VOICE_PROFILE=custom` to select the second model. If it
is unset, default behavior remains unchanged. A missing custom file is
an error; Satou will not silently substitute another person's voice.

## Audition (no Ollama, STT, microphone, or cloud calls)

```powershell
python -m satou.voice.voice_audition --profile default
python -m satou.voice.voice_audition --profile custom
python -m satou.voice.voice_audition --profile custom --text "Halo, aku Satou."
```

These synthesize a short local speech sample using the **existing** Piper
backend and play it through the standard audio device; they're not a
voice-training workflow. Compare pronunciation (especially Indonesian),
intonation, speed, and time-to-first-audio. Output is not saved in the
workspace. Use one short, identical sentence for fair A/B comparisons.

The existing Piper engine caches the current model and reloads it on
voice-model change. Do not try changing `.env` while Satou is running:
restart voice mode after changing profiles.

## Test

```powershell
git fetch origin
git switch feature/s8-1-custom-voice-profiles-audition
git pull origin feature/s8-1-custom-voice-profiles-audition
python -m pip check
python -m unittest tests.test_custom_voice_profiles_s8_1 -v
python -m unittest tests.test_piper tests.test_tts tests.test_live_stream -v
python -m unittest discover -s tests -v
python main.py --voice
```

Check normal chat, ESC cancellation, Piper warmup, streaming output, and
two spoken samples with each configured model. If the second ONNX model
is not available, test the failure path only (missing model must be
rejected) and continue using `default`.

## Next S8 steps

1. Evaluate voice models using a consistent Indonesian test script,
   listening for clarity, naturalness, and response latency.
2. Establish usage rights and model provenance; never imitate a private
   individual's voice without their permission.
3. Choose a single primary character voice before adding expression/
   prosody; do not add GPU-heavy RVC to the live loop until benchmarked.
4. Share speech state (talking, idle, interrupted) with S9A 2D avatar
   and S9B chibi desktop pet after the voice layer is stable.

S7 tool execution consent rules and S7.2 flags are unchanged.
