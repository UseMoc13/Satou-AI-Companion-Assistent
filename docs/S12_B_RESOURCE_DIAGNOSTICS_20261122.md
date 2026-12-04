# S12-B — Resource diagnostics

S12-A owner validation: 13 focused tests OK; 1101 full tests OK (2 skipped).
All four configured roles installed and metadata-compatible. Fourteen models
installed in total. Cold /api/ps empty; after voice warmup chat 4B Q4_K_M
resident at 3556.7 MiB loaded and 1715.8 MiB reported VRAM. No matched hardware
measurement or quality ranking yet. Do not infer free VRAM from model VRAM.

Run:
```powershell
python -m unittest discover -s tests -p "test_resource_diagnostics_s12.py" -v
python -m scripts.audit_resources_s12 --label cold
python -m scripts.audit_resources_s12 --label warm-idle
python -m unittest discover -s tests -q
```
Cold: before starting Satou, check /api/ps really empty. Warm-idle: run from a
second terminal after startup while Satou stays running. Optional active:
```powershell
python -m scripts.audit_resources_s12 --label active --samples 10 --interval 2
```
Interact with normal voice/text in the other terminal. Label is descriptive,
not an automatic detection or workload generator. Optional --json prints
all samples and summaries. Five samples, 2 seconds between samples by default;
probe runtimes add to elapsed duration.

Windows GlobalMemoryStatusEx physical RAM; NVIDIA nvidia-smi device total,
used, free and GPU utilization; Ollama /api/ps model-reported residency.
Missing probes represented as unknown. GPU memory accounting can include
other apps, reserved VRAM and driver overhead; do not subtract model values
as if they were the same measurement. Each snapshot is sequential. No
absolute resource guarantees, no model pulls, generation, unloading, config
updates, background collection or cloud. CPU logical count only; use existing
S11 process sampler for per-process CPU/RAM and matched avatar comparison.
No additional dependency. 13 new tests; target 1114 full tests (2 prior
skips expected), pending actual test run. Next: S12-C workload quality and
latency benchmark against installed candidates.

## S12-B1 — NVIDIA probe compatibility (owner feedback)

Owner confirmed 13 focused and 1114 full tests OK (2 skipped). First cold
run had no resident models, median available RAM 18478.2 MiB. Warm-idle
median 15217.6 MiB; active median 15640.8 MiB. All ten active samples
reported 1715.8 MiB model VRAM. Device-wide NVIDIA metrics were unknown
in every run. Root cause is not yet established. A later sample labeled
cold already had a resident model; do not treat it as cold.

B1 checks PATH and two conventional Windows paths, keeps supported
counters when individual fields report N/A, retries a failed full query
once using memory-only fields, and reports fixed probe status codes.
No driver installs, model changes, network access beyond local Ollama,
or GPU capacity guesses. Seven additional tests (20 focused, 1121 full
expected; not yet executed).

```powershell
git pull origin feature/s12-b-resource-diagnostics
python -m unittest discover -s tests -p "test_resource_diagnostics_s12.py" -v
python -m scripts.audit_resources_s12 --samples 1 --label warm-idle
Get-Command nvidia-smi -ErrorAction SilentlyContinue
nvidia-smi --query-gpu=index,name,memory.total,memory.used,memory.free,utilization.gpu --format=csv,noheader,nounits
```

If the probe remains unavailable, inspect the fixed status and the
manual command output before selecting any fallback. Do not treat
unknown free VRAM as zero or as sufficient budget. S12-C benchmark
remains the next planned milestone; model scheduling stays disabled.

## S12-B2 — Windows subprocess execution

Owner verified all 20 B1 tests. Manual nvidia-smi and its full CSV query
succeeded: RTX 3050 Laptop GPU, 4096 MiB total, 2 MiB used, 3961 MiB
free, utilization 0%. This is an observed cold snapshot, not a
guaranteed available budget. The inventory still reported
execution_failed; the exact OS exception was not yet exposed.

B2 prefers conventional absolute Windows driver executable paths,
supports Sysnative for 32-bit Python under WOW64, passes executable
explicitly and uses DEVNULL stdin, retries process creation once
without CREATE_NO_WINDOW on Windows OSError, and preserves sanitized
numeric winerror/errno on failure. Timeout and nonzero exit policies
remain bounded. Normal console creation on fallback may briefly show
a console. No shell, raw exception details, driver or model changes.
Five added tests, 25 focused / 1126 full expected, not yet run here.

```powershell
git pull origin feature/s12-b-resource-diagnostics
python -m unittest discover -s tests -p "test_resource_diagnostics_s12.py" -v
python -m scripts.audit_resources_s12 --samples 1 --label cold
ollama list
```

If still failing, share the exact numeric status. Verify the equivalent
Python invocation separately (local stdout; executable path may be shown):
```powershell
python -c "import subprocess,shutil; p=shutil.which('nvidia-smi.exe'); print(p); print(subprocess.run([p,'--query-gpu=index,name,memory.total,memory.used,memory.free,utilization.gpu','--format=csv,noheader,nounits'],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=5).stdout)"
```
Only rerun warm-idle when the probe works; keep Satou running in the
other terminal. No capacity guesses or automatic scheduling.
