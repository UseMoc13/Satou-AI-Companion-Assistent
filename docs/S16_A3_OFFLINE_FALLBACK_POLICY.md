# S16 A3 — Offline Groq-to-Qwen fallback policy (no API key required)

**Date:** 2026-11-26  
**Branch:** `feature/s16-a3-offline-groq-qwen-fallback-policy`  
**Parent:** `feature/s16-a2-provider-privacy-contract`  
**Status:** committed offline policy/tests; owner Python QA pending, production integration NOT active.

## Owner A1/A2 checkpoint

Owner shared actual Windows PowerShell output on `feature/s16-a2-provider-privacy-contract`: **7/7 S16 A2 privacy tests passed**, **7/7 S16 A1 readiness tests passed**, and `/s16-route-audit` correctly reported a disconnected, synthetic-only offline policy. `/s16-readiness` showed **six blockers**, including no `GROQ_API_KEY`. This is expected; **do not require the API key to run S16 A3 tests** and do not ask for it in chat or stage any `.env`. Both characters still run legacy `gemma3:4b`. No .NET build/GUI test evidence was provided for A2.

## Design

- `satou/core/provider_fallback_policy_s16.py` defines immutable `Failure`, `FallbackState`, and `FallbackPlan`. It accepts only an existing A2 `RoutingDecision`, and on a proposed cloud route revalidates the **exact synthetic H39 fixture** with `synthetic_preview_messages`. Even a forged `Destination.CLOUD_GROQ` label cannot bypass the fixture or decision reason check.
- All real text from desktop, voice, terminal, memory, tool, file, camera, screen and model output remains a **local decision**. Satou cannot become cloud. No provenance upgrade/redaction/summarization grants cloud consent.
- Missing key (`api_key_present=False`) **forces local with zero HTTP attempt**; only a boolean is supplied to the pure function. The function itself never reads env, tokens, settings or files.
- Only an already-approved synthetic preview with separate explicit consent + preview opt-in + key-present metadata yields a *plan* allowing **one** potential Groq call. The policy never makes it. It is not connected to `Assistant.reply`, the GUI, VoiceEngine or the existing Groq provider.
- `record_failure` for rate limit, network failure, timeout, service unavailable, authentication failure, forbidden account/model, missing key, invalid response or generic request failure creates a **local-only fallback plan**, nulls cloud payload and records a monotonic cooldown. No automatic retries or cloud history replay; the caller must never re-upload a locally generated fallback answer. Different categories have bounded local cooldowns (429=120s, timeout/network=45s, service=90s, auth/forbidden/missing-key=3600s).
- `record_success` returns a clean immutable state for a valid synthetic cloud plan. The policy holds only category/count and timing, never content.
- Typed `/s16-fallback-audit` outputs a constant, read-only status without asking for an API key or changing routing.

**Important:** `Destination.LOCAL_QWEN` is a **future routing-plan label**, not evidence that a production fallback has run. Because this branch deliberately has no provider calls, its execution cannot measure Groq outage or actual Qwen performance. Runtime opt-in and integration remain future work. Do **not** switch the default from Gemma without separate acceptance.

## Owner Windows tests

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a3-offline-groq-qwen-fallback-policy

python -m unittest discover -s tests -p "test_s16_a3_provider_fallback_policy.py" -v
python -m unittest discover -s tests -p "test_s16_a2_provider_privacy_contract.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v

python main.py --character satou
```

In the typed terminal run `/s16-fallback-audit`, `/s16-route-audit`, and `/s16-readiness`. They must **not contact Groq**. The readiness result should still say **BELUM SIAP**, and missing key is a correct unconfigured state. The A3 nine offline tests verify no-key local decisions, all private origins, Satou local route, failure categories, cooldown expiry, no retry, spoofed cloud decisions, immutable state/time validation, success reset, and no-network/status leaks.

## Scope protection

C6.13 Capri dock z-order and compact popup, C6.12 saved WAV audio (MISS 14.75s versus HIT 3.42s), 29 voice confirmation variants, C6.10 review audio, UI settings/Quick Input, manual mic, avatar physics, local tools/permissions and current model/backend settings were not edited. Do not touch untracked user `.env.backup`, personal audio manifests, `benchmarks/`, S12 scratch files or workspace assets. Never use destructive Git cleanup.

## Next gate

S16 A4 should connect this policy to a **separate opt-in, testable adapter**, after explicit decisions about consent and cloud data provenance. H39 synthetic-only remains the maximum permitted cloud context until separately reviewed. Verify actual local Qwen health independently before switching production. Any new adapter must prevent model output, GUI text, voice transcripts or memory from being mislabeled as synthetic, preserve rollback, and include network tests with an injected mock provider before any live HTTP request.
