# S13-A — Satou & Capri shared-core / voice adoption

Feature-first decision: use qwen3.5:4b-q4_K_M non-thinking as owner-selected
baseline, retain existing inference adapters and defer further model benchmarks.
This branch starts from S12-C2 (1157 discovered tests, two prior skips).
Existing `.env`, SQLite memory, avatar, tool consent and runtime are unchanged.
The two character profiles describe distinct identity/voice/visual metadata; they
do not yet switch the live LLM persona, avatar or memory. A single active character
is the first runtime target. Do not start two LLM processes merely for two personas.

## Implemented now: local voice audition

Satou retains Supertonic (existing configuration, Indonesian). Capri uses its
official synthetic Kokoro-82M English pack (speaker row 53; already blended).
No ONNX model, voices, art or external program is checked in. The standalone
Kokoro child runs CPU using sherpa-onnx; the separate venv avoids changing
Supertonic/Whisper dependencies. This is an audition, not persistent streaming.
Two optional delayed copies have independent pitch, gain and delay; built-in
FFmpeg filters change pitch then restore approximate duration, or use optional
Rubber Band for formant-preserving pitch. Static mixing headroom prevents
clipping from summation. These are original implementations of the concept,
not a port of Capri VoiceFx. No RVC or training, no cloud. The existing
offline RVC audition remains independent.

Install optional runtime:
```powershell
py -3.12 -m venv .venv-kokoro
.\.venv-kokoro\Scripts\python.exe -m pip install -r requirements-kokoro.txt
```
Get the official Capri voice pack from its official release:
https://github.com/lachydotmcg/capri-desktop/releases/download/voice-pack-1/capri-voice-1.zip
Read and accept upstream terms before using it. SHA256 from upstream:
9fae085696d68a580d6b1a953d7b253129bfe506a2c016421b306b7237d3214c
Use Get-FileHash -Algorithm SHA256 on the downloaded archive and compare
before extracting. Extract to a local untracked folder (e.g.
workspace/voice/capri-voice-1); do not commit assets. Set --model-dir to the
folder directly containing model.onnx, voices.bin, tokens.txt and
lexicon-us-en.txt and espeak-ng-data. The pack is English; do not treat it as
Indonesian support. Never use untrusted or unlicensed voice models.

For optional effects, install a trusted local FFmpeg build and verify
ffmpeg -version. Built-in mode uses standard asetrate/aresample/atempo;
rubberband needs FFmpeg compiled with librubberband. Check ffmpeg -filters.
Close Satou before auditioning (audio device contention). Run from root:

```powershell
python -m unittest discover -s tests -p "test_character_voice_s13.py" -v
python -m scripts.audition_characters --character satou
python -m scripts.audition_characters --character capri --model-dir workspace/voice/capri-voice-1 --kokoro-python .venv-kokoro/Scripts/python.exe
python -m scripts.audition_characters --character capri --model-dir workspace/voice/capri-voice-1 --kokoro-python .venv-kokoro/Scripts/python.exe --layers
python -m scripts.audition_characters --character satou --layers
```

Optional --pitch1 3 --pitch2 -3 --delay1 20 --delay2 40 --gain1 .3 --gain2 .25,
--pitch-engine rubberband, --ffmpeg C:/path/to/ffmpeg.exe, --speaker 2,
--speed 1.05 (Kokoro only), --input-wav path.wav. Dry by default.
No final audio is kept in workspace by audition. Ctrl+C cancels the audition;
live ESC/streaming integration is deliberately not enabled in S13-A.
10 tests added (1167 discovery expected, actual run pending).

## Shared-core roadmap (replaces optimization-first sequencing)

A. Dual character registry and dry/styled local audition.
B. Integrate persistent Kokoro CPU worker, common speech effects in every
supported audio path (including live streaming), warmup, ESC and fallback.
Separate per-character voice settings; preserve Indonesian Supertonic option.
C. Unified context + character selection. Python remains authority; active
character ID links visual pack, persona, voice and bounded session context.
Keep shared user preferences but namespace assistant identity and character
 memories. Switch only at a safe turn boundary; stop/cancel old voice, reject
stale events. Shared LLM, no automatic model switch. GUI selector and state sync.
D. Editable personality and emotion events, safe prompt boundaries.
E. PC actions/vision/workflows using existing approval gates.
F. Natural voice wake word, interruption, subtitles, proactive companion.
G. Packaging, license review and only then final optimization.

References: Capri Desktop immutable snapshot dff1a78fc22be9fb12e630d1aad1a3120f0609a8
- https://github.com/lachydotmcg/capri-desktop/blob/dff1a78fc22be9fb12e630d1aad1a3120f0609a8/app/Voice.cs
- https://github.com/lachydotmcg/capri-desktop/blob/dff1a78fc22be9fb12e630d1aad1a3120f0609a8/cross/bridge/voice/lachy-capri-voice-1/README.txt
- https://github.com/lachydotmcg/capri-desktop/blob/dff1a78fc22be9fb12e630d1aad1a3120f0609a8/LICENSE.md

Credit: Capri project, Copyright 2026 Lachy; Capri art and animations by its
artist (private). PolyForm Noncommercial 1.0.0; third-party components retain
their own licenses. Original Satou code only in this branch; upstream assets
are optional local personal-use downloads. No license compatibility claim or
authorization for unauthorized voice cloning or commercial distribution.
