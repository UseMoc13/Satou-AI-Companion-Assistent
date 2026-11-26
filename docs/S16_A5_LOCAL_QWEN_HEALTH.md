# S16 A5 — Explicit read-only local Qwen health probe

**Date:** 2026-11-26  
**Branch:** `feature/s16-a5-local-qwen-health-probe`  
**Parent:** `feature/s16-a4-mocked-runtime-adapter`  
**Status:** committed; Windows QA pending; no model switch or cloud use.

## Owner acceptance

Owner shared full Windows PowerShell output: A4 mocked adapter **9/9**, A3 fallback **9/9**, A2 privacy **7/7**, A1 readiness **7/7** — **30/30** tests passed. Typed `/s16-runtime-audit`, `/s16-fallback-audit`, `/s16-route-audit` and `/s16-readiness` were correct and production startup remained `gemma3:4b`. The Groq key is not yet present. These are mock and policy tests, not evidence of production provider integration. The owner asked to continue by sharing these logs.

## Implementation

- `satou/core/local_qwen_health_s16.py` adds `probe_local_qwen(url, fetch=None)`, an explicit **read-only GET** for local Ollama `/api/tags`. It validates exactly `http://127.0.0.1:11434`, prevents redirects, ignores ambient proxy environment variables and applies a 3-second timeout and 64 KiB response limit.
- The check never invokes `/api/chat`, `/api/generate`, model pulls, preload, GPU or chat memory; it reads only installed model **names** for exact `qwen3.5:4b-q4_K_M`. Its printed output contains only a bounded status code and boolean; no model inventory, token values, stored personal data or server error strings.
- `/s16-local-check` is the sole explicitly typed CLI entry point that executes the local-only GET. Imports, mock tests and other audit commands are unaffected.
- New tests `tests/test_s16_a5_local_qwen_health.py`: ten cases for target present/absent, invalid endpoint/credential, exact GET scope, oversized/malformed data, invalid model metadata, timeout, status redaction, pure path isolation and exact model naming.
- **Current Gemma runtime remains unchanged.** No audio/Capri avatar UI, S16 A2/A3/A4 policy, credential, `.env`, model routing, tool permissions or profile was changed.

## Windows QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a5-local-qwen-health-probe

python -m unittest discover -s tests -p "test_s16_a5_local_qwen_health.py" -v
python -m unittest discover -s tests -p "test_s16_a4_mocked_runtime_adapter.py" -v
python -m unittest discover -s tests -p "test_s16_a3_provider_fallback_policy.py" -v
python -m unittest discover -s tests -p "test_s16_a2_provider_privacy_contract.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v

python main.py --character satou
```

Type `/s16-local-check` in the CLI. Possible status codes:
- `ready`: exact Qwen target is installed in locally queried Ollama. **Not proof that the GPU can execute it**.
- `model_missing`: target model tag absent; do **not** automatically pull or change production configuration.
- `unreachable`: local Ollama was not reachable; no automatic restart.
- `invalid_endpoint`: current Ollama URL does not match the strict localhost target; no remote request.
- `invalid_response`: malformed, oversized or unexpected local response; fail closed.

Then check `/s16-readiness`: its production blockers should remain in place because A5 is only a model-list inspection. Groq key is not needed. **42 tests** are in the five targeted suites (10+9+9+7+7).

## Safety and follow-on

The owner has numerous untracked backups and workspace files: do not delete, stage or overwrite them. Do not run `git clean` / `reset --hard`. If A5 is accepted, the following stage may perform a separately opted-in **single bounded local Qwen inference test** (no cloud) and evaluate actual model availability, response time and GPU load before routing changes. Cloud remains synthetic-only until a new consent/provenance policy is authorized.
