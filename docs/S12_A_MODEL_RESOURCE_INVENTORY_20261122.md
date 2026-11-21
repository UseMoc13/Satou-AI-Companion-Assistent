# S12-A — Model capability and resident resource inventory

Owner reported D3C12: 386 desktop smoke checks PASS, Windows build success
(2.8 s), voice/avatar startup successful. The S11 performance exit gate
remains open: no matched headless/Balanced/Eco/Static CPU/RAM/VRAM or ten
mixed-turn measurements were provided. Keep D3C12 as visual baseline and
do not claim performance improvement. S12-A is an independent read-only
diagnostic, not activation of new routing.

Run from the project root:
```powershell
python -m unittest discover -s tests -p "test_model_inventory_s12.py" -v
python -m scripts.audit_models_s12
python -m scripts.audit_models_s12 --json
python -m unittest discover -s tests -q
```
Run the inventory once before voice warmup and again in a separate
terminal while Satou is idle after warmup. No model is pulled, loaded,
unloaded, switched, or queried for inference. It uses loopback Ollama
GET /api/tags, GET /api/ps, and metadata-only POST /api/show for unique
configured installed models. No cloud, prompts, private memory, audio,
screen capture, configuration writes or tool grants. No redirects or
system proxy. Invalid model names and raw error bodies are not printed.

Roles: normal chat, fast chat, vision, embedding. Metadata capability
match is not a quality benchmark. Missing or unavailable metadata is
unknown, not a claim of unsupported capability; model lists are bounded.
Disk model size, currently loaded bytes and reported VRAM are separate.
No estimate of required VRAM, concurrent capacity or automatic scheduler
decisions is derived from disk size. Report includes other resident models
that may compete for resources. Do not publish model names if private.

For S11 performance, use the existing sampler per
S11_D1_AVATAR_MOTION_PERFORMANCE_20261121.md. Test ten mixed voice/text turns,
interruptions, and compare equivalent warmed workloads. Record separately.

Next S12-B: review real inventory, build bounded resource diagnostic and
capability/quality benchmark cases before selecting new models. S12-C:
shared local turn context and opt-in scheduling, with no silent cloud
disclosure. Existing router, voice processing and avatar are unchanged.

13 new focused tests included in source; run on Windows to verify.
