# S12-C1 — Isolated local text benchmark

Owner B2 validation: 25 focused tests OK; manual Python invocation and actual
NVIDIA probe work. Cold snapshot: RTX 3050 total 4096 MiB, free 3961 MiB,
used 2 MiB; RAM available 18427.8 MiB, 20 CPUs. Fourteen installed models.
Warm GPU sampling and full regression after B2 remain unconfirmed.

First benchmark is deliberately separate from production router and voice.
Default three configured Qwen3.5 candidates (0.8B, 2B, 4B Q4_K_M).
Eight fixed synthetic cases: four exact/strict-JSON automatic checks and
four manual rubric cases (0–2). No aggregate quality ranking prior to
human review. Context case uses fixed simulated history, not actual memory
or real model switching. No code executed or tool grants. No screen/audio,
embedding, live tools or vision benchmark yet; those are separate stages.

Close Satou and other Ollama clients. Ensure ollama ps is empty and
do not run other inference during benchmark. Explicit --run enables
one synthetic warmup per model, streaming generation, then unload of
that candidate (keep_alive 0). Assumes exclusive use of local Ollama;
do not use while other clients might load models. No pulls, no cloud
provider or forwarding by this script; installed known candidates only,
reject metadata reporting remote model/host. For strict offline testing,
disconnect external network or disable Ollama cloud. No saved settings or
conversation database modified. Output JSON to stdout, progress to stderr.

Fixed context 4096, 192 response tokens, seed 42, temperature 0; think=false
when capability metadata reports thinking. No assertion of reproducibility
or identical thinking behavior across model versions. Warmup and model
load are measured separately; pre-model and post-warmup resource snapshots are device-wide,
not peak memory. TTFT is time to first non-whitespace visible text, not
first thinking token. Server eval count/rate can include reasoning tokens.
Output length caps may cause incomplete responses. Manual scores do not
affect automated score. No silent retry/fallback to other models.
Failure stops run and attempts cleanup of the benchmark candidate;
check ollama ps after interruptions/errors. No production switching.

Run:
```powershell
python -m unittest discover -s tests -p "test_model_benchmark_s12.py" -v
ollama ps
python -m scripts.benchmark_models_s12
python -m scripts.benchmark_models_s12 --run | Out-File -Encoding utf8 s12-c1-results.json
python -m unittest discover -s tests -q
```
Optional smoke one model:
```powershell
python -m scripts.benchmark_models_s12 --run --model qwen3.5:0.8b
```
Optional second round (four other candidates; can select fewer):
```powershell
python -m scripts.benchmark_models_s12 --run --model Qwen3:1.7B --model llama3.2:3b --model Qwen3:4b-instruct --model gemma3:4b
```
Use --repeats 2 to repeat fixed cases. Results may contain arbitrary model
text; review locally before sharing, never execute generated content.
18 focused tests added; Windows run pending. Prior count 1114 + B1 7 +
B2 5 + C1 18 = expected 1144 discovered tests (2 previous skips).

Next: review automatic and manual evidence, expand workload/vision and
resource measurements, then shared context and routing. No default model
changes based solely on speed or metadata.
