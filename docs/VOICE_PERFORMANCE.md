# Satou Voice & Performance Troubleshooting (Windows)

## Update branch

```powershell
git switch develop
git pull origin develop
.\.venv\Scripts\Activate.ps1
pip install -r requirements-voice.txt
python -m unittest discover -s tests -v
```

New tests are offline; microphone, GPU, Windows SAPI, and Piper still need testing on the actual laptop.

## TTS: why Edge-TTS was silent

HTTP 403 from `speech.platform.bing.com` is an **online Edge-TTS endpoint/authentication problem**, not a missing Ollama model. Edge-TTS is not an offline model.

Satou now defaults to `SATOU_TTS_BACKEND=auto`:
1. **Piper** when `SATOU_PIPER_MODEL` points to an existing `.onnx` plus matching `.onnx.json`.
2. **Windows SAPI** built-in speech synthesizer when Piper is not configured.
3. Edge is available by setting `SATOU_TTS_BACKEND=edge`; it requires internet and can still fail.

Windows SAPI may sound robotic and may not have an Indonesian voice installed. It is a functional fallback, not the planned custom Satou voice.

### Optional Piper (recommended for offline Indonesian output)

```powershell
pip install piper-tts
```

Download the paired `id_ID-news_tts-medium.onnx` and `id_ID-news_tts-medium.onnx.json` from:
https://huggingface.co/rhasspy/piper-voices/tree/main/id/id_ID/news_tts/medium

Place both in a folder outside Git, for example `models/piper/`. Add these values to `.env`:

```dotenv
SATOU_TTS_BACKEND=auto
SATOU_PIPER_MODEL=C:/Users/William/Desktop/Satou-AI-Companion-Assistent/models/piper/id_ID-news_tts-medium.onnx
```

Use your actual path. **Do not put model files in GitHub**. This local Piper voice is not yet a custom voice-cloning model.

## STT: inaccurate recognition

Defaults use Faster-Whisper `base` on CPU (`int8`), beam size 3, and an Indonesian vocabulary prompt. For better recognition, try `SATOU_STT_MODEL=small` in `.env`, at the cost of extra CPU load and latency. Restart Satou after editing `.env`.

Recording begins/stops on F9; speak after recording starts and do not hit F9 immediately. Use a stable microphone input and quieter surroundings. Avoid aggressive word-substitution rules that could alter genuine speech.

## Latest hardware test (5 Nov 2026)

Observed: STT first turn 5.53s, Qwen3.5 load 17.35s,
prompt 0.39s, generation 0.44s (18 tokens), Windows speech plus
playback 9.71s. Model generation is **not** the slow part; the
cold-load dominates. The audio duration also contributes to the
last measurement.

The new optional warmup defaults to enabled:

```dotenv
SATOU_VOICE_WARMUP=true
SATOU_OLLAMA_KEEP_ALIVE=30m
```

Warmup moves the model-load wait to application startup, **not**
eliminates loading time or reduces inference compute requirements.
First startup may therefore pause 15-25 seconds or longer. Ollama
keeps the model loaded for up to 30 minutes after a request, consuming
VRAM/RAM in the meantime. If you run games or other GPU-heavy apps,
set `SATOU_OLLAMA_KEEP_ALIVE=5m`, disable warmup, or run `ollama stop qwen3.5:2b`
after exiting Satou.

To inspect GPU usage **while model is loaded**, run `ollama ps` in
another PowerShell window after warmup, not before starting Satou.
The earlier 63 MiB GPU reading was an idle measurement.

## Latency / hardware inspection

```powershell
python -m scripts.diagnose_performance
ollama ps
nvidia-smi
python main.py --voice
```

After one utterance, `SATOU_PROFILE=true` outputs:
- STT transcription time (includes first model load)
- Ollama load, prompt evaluation and response-generation time
- Response token count
- TTS synthesis plus playback duration

Interpretation:
- High `load` only on the first request: model warm-up; Ollama keeps the chat model loaded for 5 minutes.
- High `prompt`: large history/system prompt; consider a smaller context.
- High `generate`: long answers or CPU offload; shorten responses and inspect `ollama ps`.
- `ollama ps` PROCESSOR says 100% GPU / CPU+GPU / CPU. Prefer the 2B model on GPU over forcing Whisper onto the same 4 GB VRAM.
- For quick voice replies, `SATOU_MAX_TOKENS=128` limits answer length, and `SATOU_NUM_CTX=4096` preserves moderate history. Increase max tokens when detailed coding help is needed.

Recommended allocation for i7-12700H / 32 GB RAM / RTX 3050 4 GB:

| Component | Preferred placement |
|---|---|
| Qwen3.5 2B (Ollama) | GPU first, allow CPU offload if necessary |
| Faster-Whisper base or small (CTranslate2) | CPU int8 |
| Piper or Windows SAPI | CPU |
| SQLite facts / conversation history | RAM + SSD |
| Vision models (future) | On demand; avoid simultaneous large GPU models |

Do not assume that all VRAM is free; Windows graphics, browsers and games also use it.

## Other notices

`RequestsDependencyWarning` signals inconsistent `requests` and `urllib3`/`charset-normalizer` package versions in the Python environment. It is not the root cause of Edge-TTS HTTP 403. Run `python -m pip check` to identify dependency conflicts before modifying packages.

If the voice is still silent, test default Windows output device, volume, and system voice installation. For Piper, ensure both model files exist and `python -m piper --help` runs inside the activated environment.

ESC cancels recorded audio or ongoing playback. It does not yet forcibly cancel an Ollama inference that was already sent to the server.


## Model preload regression: 8192 vs 4096 context

The November 5 test showed a 17.38s warmup, followed by another
17.26s load on the first chat. `ollama ps` showed context 8192
during warmup and 4096 during chat. The preloader previously omitted
`num_ctx`, allowing Ollama to choose a different context size.

This is now corrected: both `/api/generate` preload and
`/api/chat` use the same configured `SATOU_NUM_CTX`.
The first conversation should no longer trigger a full 17-second load
**if** Ollama keeps the model resident and no competing request evicts
or reconfigures it.

Note that an empty-prompt preload response can omit
`load_duration`. A displayed `load_duration=0.00s` for that specific
call does not imply there was no loading: use the separately measured
wall-clock `Ollama preload` value.

Test with two voice interactions and compare `[Profile] Ollama ... load=`
and `ollama ps` after warmup. If the reload remains,
check Ollama logs for model unload/reload, other Ollama clients,
memory pressure and `num_ctx` settings. Do not force full GPU
offload until the reason is understood.
