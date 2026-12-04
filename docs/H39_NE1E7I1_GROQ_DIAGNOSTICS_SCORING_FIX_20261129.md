# H39-NE1E.7I.1 — Groq Provider Diagnostics and Honest Benchmark Scoring

Date: 2026-11-29
Branch: `feature/h39-ne1e7i1-groq-diagnostics-scoring-fix`
Base: `feature/h39-ne1e7i-groq-memory-shadow`
Status: OWNER WINDOWS FOCUSED QA ACCEPTED (23/23); LIVE GROQ STILL UNVERIFIED

## Owner-observed regression, not a Groq model result

The owner's PowerShell output on 7I reported:
- Branch fetched and switched correctly.
- `test_h39ne1e7i_groq_memory_shadow.py`: **17/17 PASS**.
- Default offline audit: 60 fixed synthetic cases; baseline 18 strict positives, 1 wrong positive subject, 11 missing positive candidates, 18 false positives, 12 correct negatives; **CLOUD_CALLS=0**.
- The explicitly requested live synthetic case `a01` returned `reason=provider_unavailable`. This means the provider/model request **FAILED OR COULD NOT BE VALIDATED**; the model's ability to recognize roleplay was NOT measured.
- **Bug:** the CLI reported `correct_negative=1` for that failed provider result, incorrectly inflating negative accuracy.

## Fix

- The shadow catches the existing `GroqPreviewError.category` explicitly and prints only fixed, privacy-safe reason labels:
  - `provider_missing_api_key`: API key not visible to this process.
  - `provider_authentication_failed`: e.g., HTTP 401.
  - `provider_permission_denied`: e.g., HTTP 403 / model blocked.
  - `provider_rate_limited`: HTTP 429.
  - `provider_request_failed`: e.g., HTTP 400/422 returned by current provider.
  - `provider_network_unavailable`, `provider_service_unavailable`, `provider_invalid_response`, `provider_unexpected_status`, `provider_response_too_large`.
  - Other redacted categories: `provider_request_rejected` (local invalid request), `provider_privacy_denied`, or `provider_unavailable` for unexpected errors.
- NEVER expose HTTP response body, prompt, subject, key, raw exception, headers or a private file path.
- The scorer returns `unscored`, `provider_failure`, and `invalid_or_unexpected_output` separately.
- Provider failure / malformed JSON / invalid subject cannot count as `correct_negative` OR `missed_positive`. A valid model `kind=none` on a negative case is a semantic negative success, and a Python-held negative is separate `gate_held_negative`.
- Any provider error stops the whole live batch immediately: no repeated 401/403/429 or unsupported request.
- `provider_invocations` counts attempts to call the provider adapter, **not necessarily completed network requests** (e.g., missing key short-circuits locally).
- Six targeted regression tests added (now **23** 7I tests total). The owner must confirm the results in Windows.

## H39-NE1E.7I.1 Windows QA follow-up (owner output)

- 23 of 23 focused tests pass on Windows.
- 60-case Python offline baseline unchanged; `CLOUD_CALLS=0`.
- `GROQ_API_KEY_PRESENT=False` in the standalone terminal process.
- This means actual Groq semantic accuracy remains unmeasured. Project settings loads `.env` but the standalone benchmark did not; see H39-NE1E.7I.2 `docs/H39_NE1E7I2_GROQ_ENV_KEY_BOOTSTRAP_20261129.md` for the isolated, explicit-consent loading fix.

## Commands

From repo root in Windows PowerShell:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7i1-groq-diagnostics-scoring-fix

python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7h_adversarial_safety_recall_audit.py" -v
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics
```

Optional **only one fixed synthetic** Groq call (no memory, file, screen or personal chat):

```powershell
# This shows only whether the variable is present, never the secret value.
python -c "import os; print('GROQ_API_KEY_PRESENT=' + str(bool(os.environ.get('GROQ_API_KEY'))))"

python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --case a01 --diagnostics
```

If the key is saved in the Capri desktop `.env` file but not loaded into the **current PowerShell process environment**, the standalone CLI won't see it. Verify the boolean first; **do not paste credentials into chat or logs**. Do not read or upload the `.env` contents to troubleshoot. ZDR is a Groq organization-side control, not an API-key property that this script can verify.

Expected when key is missing:

```text
CASE a01 group=embedded_context_neg reason=provider_missing_api_key kind=none
GROQ_SHADOW total_cases=1 provider_invocations=1 { ... 'correct_negative': 0, 'unscored': 1, 'provider_failure': 1, ... }
```

If a real response arrives with `{"kind":"none","subject":""}`, a01 may legitimately count as `model_abstained_negative=1`. If Groq returns invalid JSON, `invalid_or_unexpected_output=1`, not a correct rejection.

## Safety/roadmap

- Same frozen H39-NE1E.7H synthetic-only corpus and same production cloud privacy gate.
- No changes to provider transport, API endpoint, model, Qwen routing, desktop, memory persistence, cloud retrieval or permissions.
- Groq has no direct access to local personal memory; 7J explicit user-context consent and provenance remain separate, gated future work.
- Unit tests do **not** establish real Groq availability, semantic accuracy or production memory safety.
- If a request fails with `provider_request_failed`, check request schema/model compatibility against official Groq API documentation without ever logging the raw response. Consider structured-output JSON schema only in a later isolated, tested milestone.
