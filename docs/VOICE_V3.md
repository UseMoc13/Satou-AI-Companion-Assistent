# Satou Voice Engine v3 — Chunked Piper Speech & ESC

This release pipelines **Piper TTS**, not the Ollama output stream.
Satou still waits for the complete LLM answer. It then splits that text
into short, speech-friendly phrases. One background thread synthesizes
the next WAV file while the previous WAV is playing.

## 1. Windows update

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
```

The basic Piper standalone test still works:

```powershell
python -m scripts.test_piper --play
```

That standalone script synthesizes **one whole WAV**, intentionally,
so you can compare the original synthesis path with v3.

## 2. Enable chunking in .env

```dotenv
SATOU_TTS_BACKEND=piper
SATOU_TTS_CHUNKED=true
SATOU_TTS_CHUNK_CHARS=145
SATOU_PIPER_SPEED=1.0
SATOU_PROFILE=true
```

Keep your existing `SATOU_PIPER_MODEL` path. Chunking applies only
to Piper. Edge and Windows Speech keep their established behavior.

`SATOU_TTS_CHUNK_CHARS` is the preferred maximum number of text
characters per phrase, split at punctuation or spaces. A single
unbreakable word may exceed it. The code combines very short adjacent
phrases when possible to avoid unnatural breaks.

Use 110–145 for faster first audio; increase to 160–200 if you hear
too many pauses between phrases. Smaller chunks do not always mean
lower total runtime.

To return to the previous stable full-response playback mode:

```dotenv
SATOU_TTS_CHUNKED=false
```

## 3. Test real conversation

```powershell
python main.py --voice
```

Press F9, speak a question, press F9 to submit. A longer spoken answer
is more useful for testing than a single-word greeting. Try ESC during
playback; current audio should stop and later chunks must not be played.

Expected diagnostic format (numbers depend on your device):

```text
[Profile] STT: ...s
[Profile] Ollama qwen3.5:2b: load=...s, ...
[Profile] AI end-to-end: ...s
[Profile] Piper model load: 0.00s
[Profile] Piper time-to-first-audio: ...s
[Profile] Piper chunk 1/3: synth=...s, playback=...s
[Profile] Piper chunk 2/3: synth=...s, playback=...s
[Profile] Piper chunks played: 3/3
[Profile] Piper synth cumulative: ...s
[Profile] Piper playback cumulative: ...s
```

Time-to-first-audio measures time from the start of the TTS pipeline
until the first WAV is ready to be played, **after** the full LLM answer
was generated. Cumulative synthesis and playback may overlap, so
adding them does not represent end-to-end latency.

## 4. Resource placement and interruption

- Piper ONNX voice remains **cached in CPU/RAM** between turns.
- Qwen3.5 2B remains primary GPU consumer (RTX 3050 Laptop 4 GB).
- Whisper base int8 remains on CPU, which already achieved ~0.73s STT
  on one measured short recording.
- WAV chunks are temporary files, removed after each response; a
  bounded queue limits how many are waiting to play.
- ESC stops audio playback promptly and discards queued audio.
  The currently running ONNX synthesis call is not forcibly
  interruptible. The voice worker waits for it to finish before final
  temporary-file cleanup and accepting the next recording.
- If an audio device error occurs, the producer is cancelled and the
  original playback error can be reported.

## 5. Known limitations / next milestone

This is **pipelined sentence TTS**, not zero-gap PCM audio streaming:
pygame reinitializes between WAV chunks, so brief pauses may remain.
It is also not **LLM token streaming**: the first sound still waits for
the whole response from Ollama. True streaming from Ollama with a
sentence buffer, incremental output, and cancellation of in-flight
requests should be addressed in a later release once v3 playback is
confirmed stable on Windows.
