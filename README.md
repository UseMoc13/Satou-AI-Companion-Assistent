# Satou AI Assistant & Companion

**Version 0.2 — local-first foundation / refactor + migration.** Windows 11 / Python 3.11–3.12 recommended; RTX 3050 4 GB, RAM 32 GB. Currently in development, not a complete autonomous agent or animated companion.

## Start (Windows PowerShell)

Install Python 3.11/3.12, Git and Ollama, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen3.5:0.8b
ollama pull qwen3.5:2b
python main.py --doctor
python main.py
```

Text commands: `/help`, `/models`, `/remember TEKS`, `/memories`, `/forget ID`, `/reset`, `/open https://...`, `/app notepad`, `/read notes.txt`, `/voice` (old five-second demo), `/exit`. Normal chat remains local, with `!fast` and `!local` overrides. `!cloud` requires explicit opt-in.

## Piper TTS (offline Indonesian voice)

Piper now runs through the maintained **Python API**: an ONNX voice model is
loaded only once (CPU), reused between responses, and reports separate
**synthesis** and **playback** timings. Windows SAPI remains the default
fallback when the model isn't configured; Edge-TTS is optional.

Install using `pip install -r requirements-piper.txt`, download both
`id_ID-news_tts-medium.onnx` and `.onnx.json`, then configure
`SATOU_PIPER_MODEL` in `.env`. Verify standalone with
`python -m scripts.test_piper --play` before using voice chat.

**[Detailed Piper setup for Windows](docs/PIPER_SETUP.md)**

## Voice Engine v2 — branch develop

Voice start warms Ollama Qwen3.5 2B and the STT model before enabling
F9, shifting first-turn loading delay to startup. Ollama stays resident
for 30 minutes by default, which uses GPU/RAM even when idle.
Configure `SATOU_VOICE_WARMUP=false` and
`SATOU_OLLAMA_KEEP_ALIVE=5m` to reduce idle resource usage.

```powershell
pip install -r requirements-voice.txt
python main.py --voice
```

- **F9**: begin recording; press **F9** again to transcribe, ask Ollama, and hear Edge-TTS.
- **ESC**: discard an active recording, stop audio playback, or discard a pending answer.
- **Ctrl+C**: close Satou voice mode.
- Each recording is capped at 60 seconds. STT is Faster-Whisper on CPU by default; Windows SAPI works offline by default; Edge-TTS requires internet when explicitly selected. Models are loaded lazily on first request.
- For Piper setup, microphone accuracy, GPU/CPU measurement and Edge 403 troubleshooting see [Voice & Performance guide](docs/VOICE_PERFORMANCE.md).\n- This is a **single hotkey listener/state machine**, replacing duplicate F9 event handlers from the old project. The old `/voice` demo remains available for comparison.
- **Known limitations:** ESC cannot forcibly terminate an in-flight Ollama inference or Edge-TTS synthesis. It suppresses stale speech after cancellation, and stops playback when active. User may wait for the pending worker to finish before restarting. There is no keyword wake word, continuous voice interruption during TTS, TTS streaming or Piper offline fallback yet.
- This voice mode does not execute arbitrary computer tools. Spoken slash commands are treated as conversation, not commands.
- All audio stays local for STT. Voice output text is sent to Edge-TTS cloud when using voice mode.

## Local model plan

| Role | Default | Optional upgrade |
|---|---|---|
| Lightweight | `qwen3.5:0.8b` | `qwen3:1.7b` |
| Chat | `qwen3.5:2b` | `qwen3.5:4b` |
| Vision (future) | `qwen3.5:2b` | `gemma3:4b` |
| Embedding (future) | `embeddinggemma` | — |

`SATOU_NUM_CTX=4096` reduces memory pressure. Download extra models only if needed. Configure Ollama models in `.env`.

## Cloud provider (optional)

```powershell
pip install -r requirements-cloud.txt
```

Set `SATOU_ENABLE_CLOUD=true` and `GEMINI_API_KEY` inside `.env`. `!cloud` explicitly selects cloud, with no automatic forwarding of private data.

## Legacy memory migration

Back up old `memory.db` first; do not commit databases or API keys.

```powershell
python -m scripts.migrate_legacy_memory --source "C:\path\to\old\memory.db" --dest "data\satou.db"
```

Migration imports active memory facts, not raw conversations or embeddings; those will need fresh local indexing.

## Quality & safety

```powershell
python -m unittest discover -s tests -v
```

No automatic LLM tool execution, arbitrary shell, file deletion, or overwrite. Readable workspace is restricted. Screenshot, webcam, wake word, Live2D, autonomous multi-step tasks and semantic retrieval are planned. Mic/camera/screen should always have visible controls, with confirmation on risky actions.

## Structure

```text
main.py
satou/
  cli.py                 # CLI: --doctor, --voice, text commands
  settings.py            # .env configuration
  core/assistant.py      # chat/memory
  core/router.py         # local/fast/cloud overrides
  providers/ollama.py
  providers/gemini.py
  memory/store.py
  tools/pc.py            # safe explicit PC commands
  voice/basic.py         # five-second voice demo
  voice/engine.py        # F9/ESC engine with a single listener
scripts/migrate_legacy_memory.py
tests/
```

Next: improve cancellation of in-flight requests, warm streaming TTS, local embedding memory, then screen/camera vision and an opt-in 2D companion.
