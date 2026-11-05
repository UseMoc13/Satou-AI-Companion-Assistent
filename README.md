# Satou AI Assistant & Companion

**Version 0.1 — local-first foundation / refactor + migration.** Windows 11 / Python 3.11–3.12 recommended. Designed for i7-12700H, RAM 32 GB, RTX 3050 4 GB; actual model speed depends on drivers, quantization, and Ollama memory management.

> This is an **honest foundation**, not a complete desktop agent or animated companion. Functional: text chat via Ollama, explicit safe PC commands, persistent opt-in facts, optional microphone-to-speech roundtrip, optional Gemini, basic tests, legacy memory migration. Not yet implemented: wake word, voice interruption, Live2D, camera, screen understanding, automatic tool calling, semantic memory retrieval, reactive desktop UI.

## 1. Start on Windows PowerShell

Install Python 3.11 or 3.12, Git and Ollama first.

```powershell
cd satou-v2-starter
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen3.5:0.8b
ollama pull qwen3.5:2b
python main.py --doctor
python main.py
```

If `py -3.12` is unavailable, use your installed compatible Python with `py -m venv .venv`. Start Ollama first. Never install giant default `qwen3.5:latest` by accident — specify tags explicitly.

Useful commands: `/help`, `/models`, `/remember Saya suka ...`, `/memories`, `/forget 1`, `/reset`, `/open https://example.com`, `/app notepad`, `/read notes.txt`, `/exit`.

Put files for `/read` inside the `workspace/` folder (created automatically). No arbitrary shell, deletion, overwrite, or app execution. LLM text does **not** automatically execute tools.

## 2. Local model plan

| Role | Default | Optional upgrade | Note |
|---|---|---|---|
| Lightweight | `qwen3.5:0.8b` | `qwen3:1.7b` | Fast, but reduced quality |
| Chat | `qwen3.5:2b` | `qwen3.5:4b` | 4B model may cause CPU offload on 4GB VRAM |
| Vision (future) | `qwen3.5:2b` | `gemma3:4b` | Vision not yet wired |
| Embeddings (future) | `embeddinggemma` | — | Not yet wired into retrieval |

`qwen3.5:2b` supports images but current chat uses text. `SATOU_NUM_CTX=4096` intentionally limits KV cache use. Ollama may use GPU and CPU jointly. Only download extra models when required.

```powershell
# Optional later, not essential to first boot:
ollama pull qwen3.5:4b
ollama pull embeddinggemma
```

Edit `.env` to change models. Model names must match `ollama list`.

## 3. Optional voice demo

```powershell
pip install -r requirements-voice.txt
python main.py
# Type /voice to record 5 seconds, transcribe via CPU Whisper, then speak via Edge TTS
```

Requires a working microphone, speakers, and **internet for Edge-TTS**. Whisper model downloads at first use. Voice demo is fixed 5-second recording; no hotkey, wake word, real-time interruption, or offline Piper fallback yet. Voice is consciously isolated to avoid inheriting duplicate F9 handlers from v1.

## 4. Optional cloud provider (explicit opt-in)

```powershell
pip install -r requirements-cloud.txt
```

Set `SATOU_ENABLE_CLOUD=true` and `GEMINI_API_KEY=...` in `.env` and use `!cloud pesan`. Normal chat stays on Ollama; no automatic cloud routing or private data transfer. Verify `GEMINI_MODEL` against your Gemini account before enabling; its name is configurable. `.env` is ignored by Git.

## 5. Legacy database migration

**Back up** your old zip / `memory.db` first. Do not copy `memory.db`, `conversation_log.db`, `site_history.db`, voice models or keys to GitHub.

```powershell
python -m scripts.migrate_legacy_memory --source "C:\path\to\old\memory.db" --dest "data\satou.db"
```

Copies only *active* facts (`content`, `category`) into new SQLite schema. It does not alter the original and does not import old cloud-generated embeddings (different embedding vector spaces cannot safely be mixed). It also does not import old raw conversations or private histories. A later semantic indexing step will compute fresh local embeddings if enabled.

## 6. Tests and repository

```powershell
python -m unittest discover -s tests -v
git init
git add .
git status
git commit -m "chore: bootstrap Satou 2.0 foundation"
git branch -M main
# Create an empty repository in GitHub, then:
git remote add origin https://github.com/YOUR_USERNAME/satou-ai-companion.git
git push -u origin main
```

**Before `git add`**, inspect `git status` and ensure no secrets, private DBs, personal model files or downloaded dependencies are tracked. `.gitignore` blocks these patterns by default. If you copied secrets into any tracked text file, remove them.

## 7. Architecture and roadmap

```
satou/
  cli.py                  # single command entrypoint
  settings.py             # one configuration source
  core/assistant.py       # local/cloud conversation orchestration
  core/router.py          # opt-in provider selection
  core/persona.py         # Satou identity
  providers/ollama.py     # local REST provider
  providers/gemini.py     # cloud opt-in
  memory/store.py         # SQLite fact & optional interaction log
  tools/pc.py             # explicit allowlisted tools
  voice/basic.py          # optional fixed-duration voice demo
scripts/migrate_legacy_memory.py
```

Next stages: (1) structured action registry and confirmations, (2) streaming voice+F9+ESC interrupt with one state machine, (3) local embedding search and memory governance, (4) screenshot/webcam vision with permissions, (5) GUI/2D avatar, (6) reliable multistep agent.

All screen/camera/mic features must remain opt-in with visible indicators; destructive tools always require user confirmation. Respect copyright and licensing for Live2D assets and voice models.
