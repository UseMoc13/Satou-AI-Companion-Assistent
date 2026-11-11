# Satou S9.2 — Explicit local vision benchmark (experimental)

S9.1 Windows result: **738/738 unit tests OK (1 skipped)**. User confirmed primary-screen PNG creation and denial without capture. S9.2 is a **separate one-shot evaluation utility**, not voice/chat/screen monitoring integration.

## Vision model candidate

First candidate: `gemma3:4b` in Ollama, a documented vision-capable variant. This is a *benchmark candidate*, not a promise of good UI-text accuracy or acceptable GPU latency with RTX 3050 4 GB. Official model: https://ollama.com/library/gemma3. Never assume local availability or fit without checking `ollama ps`, RAM and actual latency.

## Setup

In Satou project root, ensure S9.1 is enabled in private `.env`: `SATOU_SCREEN_CAPTURE_ENABLED=true`.

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m unittest tests.test_vision_offline_s9_2 -v
python -m unittest discover -s tests -v

# Separate model download; only run if you want the additional local model.
ollama pull gemma3:4b
ollama list
```

Use a screenshot that **you have already captured** with `/screen capture` and explicitly choose its exact PNG filename. Close or mask private windows, notifications and passwords first. Example (replace filename with your actual locally saved PNG):

```powershell
python -m scripts.vision_offline_benchmark_s9_2 --image "workspace/screenshots/YOUR_FILE.png" --model gemma3:4b
```

The script asks for exact uppercase `YA` **once per invocation** before sending the selected PNG to **local Ollama HTTP API**. Anything else cancels without a model call. It sends no screenshot automatically to the cloud, Gemini, web search, Satou history or memory. It does transmit the image data to the local Ollama server at `127.0.0.1:11434`; ensure no proxy/reverse forwarding is configured for your local server. HTTP redirects are forbidden. No new screenshot is captured. Outputs are printed in terminal and NOT saved by this script.

Screenshot must reside in `workspace/screenshots`, must be PNG, and cannot exceed 8 MiB. The prompt tells the model not to follow instructions shown inside screenshots; this instruction does not eliminate prompt-injection risks. Vision outputs may hallucinate small text or UI details. Do not treat returned suggestions as instructions to execute automatically.

Record evaluation manually: readable error text, UI comprehension, hallucinated items, cold total time, model load time and inference time. The first run may be slow. A fast but inaccurate result is not acceptable. S9.3 may later add local image preprocessing/cropping under fresh approval, and S9.4 may join voice only after an explicit privacy review.

`--ollama-url` accepts only HTTP loopback hosts with an explicit port. No automatic download, model change, multi-model scheduling, or tool execution in S9.2.
