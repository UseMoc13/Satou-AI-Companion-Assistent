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
