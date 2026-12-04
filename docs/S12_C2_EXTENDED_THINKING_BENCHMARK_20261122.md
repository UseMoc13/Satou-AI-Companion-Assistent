# S12-C2 — Extended text / constrained JSON / thinking

C1 owner verification: 18 focused tests, 1144 discovered (2 skipped), 64 responses
across 8 models, Windows run complete. Observed strict auto scores / median wall
seconds / median token rate / NVIDIA free MiB after warmup:
- Qwen3:1.7B: 3/4, 1.102, 122.13, 2244
- llama3.2:3b: 3/4, 1.125, 56.05, 1652
- Qwen3:4b-instruct: 2/4, 2.141, 31.54, 1644
- qwen3.5:4b-q4_K_M: 2/4, 3.234, 18.24, 1516
- qwen3.5:0.8b: 1/4, 1.313, 91.79, 2280
- gemma3:4b: 1/4, 3.618, 22.24, 1508
- qwen3.5:2b: 0/4, 1.914, 40.33, 1466
- Qwen3:4b: 0/4, 7.148, 29.95, 1644 (8/8 length stops,
  visible reasoning-like prose despite think=false; no separate thinking channel).
No exact-only logic passes, though some arithmetic answers are semantically
correct. C1 scoring remains unchanged. Manual scores provisional, not an
automatic model ranking. GPU device and Ollama reported VRAM are distinct.

C2 defaults to four shortlisted candidates, no new downloads. Direct: original
8 cases plus 8 variants (16). Schema: same four JSON tasks as direct with
native schema (types/keys only; no expected values embedded). Thinking: same
three reasoning cases as direct, think=true only for models reporting support.
All profiles use 4096 context, 512 output tokens, temperature 0, seed 42;
compare within C2, not directly against C1 token cap. Each profile has
separate warmup, residency check, snapshots and cleanup. No peak measurement.
Strict and conservative relaxed matches are separate; relaxed is not a general
semantic judge. Review answers manually, especially prose and length stops.
Nonempty responses do not imply completed instruction. Report truncation,
empty output and separate thinking-channel presence; visible reasoning can
still occur without that channel. Unsupported thinking is explicitly skipped.

Close Satou and other Ollama clients, ensure ollama ps is empty, run only one
benchmark at a time. Synthetic prompts only, no tools or code execution, no
memory/screen/user data, no production config changes. Existing C1 preflight,
local-only transport and candidate unload policy reused. For offline assurance
disable Ollama cloud or disconnect external network. Check ollama ps on errors.
13 focused tests added; expected full discovery 1157 (2 prior skips), pending.

```powershell
python -m unittest discover -s tests -p "test_model_benchmark_s12_c2.py" -v
python -m scripts.benchmark_models_c2
python -m scripts.benchmark_models_c2 --run | Out-File -Encoding utf8 s12-c2-direct.json
python -m scripts.benchmark_models_c2 --run --profile schema | Out-File -Encoding utf8 s12-c2-schema.json
python -m scripts.benchmark_models_c2 --run --profile thinking --model Qwen3:1.7B --model Qwen3:4b-instruct --model qwen3.5:4b-q4_K_M | Out-File -Encoding utf8 s12-c2-thinking.json
python -m unittest discover -s tests -q
```

Optional diagnostic: run Qwen3:4b in direct/ thinking profiles separately
to inspect its model template behavior, without changing it. Choose other
installed C1 candidates via --model. Do not enable routing or tool execution
from benchmark labels. Later C3 vision/embedding; C4 residency cost.
