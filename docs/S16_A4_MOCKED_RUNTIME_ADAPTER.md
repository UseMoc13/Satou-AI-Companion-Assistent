# S16 A4 — Mocked runtime adapter (no API key needed)

**Date:** 2026-11-26  
**Branch:** `feature/s16-a4-mocked-runtime-adapter`  
**Parent:** `feature/s16-a3-offline-groq-qwen-fallback-policy`  
**Status:** code committed; Windows Python tests and any real Ollama test pending. **NOT integrated into Chat/Voice/Desktop production.**

## Owner acceptance

Owner ran `python -m unittest discover -s tests -p "test_s16_a3_provider_fallback_policy.py" -v` and all **9/9 A3 tests passed in 0.046s**. Previous A2 7/7 and A1 7/7 had passed. No Groq API key is installed; a missing key is expected until a separate opt-in cloud rollout. No evidence of Windows .NET smoke or real Groq/Qwen provider runtime behavior has been provided. All untracked local backups and workspace files must be preserved.

## Scope: simulation through injected transports

- New `satou/core/provider_runtime_adapter_s16.py` provides **`simulate_turn(request, local=..., cloud=...)`** with both injected callbacks required. Neither actual Ollama nor HTTP clients are constructed. No environment variables or API keys are read, and importing this module does not start any providers.
- The adapter composes the **A2** origin/consent policy with the **A3** missing-key, rate-limit, timeout, cooldown, and local fallback contract. Any Satou input, real Capri typed input, microphone, camera, file, screen, memory, model output, or tool output always routes to the *injected local* callback; the intended model identifier is `qwen3.5:4b-q4_K_M`.
- Only an exact, reviewed `cloud_privacy_gateway_h39.FIXTURE` submitted as `Source.PUBLIC_SYNTHETIC` with explicit consent, `synthetic_preview=True`, and a `api_key_present=True` **boolean** reaches the injected cloud callback, with exactly two preapproved synthetic messages. This does not authorize sending real conversation to Groq.
- On a mock cloud failure (`GroqPreviewError`, timeout, connection error, service failure, invalid response), the adapter records an A3 failure and calls **one injected local fallback** with the original request text and target Qwen model. It does not retry or relay cloud error body/history. Later calls respect the cooldown state supplied by the caller.
- `/s16-runtime-audit` is a constant-only read-only CLI command; it never invokes the adapter or any provider. `tests/test_s16_a4_mocked_runtime_adapter.py` has **nine offline injected-callback tests**.
- The existing active `Assistant.reply`, `VoiceEngine`, Capri bubble UI, character switching and legacy `gemma3:4b` are deliberately unchanged. This is the first mock orchestration stage, **not a live dual-model deployment** or a verified automatic desktop fallback.

## Windows QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a4-mocked-runtime-adapter

python -m unittest discover -s tests -p "test_s16_a4_mocked_runtime_adapter.py" -v
python -m unittest discover -s tests -p "test_s16_a3_provider_fallback_policy.py" -v
python -m unittest discover -s tests -p "test_s16_a2_provider_privacy_contract.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v

python main.py --character satou
```

At the terminal type `/s16-runtime-audit`, `/s16-fallback-audit`, `/s16-route-audit`, and `/s16-readiness`. The new A4 command must report *BELUM DIHUBUNGKAN*, and A1 still reports *BELUM SIAP*. No API key or network needed. The four test modules total **30 cases** (9+9+7+7).

## Next integration gate

Before any live provider connection, implement an independently testable, **explicit opt-in** local Qwen health check that respects localhost-only endpoints and model IDs. Then verify UI origin attestation, end-to-end voice/Chat isolation, denial-by-default cloud, fallback and safe rollback. Real Capri dialogue cannot be sent to cloud under the existing synthetic-only guard. Do not silently reinterpret typed or spoken user text as synthetic. Do not enable automatic mode switching or Groq without separate approval, secure key configuration and privacy review.

## Rollback and data safety

Previous branch `feature/s16-a3-offline-groq-qwen-fallback-policy` remains intact. Switch after checking local Git status. **Never run `git clean` or destructive resets.** Do not overwrite untracked `.env.backup`, `.env.backup-before-settings-fix`, workspace audio cache, manifests, benchmarks, scripts or personal files. No actual HTTP/GPU/Windows UI tests were executed in the GitHub editing session.
