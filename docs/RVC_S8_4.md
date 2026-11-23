# Satou S8.4-A — Offline RVC audition

## Baseline

The latest Windows result passed 710/710 tests. The user reported no distracting pauses in either S8.3-J listening comparison. Do not make aggressive edge-silence trimming the default.

Recommended Supertonic .env baseline:

    SATOU_TTS_BACKEND=supertonic
    SATOU_LLM_STREAMING=true
    SATOU_SUPERTONIC_LIVE_STREAM=true
    SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=true
    SATOU_SUPERTONIC_MIN_CHUNK_CHARS=35
    SATOU_SUPERTONIC_SPEAK_CODE_SYMBOLS=true
    SATOU_SUPERTONIC_VOLUME_GAIN=1.5
    SATOU_SUPERTONIC_SPEED=1.15
    SATOU_SUPERTONIC_STEPS=8
    SATOU_SUPERTONIC_LEAD_PAD_MS=20
    SATOU_SUPERTONIC_TAIL_PAD_MS=40
    SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=0

## Architecture and safeguards

Long-term pipeline: Supertonic 3 -> optional RVC converter -> playback.

S8.4-A does NOT enable RVC in live voice mode. It provides an explicit offline adapter in satou/voice/rvc_offline.py and a standalone audition command, so the 4GB RTX 3050 and the Ollama model are not forced to compete for VRAM during voice streaming.

The adapter calls the official RVC-Project offline CLI with fixed arguments, no shell, no automatic model downloads, bounded timeout, and cancellation. It refuses to overwrite original WAV audio. It requires a separate trusted RVC environment and locally provided model. PyTorch model checkpoints (.pth) are not safe to load from untrusted parties: use a model you own or have permission to use, from a source you trust. Do not commit models, datasets, WAVs or virtual environments.

Official CLI guide:
https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/main/docs/en/cli.md

## First tests

Stop voice mode and run:

    cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
    git pull --ff-only
    python -m unittest tests.test_rvc_offline_s8_4a -v
    python -m unittest discover -s tests -v

Expected total: 720 (710 previously + 10 new tests), if unchanged.

## Optional offline audition after installing an RVC runtime

Install RVC in a separate environment, not Satou's main .venv. Place the RVC checkout, its isolated Python environment, and a trusted inference-ready .pth model inside Git-ignored models/ locations. These are example paths, not guaranteed installed files.

    python -m scripts.rvc_offline_audition --rvc-python "models/rvc-runtime/.venv/Scripts/python.exe" --rvc-source "models/rvc-runtime" --rvc-model "models/rvc-voices/myvoice.pth" --output-dir "workspace/rvc-audition-01" --f0-method pm --index-rate 0

The command synthesizes a fixed Indonesian Satou voice test sentence then converts it through RVC, saving two WAVs under the chosen output directory:

    satou-original.wav
    satou-rvc.wav

Listen locally and compare articulation, voice quality, latency, and conversion duration. Run with a NEW output directory for each audition. PM is an initial relatively CPU-friendly F0 choice; zero index-rate avoids requiring a retrieval index. This is NOT a warmed persistent RVC worker or an indicator of live latency.

If you have not installed RVC, stop after the unit tests. Supertonic voice mode remains unchanged. Only design S8.4-B persistent conversion after evaluating voice quality, GPU contention, and end-to-end latency.

## Rollback

RVC is completely opt-in and not linked to streaming or microphone processing in this stage. No .env changes are required. Existing Piper, Supertonic, memory and tool confirmation behavior are retained.

## S8.4-B — Read-only RVC installation compatibility check

Windows verification of S8.4-A: **720/720 tests passed**, including 10 standalone offline RVC adapter tests. The external RVC runtime and an actual speaker checkpoint have NOT been tested yet.

Official upstream `infer/cli.py` supports Satou's planned flags (`--model`, `--input`, `--output`, `--pitch`, `--f0-method`, `--index-rate`). Satou's `scripts.rvc_preflight` performs a bounded `--help` invocation against an explicitly chosen local Python interpreter and checkout. It checks expected flags but never opens a speaker model, loads torch itself, downloads anything or modifies the Satou settings.

First, update and run five new isolated tests:

```powershell
git pull --ff-only
python -m unittest tests.test_rvc_preflight_s8_4b -v
python -m unittest discover -s tests -v
```

Expected: **725/725 tests** if only these five are newly added.

Only **after installing** a trusted, official RVC checkout and isolated runtime, use the actual local paths:

```powershell
python -m scripts.rvc_preflight --rvc-python "models/rvc-runtime/.venv/Scripts/python.exe" --rvc-source "models/rvc-runtime"
```

This is a local compatibility check only, not an inference benchmark. `--help` does not demonstrate that dependencies, the model architecture, pitch extraction or output quality work. For verification of the speaker model and resulting WAV, use `scripts.rvc_offline_audition` with a checkpoint that you have rights to use. The RVC backend remains fully optional and is NOT connected to live voice mode.

Source verification: https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/main/infer/cli.py and https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/main/docs/en/cli.md

## S8.4-C — Quality comparison after successful Zeta offline inference

Observed user benchmark: Supertonic 7.81s; cold RVC conversion 17.78s using PM, index-rate=0. These are offline sequential timings, **not** warmed live chunk latency. User judged Zeta output unlike web demo. The CLI printed speaker embedding range 0-108; this is an embedding capacity, not proof of 109 independently trained voices.

For apples-to-apples testing, reuse the exact same baseline WAV with `--input-wav`. The adapter now accepts explicit `--rvc-index` and `--speaker-id`, validates supplied local paths, and passes them to upstream CLI. If `--index-rate` is positive, `--rvc-index` is required. No auto-discovery of untrusted index files.

```powershell
python -m scripts.rvc_offline_audition --rvc-python "models/rvc-runtime/.venv/Scripts/python.exe" --rvc-source "models/rvc-runtime" --rvc-model "models/rvc-voices/zetaTest.pth" --input-wav "models/rvc-benchmark-zeta-04/satou-original.wav" --output-dir "models/rvc-zeta-rmvpe-noindex" --f0-method rmvpe --index-rate 0 --speaker-id 0

python -m scripts.rvc_offline_audition --rvc-python "models/rvc-runtime/.venv/Scripts/python.exe" --rvc-source "models/rvc-runtime" --rvc-model "models/rvc-voices/zetaTest.pth" --input-wav "models/rvc-benchmark-zeta-04/satou-original.wav" --output-dir "models/rvc-zeta-rmvpe-index" --f0-method rmvpe --rvc-index "models/rvc-voices/added_IVF462_Flat_nprobe_1_zetaTest_v2.index" --index-rate 0.5 --speaker-id 0
```

Do not evaluate speaker resemblance from a single short utterance alone. Compare clarity, F0, pitch, formants, noise and latency, respecting voice/model usage rights. Keep RVC disabled in live Satou until warmed worker and GPU-memory benchmarks demonstrate viability.

## Decision — RVC deferred after S8.4-C (2026-11-11)

User chose to **pause RVC work until the core Satou companion goals are complete**. Latest Windows checks: 14/14 RVC unit tests passed, CUDA active. Successful cold offline conversions: PM/no index 17.78s, RMVPE/no index 29.34s, RMVPE/index 0.5 16.62s, RMVPE/index 0.5/pitch +3 15.09s. The user judged the converted voice robotic and unlike the downloaded demo. These durations include model startup and cannot be equated to streaming latency. No live RVC integration or change to default Supertonic voice was made.

Preserve standalone RVC adapter and documentation for future revisit, but do not add RVC runtime requirements or enable RVC by default. The proposed next major milestone is **screen awareness and vision**, initially explicit, user-triggered, local, read-only screenshot capture with permission boundaries and tests before any model-driven computer control. Re-evaluate this plan against available repository components and regression tests at implementation time.
