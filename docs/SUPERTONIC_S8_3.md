# Satou S8.3 — Supertonic 3 local backend (experimental)

Status: **opt-in**, separate ONNX Runtime CPU environment. Keep Piper as the normal/default engine. Source branch based on S8.1 draft PR, so **do not merge out of order**.

## Architecture

```
Voice transcript -> assistant.reply() -> speech_text()
  -> SATOU_TTS_BACKEND selector
  -> supertonic_languages.segment_languages(): id/en/na
  -> supertonic_backend._Worker (persistent subprocess; CPU only)
  -> supertonic_worker.py in the Supertonic Python interpreter
  -> ONNX model + female preset F1-F5
  -> temporary mono PCM16 WAV files -> _assemble_wav() -> pygame playback
  -> future RVC adapter (NOT implemented)
```

The worker is a single, persistent child process. It loads the ONNX model and voice style once for a session and receives JSON commands over stdin. It has no network access and never receives system-control commands. On cancellation/timeout, Satou stops the worker (requiring a fresh load next turn). No WAV or transcript is persisted to Satou memory. The subprocess runs only the local Python specified below; protect this path as executable code and use the official audited Supertonic source.

**Current limitations:** For this opt-in version, the LLM generates its full reply before Supertonic begins synthesis (Piper's live token streaming remains Piper-only). TTS language routing is deterministic and conservative, not a multilingual phoneme-level parser. Audio segments are synthesized sequentially, stitched with a short silence, and played as one WAV. On 4 GB VRAM Supertonic runs CPU to leave GPU capacity for Ollama/RVC. RVC is not connected yet. Do not treat raw TTS generation times as time-to-first-audio.

## Windows setup

Paths shown are examples. Adapt your actual Windows user/folder and use the full paths.

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git fetch origin
git switch feature/s8-3-supertonic-local-backend
# Keep your existing voice environment, do NOT install Supertonic dependencies into it.
```

Supertonic is assumed to be already downloaded and audited at `C:\Users\<user>\Downloads\TTS\Supertonic-Source`. Its own venv `.venv-supertonic` must have `onnxruntime`, `numpy`, `soundfile`, etc. The `assets/onnx` and `assets/voice_styles` folders may stay external, **or be copied into Satou's ignored `models/supertonic3` directory**. Do NOT copy the external Supertonic venv into Satou's `.venv` or commit model files. Keep `SATOU_SUPERTONIC_SOURCE` and `SATOU_SUPERTONIC_PYTHON` pointing to the separate Supertonic-Source runtime.

In Satou's **local untracked** `.env`:

```ini
SATOU_TTS_BACKEND=supertonic
SATOU_SUPERTONIC_PYTHON=C:\Users\<user>\Downloads\TTS\Supertonic-Source\.venv-supertonic\Scripts\python.exe
SATOU_SUPERTONIC_SOURCE=C:\Users\<user>\Downloads\TTS\Supertonic-Source
SATOU_SUPERTONIC_ASSETS=C:\Users\<user>\Downloads\TTS\Supertonic-Source\assets
SATOU_SUPERTONIC_VOICE=F1
SATOU_SUPERTONIC_LANGUAGE=auto
SATOU_SUPERTONIC_STEPS=8
SATOU_SUPERTONIC_SPEED=1.05
SATOU_SUPERTONIC_TIMEOUT=90
```

To keep the model assets next to Satou locally, from the Satou repository root run:

```powershell
$src = "$HOME\Downloads\TTS\Supertonic-Source\assets"
$dest = Join-Path (Get-Location) "models\supertonic3"
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Copy-Item -Path "$src\*" -Destination $dest -Recurse -Force
Test-Path "$dest\onnx\vector_estimator.onnx"
Test-Path "$dest\voice_styles\F1.json"
git status --short --ignored models/supertonic3
```

Then set `SATOU_SUPERTONIC_ASSETS` to the full path of `models\supertonic3`. The existing `.gitignore` ignores `models/`. ONNX and preset JSON should stay on disk but not in commits. Do not move/delete original assets before confirming successful inference. No package reinstallation is necessary.

Never place model weights or private files in Git. To restore the original TTS, set `SATOU_TTS_BACKEND=piper` or `auto`, then restart Satou. If it fails, there is **no silent fallback** to the wrong backend; opt out explicitly. A blank required path, missing ONNX file, or invalid voice causes a clear error.

## Validate without opening microphone / Ollama

```powershell
python -m unittest tests.test_supertonic_languages_s8_3 tests.test_supertonic_backend_s8_3 -v
python -m unittest discover -s tests -v
```

Then run Satou voice as usual, with `SATOU_TTS_BACKEND=supertonic`. Smoke test:
- Indonesian: "Halo, aku Satou. Ada yang bisa kubantu hari ini?"
- English: "Hello! I'm Satou, your personal AI companion."
- Mixed: "Hari ini kita lanjut coding Python, then we can play Hollow Knight."
- Press ESC during synthesis and playback; start another conversation afterward
- Run consecutive turns to check repeated syntheses, listen for transitions, monitor CPU and memory

**Rollback:** switch back to `SATOU_TTS_BACKEND=piper` and restart Satou. The tests and model files are independent of Piper. The worker is not part of PC tool approval or permission handling.

### RVC next phase

Add a separate `VoiceConversionBackend` with a *single explicit output WAV path*, input sample rate check, bounded queue, cancellation support, and no code execution from TTS text. Measure end-to-end latency, and prefer processing a single stitched WAV initially. Do not add RVC until the Supertonic baseline has passed functional tests.

### License

Respect the Supertonic model's terms and any third-party voice/RVC model conditions. Only use speaker/voice models you have rights to use. Avoid shipping the downloaded ONNX weights inside the GitHub repository by default.

## S8.3-C — preloading, progressive playback, and latency profile (experimental)

- With `SATOU_VOICE_WARMUP=true` and `SATOU_TTS_BACKEND=supertonic`, the external ONNX worker is loaded before the microphone loop starts. An external worker is closed on normal voice shutdown.
- `SATOU_SUPERTONIC_PROGRESSIVE=false` is the **default** and retains the original single assembled WAV with 90ms joins.
- `SATOU_SUPERTONIC_PROGRESSIVE=true` plays each language segment once available. The first segment may start before later segments are synthesized, but gaps can occur because playback and next synthesis are sequential.
- The console prints `Supertonic preload`, per-segment `synth`, and `time-to-first-playback`. These numbers exclude prior LLM inference; overall text-to-playback measures must be collected separately.
- This is **not yet** Ollama token streaming and **not yet** pipelined synthesis/playback. Keep the option off if voice joins sound worse.

### Windows validation

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_latency_s8_3c -v
python -m unittest discover -s tests -v
```

Switch `.env` explicitly to `SATOU_SUPERTONIC_PROGRESSIVE=true` and launch voice mode using your usual command. Test two full voice conversations and listen for gaps in mixed-language speech. Compare this against `false` while leaving other settings unchanged. In voice mode, the first `Supertonic preload` is expected before `F9`; the first response should not reload the worker. Model inference latency and full playback time remain separate metrics.

**Do not merge PR #72** until Windows integration confirms startup preload, cancellation, and progressive response stability.
